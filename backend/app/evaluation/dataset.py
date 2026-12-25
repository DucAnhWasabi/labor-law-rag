"""Eval dataset: one JSON object per line (JSONL).

Schema v1 (qa_v1.jsonl, frozen): id, question, type, gold_chunks[], acceptable_chunks[],
reference_answer, split, verified, notes.
Schema v2 (qa_v2.jsonl, current): v1 plus required_points[] and optional_points[]
(after acceptable_chunks). The judge (v2) grades each required point; see ADR 0011.

- type: direct | paraphrase | multi_chunk (answerable: gold_chunks not empty)
        near_scope | off_topic (the system must refuse: gold_chunks empty)
- gold_chunks: clauses the answer needs (retrieval metrics and citation recall)
- acceptable_chunks: correct and related clauses that are not required. Citing one is
  not a precision error; leaving it out is not a recall error. Retrieval metrics ignore
  them. Empty for near_scope / off_topic.
- split: "dev" | "test" ("" until app.evaluation.split assigns it)
- points_verified_by (v2): who verified the points: "assistant", "human" (the
  question-by-question review, quiz_web), or "" (not yet).
- required_points: the points an answer must state; a point is required if leaving it
  out could make the asker misunderstand a right or an obligation. Not empty for
  answerable types, empty for near_scope / off_topic.
- optional_points: correct, related points an answer may leave out (if it states them,
  they must be right)
- reference_answer: the full model answer in prose (kept for reading; v2 judges points)
- verified: only verified items are scored
- notes: free text; tags in square brackets, e.g. "[smoke:Q3]", "[smoke-like:Q4]"
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

ItemType = Literal["direct", "paraphrase", "multi_chunk", "near_scope", "off_topic"]
TYPES: tuple[str, ...] = ("direct", "paraphrase", "multi_chunk", "near_scope", "off_topic")
ANSWERABLE: frozenset[str] = frozenset({"direct", "paraphrase", "multi_chunk"})
REFUSAL: frozenset[str] = frozenset({"near_scope", "off_topic"})
SPLITS: tuple[str, ...] = ("dev", "test")
FIELDS: tuple[str, ...] = (
    "id",
    "question",
    "type",
    "gold_chunks",
    "acceptable_chunks",
    "reference_answer",
    "split",
    "verified",
    "notes",
)
FIELDS_V2: tuple[str, ...] = (
    "id",
    "question",
    "type",
    "gold_chunks",
    "acceptable_chunks",
    "required_points",
    "optional_points",
    "reference_answer",
    "split",
    "verified",
    "points_verified_by",
    "notes",
)
# Optional when reading a v2 line (default ""); always written.
OPTIONAL_V2: tuple[str, ...] = ("points_verified_by",)
POINTS_VERIFIED_BY: tuple[str, ...] = ("", "assistant", "human")
POINT_FIELDS: tuple[str, ...] = ("required_points", "optional_points")


class DatasetError(ValueError):
    pass


@dataclass
class EvalItem:
    id: str
    question: str
    type: str
    gold_chunks: list[str] = field(default_factory=list)
    reference_answer: str = ""
    split: str = ""
    verified: bool = False
    notes: str = ""
    # Last here so positional construction keeps working; JSON follows FIELDS order.
    acceptable_chunks: list[str] = field(default_factory=list)
    required_points: list[str] = field(default_factory=list)
    optional_points: list[str] = field(default_factory=list)
    points_verified_by: str = ""  # v2: "" | "assistant" | "human"
    schema: int = 1  # 2 = has required/optional points; not written to the file

    @property
    def answerable(self) -> bool:
        return self.type in ANSWERABLE

    @property
    def fields(self) -> tuple[str, ...]:
        return FIELDS_V2 if self.schema == 2 else FIELDS

    def to_json(self) -> str:
        data = asdict(self)
        return json.dumps({f: data[f] for f in self.fields}, ensure_ascii=False)


def parse_item(obj: dict, where: str = "") -> EvalItem:
    fields = FIELDS_V2 if any(f in obj for f in POINT_FIELDS) else FIELDS
    missing = [f for f in fields if f not in obj and f not in OPTIONAL_V2]
    extra = [k for k in obj if k not in fields]
    if missing or extra:
        raise DatasetError(f"{where}: missing fields {missing}, unknown fields {extra}")
    item = EvalItem(
        **{f: obj[f] for f in fields if f in obj}, schema=2 if fields is FIELDS_V2 else 1
    )
    for name in ("gold_chunks", "acceptable_chunks", *POINT_FIELDS):
        value = getattr(item, name)
        if not isinstance(value, list) or not all(isinstance(g, str) for g in value):
            raise DatasetError(f"{where}: {name} must be a list of strings")
    if not isinstance(item.verified, bool):
        raise DatasetError(f"{where}: verified must be true or false")
    if item.points_verified_by not in POINTS_VERIFIED_BY:
        raise DatasetError(f"{where}: points_verified_by must be one of {POINTS_VERIFIED_BY}")
    return item


def load(path: Path) -> list[EvalItem]:
    items = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            items.append(parse_item(json.loads(line), f"{path}:{n}"))
    return items


def write_atomic(path: Path, text: str) -> None:
    """Writes a temp file in the same folder, fsyncs it, then renames it over `path`.

    A crash mid-write never leaves a half-written file. On Windows the rename can fail
    for a moment while another program (antivirus, an editor) holds the target open, so
    it is retried briefly.
    """
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        for attempt in range(10):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if attempt == 9:
                    raise
                time.sleep(0.05 * (attempt + 1))
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def dumps(items: Iterable[EvalItem]) -> str:
    return "".join(i.to_json() + "\n" for i in items)


def save(path: Path, items: Iterable[EvalItem]) -> None:
    """Atomic write: a crash mid-save never leaves a half-written dataset."""
    write_atomic(path, dumps(items))


def sync_lines(src: Path, dst: Path, ids: Iterable[str] | None = None) -> list[str]:
    """Copies `src`'s lines into `dst` where the same id differs (only `ids`, if
    given); ids missing from `dst` are not added. Returns the ids copied."""
    want = None if ids is None else set(ids)
    lines = {json.loads(x)["id"]: x for x in Path(src).read_text("utf-8").splitlines() if x}
    out, changed = [], []
    for line in Path(dst).read_text("utf-8").splitlines():
        item_id = json.loads(line)["id"] if line.strip() else None
        if item_id in lines and (want is None or item_id in want) and lines[item_id] != line:
            changed.append(item_id)
            line = lines[item_id]
        out.append(line)
    if changed:
        write_atomic(dst, "\n".join(out) + "\n")
    return changed


def append(path: Path, item: EvalItem) -> None:
    with Path(path).open("a", encoding="utf-8", newline="\n") as f:
        f.write(item.to_json() + "\n")


_MESSAGES = {
    "en": {
        "dup_id": "{id}: duplicate id",
        "bad_type": "{id}: unknown type {type!r}",
        "empty_q": "{id}: empty question",
        "bad_split": "{id}: unknown split {split!r}",
        "need_gold": "{id}: {type} needs gold_chunks",
        "refusal_chunks": "{id}: {type} must have no gold or acceptable chunks",
        "dup_gold": "{id}: duplicate gold chunk",
        "dup_acc": "{id}: duplicate acceptable chunk",
        "both": "{id}: {both} both gold and acceptable",
        "no_chunk": "{id}: chunk {chunk!r} does not exist",
        "need_points": "{id}: {type} needs at least one required point",
        "refusal_points": "{id}: {type} must have no required or optional points",
        "bad_point": "{id}: empty or duplicate point",
    },
    "vi": {
        "dup_id": "{id}: id bị trùng",
        "bad_type": "{id}: type {type!r} không hợp lệ",
        "empty_q": "{id}: câu hỏi đang trống",
        "bad_split": "{id}: split {split!r} không hợp lệ",
        "need_gold": "{id}: câu loại {type} cần ít nhất một khoản gold",
        "refusal_chunks": "{id}: câu loại {type} (phải từ chối) không được có khoản gold "
        "hay khoản chấp nhận",
        "dup_gold": "{id}: một khoản gold bị lặp",
        "dup_acc": "{id}: một khoản chấp nhận bị lặp",
        "both": "{id}: {both} vừa là gold vừa là khoản chấp nhận",
        "no_chunk": "{id}: khoản {chunk!r} không tồn tại trong Bộ luật",
        "need_points": "{id}: câu loại {type} cần ít nhất một ý bắt buộc",
        "refusal_points": "{id}: câu loại {type} (phải từ chối) không được có ý bắt buộc "
        "hay ý không bắt buộc",
        "bad_point": "{id}: có ý trống hoặc bị lặp",
    },
}


def validate(
    items: list[EvalItem], chunk_ids: set[str] | None = None, *, lang: str = "en"
) -> list[str]:
    """Returns the problems found (empty list = valid); lang "vi" for the review UIs."""
    msg = _MESSAGES[lang]
    problems: list[str] = []
    seen: set[str] = set()
    for it in items:
        if it.id in seen:
            problems.append(msg["dup_id"].format(id=it.id))
        seen.add(it.id)
        if it.type not in TYPES:
            problems.append(msg["bad_type"].format(id=it.id, type=it.type))
            continue
        if not it.question.strip():
            problems.append(msg["empty_q"].format(id=it.id))
        if it.split not in ("", *SPLITS):
            problems.append(msg["bad_split"].format(id=it.id, split=it.split))
        if it.answerable and not it.gold_chunks:
            problems.append(msg["need_gold"].format(id=it.id, type=it.type))
        if not it.answerable and (it.gold_chunks or it.acceptable_chunks):
            problems.append(msg["refusal_chunks"].format(id=it.id, type=it.type))
        if len(set(it.gold_chunks)) != len(it.gold_chunks):
            problems.append(msg["dup_gold"].format(id=it.id))
        if len(set(it.acceptable_chunks)) != len(it.acceptable_chunks):
            problems.append(msg["dup_acc"].format(id=it.id))
        both = sorted(set(it.gold_chunks) & set(it.acceptable_chunks))
        if both:
            problems.append(msg["both"].format(id=it.id, both=both))
        if it.schema == 2:
            points = it.required_points + it.optional_points
            if it.answerable and not it.required_points:
                problems.append(msg["need_points"].format(id=it.id, type=it.type))
            if not it.answerable and points:
                problems.append(msg["refusal_points"].format(id=it.id, type=it.type))
            stripped = [p.strip() for p in points]
            if any(not p for p in stripped) or len(set(stripped)) != len(stripped):
                problems.append(msg["bad_point"].format(id=it.id))
        if chunk_ids is not None:
            for g in it.gold_chunks + it.acceptable_chunks:
                if g not in chunk_ids:
                    problems.append(msg["no_chunk"].format(id=it.id, chunk=g))
    return problems


CURRENT_DATASET = "qa_v2.jsonl"


def default_path(eval_dir: Path) -> Path:
    """The current dataset (v2). qa_v1.jsonl is frozen; pass it explicitly if needed."""
    return Path(eval_dir) / "datasets" / CURRENT_DATASET


def v1_path(eval_dir: Path) -> Path:
    return Path(eval_dir) / "datasets" / "qa_v1.jsonl"


def dropped_path(dataset: Path) -> Path:
    return Path(dataset).with_suffix(".dropped.jsonl")


def draft_path(dataset: Path) -> Path:
    """Frozen copy of the drafted questions; "edited" is measured against it."""
    return Path(dataset).with_suffix(".draft.jsonl")


def review_meta_path(dataset: Path) -> Path:
    """Review progress per item: status, time of the decision, edited or not."""
    return Path(dataset).with_suffix(".review.json")
