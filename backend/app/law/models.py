"""Data model of the parsed law. Plain dataclasses, no I/O."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Literal

FootnoteScope = Literal["clause", "point", "article", "other"]


@dataclass(frozen=True)
class Paragraph:
    """One body paragraph as read from document.xml."""

    index: int  # position among top-level body paragraphs
    raw_text: str  # every w:t, including hand-typed footnote marks (NFC)
    text: str  # footnote marks removed, whitespace normalised
    footnote_ids: tuple[int, ...] = ()
    removed_marks: tuple[str, ...] = ()  # hand-typed mark strings stripped from raw_text


@dataclass(frozen=True)
class Footnote:
    id: int
    text: str  # without the leading hand-typed number
    scope: FootnoteScope
    effective_from: dt.date | None  # only for clause/point/article scopes
    amended_by: str | None  # e.g. "điểm a khoản 1 Điều 43 của Luật ... số 124/2025/QH15"
    kind: str | None  # "sửa đổi, bổ sung" | "bổ sung" | "sửa đổi" | "bãi bỏ"


@dataclass
class Point:
    label: str  # "a", "đ", ...
    lines: list[str] = field(default_factory=list)
    footnote_ids: list[int] = field(default_factory=list)


@dataclass
class Clause:
    number: str  # "1", "8a"
    lines: list[str] = field(default_factory=list)  # every paragraph, points included
    points: list[Point] = field(default_factory=list)
    footnote_ids: list[int] = field(default_factory=list)  # clause- and point-level
    text_effective_from: dt.date | None = None  # set by the parser; never None after parse
    amended_points: list[str] = field(default_factory=list)
    amended_by: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


@dataclass
class Article:
    number: int
    title: str
    heading: str  # "Điều 25. Thời gian thử việc"
    chapter: str  # roman numeral
    section: int | None  # Mục number within the chapter
    intro: list[str] = field(default_factory=list)  # câu dẫn / whole body if no clauses
    clauses: list[Clause] = field(default_factory=list)
    footnote_ids: list[int] = field(default_factory=list)  # on the heading
    searchable: bool = True


@dataclass
class Section:
    number: int
    heading: str
    title_lines: list[str] = field(default_factory=list)

    @property
    def title(self) -> str:
        return " ".join(self.title_lines)


@dataclass
class Chapter:
    number: str  # roman numeral
    heading: str
    title_lines: list[str] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    footnote_ids: list[int] = field(default_factory=list)

    @property
    def title(self) -> str:
        return " ".join(self.title_lines)


@dataclass
class ParsedLaw:
    chapters: list[Chapter]
    articles: list[Article]
    footnotes: dict[int, Footnote]
    preamble_footnote_ids: list[int]

    def article(self, number: int) -> Article:
        for a in self.articles:
            if a.number == number:
                return a
        raise KeyError(number)

    def clause(self, article: int, clause: str) -> Clause:
        for c in self.article(article).clauses:
            if c.number == clause:
                return c
        raise KeyError((article, clause))
