"""Eval dataset: one JSON object per line (JSONL).

Fields: id, question, type, gold_chunks[], acceptable_chunks[], reference_answer, split,
verified, notes.

- type: direct | paraphrase | multi_chunk (answerable: gold_chunks not empty)
        near_scope | off_topic (the system must refuse: gold_chunks empty)
- gold_chunks: clauses the answer needs (retrieval metrics and citation recall)
- acceptable_chunks: correct and related clauses that are not required. Citing one is
  not a precision error; leaving it out is not a recall error. Retrieval metrics ignore
  them. Empty for near_scope / off_topic.
- split: "dev" | "test" ("" until app.evaluation.split assigns it)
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

    @property
    def answerable(self) -> bool:
        return self.type in ANSWERABLE

    def to_json(self) -> str:
        data = asdict(self)
        return json.dumps({f: data[f] for f in FIELDS}, ensure_ascii=False)


def parse_item(obj: dict, where: str = "") -> EvalItem:
    missing = [f for f in FIELDS if f not in obj]
    extra = [k for k in obj if k not in FIELDS]
    if missing or extra:
        raise DatasetError(f"{where}: missing fields {missing}, unknown fields {extra}")
    item = EvalItem(**{f: obj[f] for f in FIELDS})
    for name in ("gold_chunks", "acceptable_chunks"):
        value = getattr(item, name)
        if not isinstance(value, list) or not all(isinstance(g, str) for g in value):
            raise DatasetError(f"{where}: {name} must be a list of chunk ids")
    if not isinstance(item.verified, bool):
        raise DatasetError(f"{where}: verified must be true or false")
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
        if chunk_ids is not None:
            for g in it.gold_chunks + it.acceptable_chunks:
                if g not in chunk_ids:
                    problems.append(msg["no_chunk"].format(id=it.id, chunk=g))
    return problems


def default_path(eval_dir: Path) -> Path:
    return Path(eval_dir) / "datasets" / "qa_v1.jsonl"


def dropped_path(dataset: Path) -> Path:
    return Path(dataset).with_suffix(".dropped.jsonl")


def draft_path(dataset: Path) -> Path:
    """Frozen copy of the drafted questions; "edited" is measured against it."""
    return Path(dataset).with_suffix(".draft.jsonl")


def review_meta_path(dataset: Path) -> Path:
    """Review progress per item: status, time of the decision, edited or not."""
    return Path(dataset).with_suffix(".review.json")
