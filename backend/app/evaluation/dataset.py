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


def save(path: Path, items: Iterable[EvalItem]) -> None:
    """Atomic write: a crash mid-save never leaves a half-written dataset."""
    path = Path(path)
    text = "".join(i.to_json() + "\n" for i in items)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


def append(path: Path, item: EvalItem) -> None:
    with Path(path).open("a", encoding="utf-8", newline="\n") as f:
        f.write(item.to_json() + "\n")


def validate(items: list[EvalItem], chunk_ids: set[str] | None = None) -> list[str]:
    """Returns the problems found (empty list = valid)."""
    problems: list[str] = []
    seen: set[str] = set()
    for it in items:
        if it.id in seen:
            problems.append(f"{it.id}: duplicate id")
        seen.add(it.id)
        if it.type not in TYPES:
            problems.append(f"{it.id}: unknown type {it.type!r}")
            continue
        if not it.question.strip():
            problems.append(f"{it.id}: empty question")
        if it.split not in ("", *SPLITS):
            problems.append(f"{it.id}: unknown split {it.split!r}")
        if it.answerable and not it.gold_chunks:
            problems.append(f"{it.id}: {it.type} needs gold_chunks")
        if not it.answerable and (it.gold_chunks or it.acceptable_chunks):
            problems.append(f"{it.id}: {it.type} must have no gold or acceptable chunks")
        if len(set(it.gold_chunks)) != len(it.gold_chunks):
            problems.append(f"{it.id}: duplicate gold chunk")
        if len(set(it.acceptable_chunks)) != len(it.acceptable_chunks):
            problems.append(f"{it.id}: duplicate acceptable chunk")
        both = sorted(set(it.gold_chunks) & set(it.acceptable_chunks))
        if both:
            problems.append(f"{it.id}: {both} both gold and acceptable")
        if chunk_ids is not None:
            for g in it.gold_chunks + it.acceptable_chunks:
                if g not in chunk_ids:
                    problems.append(f"{it.id}: chunk {g!r} does not exist")
    return problems


def default_path(eval_dir: Path) -> Path:
    return Path(eval_dir) / "datasets" / "qa_v1.jsonl"


def dropped_path(dataset: Path) -> Path:
    return Path(dataset).with_suffix(".dropped.jsonl")
