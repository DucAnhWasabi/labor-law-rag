"""Point-in-time rules: which retrieved clauses may be used for a given as_of date.

The store holds one text per clause: the text in force from `text_effective_from`.
For an as_of before that date:
- change_type "added": the clause did not exist yet -> drop it, no refusal;
- change_type "amended": the older wording is not in the store ->
  rank <= REFUSE_RANK: refuse with version_unavailable (the best evidence is the
  wrong version); lower rank: drop it and add a warning.
An as_of before the Code took effect is refused outright. An as_of after
`coverage_until` adds a warning naming the amending laws that are not included.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Literal

from app.law.metadata import LawMetadata
from app.rag.retrieval import ScoredChunk

REFUSE_RANK = 3

HitStatus = Literal["kept", "dropped_added", "dropped_amended", "refused_amended"]


def vn_date(d: dt.date) -> str:
    return d.strftime("%d/%m/%Y")


@dataclass(frozen=True)
class Refusal:
    reason: str
    message: str  # Vietnamese, user-facing


@dataclass
class VersionDecision:
    kept: list[ScoredChunk] = field(default_factory=list)
    status: dict[str, HitStatus] = field(default_factory=dict)  # chunk_id -> status
    warnings: list[str] = field(default_factory=list)
    refusal: Refusal | None = None


def check_as_of(as_of: dt.date, meta: LawMetadata) -> tuple[Refusal | None, list[str]]:
    """Rules that depend only on the date: refusal before the Code, coverage warning."""
    warnings: list[str] = []
    if as_of > meta.coverage_until and meta.not_included:
        laws = ", ".join(meta.not_included)
        warnings.append(
            f"Ngày áp dụng {vn_date(as_of)} sau ngày {vn_date(meta.coverage_until)}: "
            f"dữ liệu chưa gồm {laws}. Nội dung trả lời có thể đã bị sửa đổi."
        )
    if as_of < meta.default_effective_from:
        return (
            Refusal(
                reason="version_unavailable",
                message=(
                    f"Hệ thống chỉ có Bộ luật Lao động số {meta.document_number}, có hiệu lực "
                    f"từ ngày {vn_date(meta.default_effective_from)}. Không có văn bản áp dụng "
                    f"tại ngày {vn_date(as_of)}."
                ),
            ),
            warnings,
        )
    return None, warnings


def apply_version_rules(
    hits: list[ScoredChunk], as_of: dt.date, meta: LawMetadata
) -> VersionDecision:
    refusal, warnings = check_as_of(as_of, meta)
    decision = VersionDecision(warnings=warnings, refusal=refusal)
    if refusal is not None:
        return decision
    for h in hits:
        c = h.chunk
        if c.text_effective_from <= as_of or c.change_type is None:
            decision.kept.append(h)
            decision.status[c.chunk_id] = "kept"
            continue
        if c.change_type == "added":
            decision.status[c.chunk_id] = "dropped_added"
            continue
        # amended, not yet in force at as_of
        if h.rank <= REFUSE_RANK:
            decision.status[c.chunk_id] = "refused_amended"
            if decision.refusal is None:
                decision.refusal = Refusal(
                    reason="version_unavailable",
                    message=(
                        f"{c.citation} đã được sửa đổi, nội dung hiện có chỉ áp dụng từ ngày "
                        f"{vn_date(c.text_effective_from)}. Hệ thống chưa có nội dung áp dụng "
                        f"tại ngày {vn_date(as_of)}, nên không trả lời."
                    ),
                )
        else:
            decision.status[c.chunk_id] = "dropped_amended"
            decision.warnings.append(
                f"Đã bỏ {c.citation} khỏi căn cứ: nội dung hiện có chỉ áp dụng từ ngày "
                f"{vn_date(c.text_effective_from)}, sau ngày áp dụng {vn_date(as_of)}."
            )
    if decision.refusal is not None:
        decision.kept = []
    return decision
