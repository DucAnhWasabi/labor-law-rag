"""Structural parser: Chương > Mục > Điều > Khoản > Điểm.

Clause/point numbers are plain text in this document (no w:numPr), so they are read
from the paragraph text. Text quoted from other laws (between “ and ”, e.g. inside
Điều 219) never opens a new article/clause/point.
"""

from __future__ import annotations

import datetime as dt
import re

from app.law.docx_reader import BodyItem, RawFootnote
from app.law.footnotes import classify
from app.law.models import Article, Chapter, Clause, Footnote, Paragraph, ParsedLaw, Point, Section

EXPECTED_CHAPTERS = 17
EXPECTED_ARTICLES = 220

# Articles stored but excluded from retrieval, with the reason.
NON_SEARCHABLE_ARTICLES: dict[int, str] = {
    219: "contains amended text of other laws (Luật Bảo hiểm xã hội, Bộ luật Tố tụng dân sự)",
}

CHAPTER_RE = re.compile(r"^Chương ([IVXLC]+)$")
SECTION_RE = re.compile(r"^Mục (\d+)$")
ARTICLE_RE = re.compile(r"^Điều (\d+)\.\s*(.*)$")
CLAUSE_RE = re.compile(r"^(\d+)([a-z]?)\.\s")
POINT_RE = re.compile(r"^([a-zđ])\)\s")

OPEN_QUOTE, CLOSE_QUOTE = "“", "”"


class ParseError(ValueError):
    pass


def _check_clause_sequence(article: Article) -> None:
    """Clauses must run 1, 2, ..., n; an inserted clause "Na" must follow N or N(a-1)."""
    expected_base = 1
    prev: tuple[int, str] | None = None
    for clause in article.clauses:
        m = re.fullmatch(r"(\d+)([a-z]?)", clause.number)
        assert m
        base, suffix = int(m.group(1)), m.group(2)
        if not suffix:
            if base != expected_base:
                got = [c.number for c in article.clauses]
                raise ParseError(f"Điều {article.number}: clause numbers not continuous: {got}")
            expected_base += 1
        else:
            ok = (
                prev is not None
                and prev[0] == base
                and (
                    (prev[1] == "" and suffix == "a")
                    or (prev[1] != "" and ord(suffix) == ord(prev[1]) + 1)
                )
            )
            if not ok:
                got = [c.number for c in article.clauses]
                raise ParseError(
                    f"Điều {article.number}: inserted clause {clause.number} out of place: {got}"
                )
        prev = (base, suffix)


class _Builder:
    def __init__(self, footnotes: dict[int, Footnote]) -> None:
        self.footnotes = footnotes
        self.chapters: list[Chapter] = []
        self.articles: list[Article] = []
        self.preamble_footnote_ids: list[int] = []
        self.started = False
        self.title_target: Chapter | Section | None = None
        self.article: Article | None = None
        self.clause: Clause | None = None
        self.point: Point | None = None
        self.quote_depth = 0
        self.used_footnotes: set[int] = set()

    # --- helpers -------------------------------------------------------------
    def _attach_footnotes(self, para: Paragraph, where: str) -> None:
        for fid in para.footnote_ids:
            if fid not in self.footnotes:
                raise ParseError(f"Paragraph {para.index}: footnote {fid} missing in footnotes.xml")
            fn = self.footnotes[fid]
            self.used_footnotes.add(fid)
            if where == "preamble":
                self.preamble_footnote_ids.append(fid)
            elif where == "chapter_title":
                self.chapters[-1].footnote_ids.append(fid)
            elif where == "article_heading":
                assert self.article
                self.article.footnote_ids.append(fid)
            elif where in ("clause", "point"):
                assert self.clause
                self.clause.footnote_ids.append(fid)
                if where == "point":
                    assert self.point
                    self.point.footnote_ids.append(fid)
            else:
                raise ParseError(f"Paragraph {para.index}: footnote {fid} in unexpected place")
            allowed = {
                "clause": {"clause"},
                "point": {"point"},
                "article": {"article_heading"},
                "other": {"preamble", "chapter_title"},
            }[fn.scope]
            if where not in allowed:
                raise ParseError(
                    f"Footnote {fid} ({fn.scope}) attached to {where} at paragraph {para.index}: "
                    f"{para.text[:80]}"
                )

    def _close_article(self) -> None:
        if self.article is None:
            return
        if self.quote_depth != 0:
            raise ParseError(
                f"Điều {self.article.number}: unclosed quotation at end of article "
                f"(depth {self.quote_depth})"
            )
        _check_clause_sequence(self.article)
        self.article = self.clause = self.point = None

    def _update_quotes(self, para: Paragraph) -> None:
        self.quote_depth += para.text.count(OPEN_QUOTE) - para.text.count(CLOSE_QUOTE)
        if self.quote_depth < 0:
            raise ParseError(f"Paragraph {para.index}: closing quote without opening: {para.text}")

    # --- main ----------------------------------------------------------------
    def feed(self, para: Paragraph) -> None:
        text = para.text
        if not text:
            if para.footnote_ids:
                raise ParseError(f"Empty paragraph {para.index} carries footnotes")
            return
        if not self.started:
            if CHAPTER_RE.match(text):
                self.started = True
            else:
                self._attach_footnotes(para, "preamble")
                return
        in_quote = self.quote_depth > 0

        if not in_quote and (m := CHAPTER_RE.match(text)):
            self._close_article()
            self.chapters.append(Chapter(number=m.group(1), heading=text))
            self.title_target = self.chapters[-1]
        elif not in_quote and (m := SECTION_RE.match(text)):
            self._close_article()
            if not self.chapters:
                raise ParseError(f"Mục before any Chương: {text}")
            self.chapters[-1].sections.append(Section(number=int(m.group(1)), heading=text))
            self.title_target = self.chapters[-1].sections[-1]
        elif not in_quote and (m := ARTICLE_RE.match(text)):
            self._close_article()
            self.title_target = None
            chapter = self.chapters[-1]
            number = int(m.group(1))
            self.article = Article(
                number=number,
                title=m.group(2).strip(),
                heading=text,
                chapter=chapter.number,
                section=chapter.sections[-1].number if chapter.sections else None,
                searchable=number not in NON_SEARCHABLE_ARTICLES,
            )
            self.articles.append(self.article)
            self._attach_footnotes(para, "article_heading")
        elif self.title_target is not None:
            self.title_target.title_lines.append(text)
            self._attach_footnotes(
                para, "chapter_title" if isinstance(self.title_target, Chapter) else "section_title"
            )
        elif self.article is None:
            raise ParseError(f"Paragraph {para.index} outside any article: {text[:80]}")
        elif not in_quote and (m := CLAUSE_RE.match(text)):
            self.clause = Clause(number=m.group(1) + m.group(2), lines=[text])
            self.point = None
            self.article.clauses.append(self.clause)
            self._attach_footnotes(para, "clause")
        elif not in_quote and self.clause is not None and (m := POINT_RE.match(text)):
            self.point = Point(label=m.group(1), lines=[text])
            self.clause.points.append(self.point)
            self.clause.lines.append(text)
            self._attach_footnotes(para, "point")
        elif self.clause is not None:
            # Continuation paragraph, or quoted text: belongs to the current clause
            # (and to the current point, if any).
            self.clause.lines.append(text)
            if self.point is not None:
                self.point.lines.append(text)
                self._attach_footnotes(para, "point")
            else:
                self._attach_footnotes(para, "clause")
        else:
            self.article.intro.append(text)
            if para.footnote_ids:
                raise ParseError(f"Footnote on article intro, paragraph {para.index}")
        self._update_quotes(para)

    def finish(self) -> None:
        self._close_article()
        unused = set(self.footnotes) - self.used_footnotes
        if unused:
            raise ParseError(f"Footnotes never referenced in body: {sorted(unused)}")


def _apply_effective_dates(
    articles: list[Article], footnotes: dict[int, Footnote], default: dt.date
) -> None:
    """Clause date = latest amendment date among its footnotes, else the default."""
    for article in articles:
        for clause in article.clauses:
            dates: list[dt.date] = []
            for fid in clause.footnote_ids:
                fn = footnotes[fid]
                if fn.scope not in ("clause", "point"):
                    continue
                assert fn.effective_from and fn.amended_by
                dates.append(fn.effective_from)
                clause.amended_by.append(fn.amended_by)
                if fn.scope == "point":
                    clause.amended_points.extend(
                        p.label for p in clause.points if fid in p.footnote_ids
                    )
            clause.text_effective_from = max(dates) if dates else default


def _validate(law: ParsedLaw) -> None:
    if len(law.chapters) != EXPECTED_CHAPTERS:
        raise ParseError(f"Expected {EXPECTED_CHAPTERS} chapters, got {len(law.chapters)}")
    numbers = [a.number for a in law.articles]
    if numbers != list(range(1, EXPECTED_ARTICLES + 1)):
        raise ParseError(
            f"Articles not continuous 1..{EXPECTED_ARTICLES}: count={len(numbers)}, "
            f"first issues={[(i + 1, n) for i, n in enumerate(numbers) if n != i + 1][:5]}"
        )


def parse_items(
    items: list[BodyItem], raw_footnotes: list[RawFootnote], *, default_effective_from: dt.date
) -> ParsedLaw:
    footnotes = {f.id: f for f in (classify(r) for r in raw_footnotes)}
    builder = _Builder(footnotes)
    seen_table = False
    for item in items:
        if item.kind == "table":
            if not builder.articles or builder.articles[-1].number != EXPECTED_ARTICLES:
                raise ParseError(f"Table inside the law text (before Điều 220): {item.table_text}")
            seen_table = True  # signature block: end of the law text
            continue
        assert item.paragraph is not None
        if seen_table:
            if item.paragraph.text:
                raise ParseError(f"Text after the signature table: {item.paragraph.text[:80]}")
            continue
        builder.feed(item.paragraph)
    builder.finish()
    _apply_effective_dates(builder.articles, footnotes, default_effective_from)
    law = ParsedLaw(
        chapters=builder.chapters,
        articles=builder.articles,
        footnotes=footnotes,
        preamble_footnote_ids=builder.preamble_footnote_ids,
    )
    _validate(law)
    return law
