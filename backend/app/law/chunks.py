"""Chunk composition: one chunk per Khoản; an Điều without Khoản is one chunk.

Each chunk text starts with the article heading and the article's câu dẫn (intro),
so a clause is understandable on its own.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from app.law.metadata import LawMetadata
from app.law.models import ParsedLaw


@dataclass(frozen=True)
class Chunk:
    chunk_id: str  # "d25-k2", "d1"
    chapter: str
    chapter_title: str
    section: int | None
    article: int
    article_title: str
    clause: str | None
    text: str
    document_number: str
    consolidated_number: str
    text_effective_from: dt.date
    amended_points: tuple[str, ...] = ()
    amended_by: tuple[str, ...] = ()
    searchable: bool = True
    source_page: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def citation(self) -> str:
        return f"Khoản {self.clause} Điều {self.article}" if self.clause else f"Điều {self.article}"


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
            document_number=meta.document_number,
            consolidated_number=meta.consolidated_number,
            searchable=a.searchable,
            source_page=meta.source_page,
        )
        head = [a.heading, *a.intro]
        if not a.clauses:
            out.append(
                Chunk(
                    chunk_id=f"d{a.number}",
                    clause=None,
                    text="\n".join(head),
                    text_effective_from=meta.default_effective_from,
                    **common,
                )
            )
            continue
        for c in a.clauses:
            assert c.text_effective_from is not None
            out.append(
                Chunk(
                    chunk_id=f"d{a.number}-k{c.number}",
                    clause=c.number,
                    text="\n".join([*head, *c.lines]),
                    text_effective_from=c.text_effective_from,
                    amended_points=tuple(c.amended_points),
                    amended_by=tuple(c.amended_by),
                    **common,
                )
            )
    return out
