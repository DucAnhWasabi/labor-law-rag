"""Chunk composition: one chunk per Khoản; an Điều without Khoản is one chunk.

Two texts are kept per chunk:
- `content`: the verbatim lines of the clause (or the whole body of an Điều without
  Khoản), for display and citation;
- `embed_text`: heading + câu dẫn (intro) + content, so a clause is understandable on
  its own when embedded.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Literal

from app.law.metadata import LawMetadata
from app.law.models import Clause, ParsedLaw

ChangeType = Literal["added", "amended"]


class ChunkError(ValueError):
    pass


@dataclass(frozen=True)
class Chunk:
    chunk_id: str  # "d25-k2", "d1"
    ordinal: int  # position in the law, for stable ordering
    chapter: str
    chapter_title: str
    section: int | None
    article: int
    article_title: str
    heading: str  # "Điều 25. Thời gian thử việc"
    intro: str  # câu dẫn of the Điều; "" if none (always "" for an Điều without Khoản)
    clause: str | None
    content: str
    document_number: str
    consolidated_number: str
    text_effective_from: dt.date
    change_type: ChangeType | None = None
    amended_points: tuple[str, ...] = ()
    amended_by: tuple[str, ...] = ()
    searchable: bool = True
    source_page: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def embed_text(self) -> str:
        return "\n".join(p for p in (self.heading, self.intro, self.content) if p)

    @property
    def text(self) -> str:
        """Alias of `embed_text` (the text token statistics are computed on)."""
        return self.embed_text

    @property
    def citation(self) -> str:
        return f"Khoản {self.clause} Điều {self.article}" if self.clause else f"Điều {self.article}"


def _change_type(clause: Clause, law: ParsedLaw) -> ChangeType | None:
    kinds = {
        law.footnotes[fid].kind
        for fid in clause.footnote_ids
        if law.footnotes[fid].scope in ("clause", "point")
    }
    if not kinds:
        return None
    if "bãi bỏ" in kinds:
        raise ChunkError(f"Clause {clause.number}: repealed text is not supported yet")
    # "Khoản này được bổ sung" = the clause did not exist before its effective date.
    if kinds == {"bổ sung"}:
        return "added"
    return "amended"


def build_chunks(law: ParsedLaw, meta: LawMetadata) -> list[Chunk]:
    chapter_titles = {c.number: c.title for c in law.chapters}
    out: list[Chunk] = []
    for a in law.articles:
        common = dict(
            chapter=a.chapter,
            chapter_title=chapter_titles[a.chapter],
            section=a.section,
            article=a.number,
            article_title=a.title,
            heading=a.heading,
            document_number=meta.document_number,
            consolidated_number=meta.consolidated_number,
            searchable=a.searchable,
            source_page=meta.source_page,
        )
        if not a.clauses:
            out.append(
                Chunk(
                    chunk_id=f"d{a.number}",
                    ordinal=len(out),
                    intro="",
                    clause=None,
                    content="\n".join(a.intro),
                    text_effective_from=meta.default_effective_from,
                    **common,
                )
            )
            continue
        intro = "\n".join(a.intro)
        for c in a.clauses:
            assert c.text_effective_from is not None
            out.append(
                Chunk(
                    chunk_id=f"d{a.number}-k{c.number}",
                    ordinal=len(out),
                    intro=intro,
                    clause=c.number,
                    content=c.text,
                    text_effective_from=c.text_effective_from,
                    change_type=_change_type(c, law),
                    amended_points=tuple(c.amended_points),
                    amended_by=tuple(c.amended_by),
                    **common,
                )
            )
    return out
