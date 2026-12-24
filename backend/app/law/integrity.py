"""Integrity check: the parsed tree, serialized back, must equal the source text.

Source = raw text (every w:t) of each non-empty body paragraph from "Chương I" up to
the signature table. Serialized = lines rebuilt from the tree (chapters, sections,
articles, intros, clauses). After removing all whitespace, the only allowed
difference is the deletion of the hand-typed footnote marks recorded for that
paragraph.
"""

from __future__ import annotations

import difflib
import re
from collections import Counter
from dataclasses import dataclass

from app.law.docx_reader import BodyItem
from app.law.models import Paragraph, ParsedLaw
from app.law.parser import CHAPTER_RE


class IntegrityError(ValueError):
    pass


@dataclass(frozen=True)
class IntegrityReport:
    paragraphs: int
    identical: int
    differing_only_by_marks: list[tuple[int, str, tuple[str, ...]]]  # (index, text, marks)


def serialize(law: ParsedLaw) -> list[str]:
    out: list[str] = []
    for chapter in law.chapters:
        out.append(chapter.heading)
        out.extend(chapter.title_lines)
        sections = {s.number: s for s in chapter.sections}
        emitted_sections: set[int] = set()
        for article in (a for a in law.articles if a.chapter == chapter.number):
            if article.section is not None and article.section not in emitted_sections:
                s = sections[article.section]
                out.append(s.heading)
                out.extend(s.title_lines)
                emitted_sections.add(article.section)
            out.append(article.heading)
            out.extend(article.intro)
            for clause in article.clauses:
                out.extend(clause.lines)
        missing = set(sections) - emitted_sections
        if missing:
            raise IntegrityError(f"Chương {chapter.number}: Mục without articles: {missing}")
    return out


def source_paragraphs(items: list[BodyItem]) -> list[Paragraph]:
    out: list[Paragraph] = []
    started = False
    for item in items:
        if item.kind == "table" and started:
            break
        if item.kind != "p":
            continue
        assert item.paragraph is not None
        p = item.paragraph
        if not started and CHAPTER_RE.match(p.text):
            started = True
        if started and p.raw_text.strip():
            out.append(p)
    return out


def _key(s: str) -> str:
    return re.sub(r"\s+", "", s)


def check(law: ParsedLaw, items: list[BodyItem]) -> IntegrityReport:
    src = source_paragraphs(items)
    ser = serialize(law)
    src_keys = [_key(p.raw_text) for p in src]
    ser_keys = [_key(s) for s in ser]

    problems: list[str] = []
    marked: list[tuple[int, str, tuple[str, ...]]] = []
    identical = 0
    sm = difflib.SequenceMatcher(None, src_keys, ser_keys, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            identical += i2 - i1
            continue
        if op == "replace" and (i2 - i1) == (j2 - j1):
            for k in range(i2 - i1):
                p, s_key = src[i1 + k], ser_keys[j1 + k]
                deleted, bad = _char_diff(src_keys[i1 + k], s_key)
                if not bad and Counter(deleted) == Counter(p.removed_marks) and deleted:
                    marked.append((p.index, ser[j1 + k], p.removed_marks))
                else:
                    problems.append(_render(src[i1:i2], ser[j1:j2]))
                    break
            continue
        problems.append(_render(src[i1:i2], ser[j1:j2]))

    if problems:
        raise IntegrityError("Parsed text does not match source:\n" + "\n".join(problems))
    return IntegrityReport(paragraphs=len(src), identical=identical, differing_only_by_marks=marked)


def _char_diff(a: str, b: str) -> tuple[list[str], bool]:
    """Return (deleted substrings, has_other_changes) to turn a into b."""
    deleted: list[str] = []
    bad = False
    for op, i1, i2, _j1, _j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "delete":
            deleted.append(a[i1:i2])
        elif op != "equal":
            bad = True
    return deleted, bad


def _render(src: list[Paragraph], ser: list[str]) -> str:
    return "\n".join(
        difflib.unified_diff(
            [p.raw_text for p in src], ser, fromfile="source", tofile="parsed", lineterm="", n=1
        )
    )
