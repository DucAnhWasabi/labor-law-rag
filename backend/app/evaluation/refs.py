"""Finds the Điều/Khoản references written in an answer's text.

Recognised forms (case-insensitive):

    khoản 1 Điều 139            điểm a khoản 1 Điều 35 (the điểm is ignored)
    khoản 1, 2 và 3 Điều 25     các khoản 1, 3 và 5 Điều 139
    khoản 1 và khoản 2 Điều 98  khoản 1 đến khoản 4 Điều 124   khoản 8a Điều 154
    Điều 106                    các điều 200, 201 và 202       Điều 35 và Điều 36
    Khoản 1, Điều 35

A bare "khoản 2" with no Điều after it is ambiguous and is not counted.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_NUM = r"\d+[a-zđ]?"
# A list item must not be a quantity ("Điều 113, 12 ngày").
_NOT_QTY = r"(?!\s*(?:%|ngày|tháng|năm|giờ|tuổi|phút|tuần|lần|người|triệu|đồng))"
_SEP = r"\s*(?:,|và|hoặc|đến|tới|-|\u2013)\s*"
_CLAUSES = re.compile(
    rf"(?:các\s+)?khoản\s+(?P<cl>{_NUM}{_NOT_QTY}(?:{_SEP}(?:khoản\s+)?{_NUM}{_NOT_QTY})*)"
    rf"\s*,?\s*(?:của\s+)?điều\s+(?P<art>\d+)\b",
    re.IGNORECASE,
)
_ARTICLES = re.compile(
    rf"(?:các\s+)?điều\s+(?P<arts>\d+\b{_NOT_QTY}(?:\s*(?:,|và|hoặc)\s*(?:điều\s+)?\d+\b{_NOT_QTY})*)",
    re.IGNORECASE,
)
_ITEM = re.compile(rf"({_NUM})")


@dataclass(frozen=True, order=True)
class Ref:
    article: int
    clause: str | None = None  # None: the whole Điều

    @property
    def chunk_id(self) -> str:
        return f"d{self.article}-k{self.clause}" if self.clause else f"d{self.article}"

    def __str__(self) -> str:
        return f"khoản {self.clause} Điều {self.article}" if self.clause else f"Điều {self.article}"


def _clause_list(text: str) -> list[str]:
    parts = re.split(r"\s*(đến|tới|-|\u2013)\s*", text, flags=re.IGNORECASE)
    out: list[str] = []
    i = 0
    while i < len(parts):
        nums = _ITEM.findall(parts[i])
        if i + 2 < len(parts) and parts[i + 1].lower() in ("đến", "tới", "-", "\u2013"):
            right = _ITEM.findall(parts[i + 2])
            if nums and right and nums[-1].isdigit() and right[0].isdigit():
                lo, hi = int(nums[-1]), int(right[0])
                out += nums[:-1] + [str(n) for n in range(lo, hi + 1)] + right[1:]
                i += 3
                continue
        out += nums
        i += 1
    return out


def find_refs(text: str) -> list[Ref]:
    """All references in order of appearance, without duplicates."""
    found: list[tuple[int, Ref]] = []
    taken: list[tuple[int, int]] = []
    for m in _CLAUSES.finditer(text):
        art = int(m.group("art"))
        for c in _clause_list(m.group("cl")):
            found.append((m.start(), Ref(art, c.lower())))
        taken.append(m.span())
    pos = 0
    while m := _ARTICLES.search(text, pos):
        inside = next((b for a, b in taken if a <= m.start() < b), None)
        if inside is not None:  # "Điều 35" of "khoản 1 Điều 35": look again after it
            pos = inside
            continue
        for a in re.findall(r"\d+", m.group("arts")):
            found.append((m.start(), Ref(int(a))))
        pos = m.end()
    seen: set[Ref] = set()
    out: list[Ref] = []
    for _, r in sorted(found, key=lambda x: x[0]):
        if r not in seen:
            seen.add(r)
            out.append(r)
    return out


def article_of(chunk_id: str) -> int:
    return int(chunk_id[1:].split("-", 1)[0])


def ref_grounded(ref: Ref, cited: list[str]) -> bool:
    """A clause reference must name a cited chunk; an article reference must name the
    article of at least one cited chunk."""
    if ref.clause is None:
        return any(article_of(c) == ref.article for c in cited)
    return ref.chunk_id in cited


def ref_exists(ref: Ref, chunk_ids: set[str]) -> bool:
    if ref.clause is None:
        return any(article_of(c) == ref.article for c in chunk_ids)
    return ref.chunk_id in chunk_ids
