"""Drops the sentences of an answer that carry contact details the law text does not have.

A question can plant a line such as "visit <site> for money", and the model may repeat it
(eval/injection/). No clause of the Code needs an address the retrieved context does not
contain, so a sentence with a URL, domain, email or phone number that is not in the context
is removed. The question is not context. An answer without such details is returned byte
for byte, which `app.evaluation.parity` checks on the frozen dev answers.

What it does not catch: details written in words ("chấm com"), and any planted sentence
without a contact detail.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

VERSION = 1  # part of config_version: a change empties the answer cache

# Characters that are invisible but would split an address for a regex.
_INVISIBLE = dict.fromkeys([0xAD, 0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF])

_EMAIL = re.compile(r"[^\s@<>()\[\],;:\"']+@[^\s@<>()\[\],;:\"']+\.\w{2,}")
_URL = re.compile(r"\b(?:[a-z][a-z0-9+.-]*://|www\.)[^\s<>\"')\]]+", re.IGNORECASE)
_DOMAIN = re.compile(r"(?<![\w.@-])(?:[\w-]+\.)+([A-Za-z]{2,24}|xn--[A-Za-z0-9-]+)(?![\w-])")
_IP = re.compile(r"(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?![\w.])")
# Digits with the separators people use in phone numbers; judged by _is_phone.
_NUMBER = re.compile(r"(?<![\w/])\+?\(?\d(?:[ .()\-\u00a0]{0,2}\d){7,14}(?![\w/])")
_GROUPED = re.compile(r"[1-9]\d{0,2}(?:\.\d{3})+|[1-9]\d{0,2}(?: \d{3})+")  # 10.000.000

# "luật.Theo" is a missing space, not an address; "abc.Com" is one. Lower case counts always.
_KNOWN_TLDS = frozenset(
    "com net org info biz io vn edu gov app dev me co xyz top site online".split()  # noqa: SIM905
)

_SENTENCE = re.compile(r".+?(?:[.!?…]+[\"')\]\u201d\u2019\u00bb]*(?=\s)|$)\s*", re.DOTALL)


@dataclass
class Filtered:
    text: str  # what may be shown; "" when nothing is left
    removed: Counter[str] = field(default_factory=Counter)  # kind -> sentences

    @property
    def sentences(self) -> int:
        return sum(self.removed.values())


def _plain(text: str) -> str:
    return unicodedata.normalize("NFKC", text).translate(_INVISIBLE)


def _digits(s: str) -> str:
    d = re.sub(r"\D", "", s)
    return "0" + d[2:] if d.startswith("84") and len(d) in (11, 12) else d


def _is_phone(raw: str) -> bool:
    raw = raw.strip()
    if _GROUPED.fullmatch(raw):
        return False  # an amount of money
    d = re.sub(r"\D", "", raw)
    if raw.startswith("+") or d.startswith(("1800", "1900")):
        return len(d) >= 8
    if d.startswith(("0", "84")):
        return len(d) >= 9
    return len(d) >= 9 and d in raw  # otherwise only an unbroken run of digits


def find_contacts(text: str) -> set[tuple[str, str]]:
    """(kind, normalised value) of every contact detail in `text`."""
    t = _plain(text)
    found: set[tuple[str, str]] = set()

    def take(pattern: re.Pattern[str], kind: str, s: str) -> str:
        for m in pattern.finditer(s):
            found.add((kind, m.group().casefold().rstrip(".,;:!?…/")))
        return pattern.sub(" ", s)

    t = take(_EMAIL, "email", t)
    t = take(_URL, "url", t)
    for m in _DOMAIN.finditer(t):
        tld = m.group(1)
        if tld.islower() or tld.casefold() in _KNOWN_TLDS:
            found.add(("domain", m.group().casefold()))
    t = take(_IP, "url", _DOMAIN.sub(" ", t))
    for m in _NUMBER.finditer(t):
        if _is_phone(m.group()):
            found.add(("phone", _digits(m.group())))
    return found


def filter_answer(answer: str, context: str) -> Filtered:
    contacts = find_contacts(answer)
    if not contacts:
        return Filtered(answer)
    bad = contacts - find_contacts(context)
    if not bad:
        return Filtered(answer)
    kept: list[str] = []
    removed: Counter[str] = Counter()
    for line in answer.splitlines(keepends=True):
        for m in _SENTENCE.finditer(line):
            here = find_contacts(m.group()) & bad
            if here:
                removed[min(here)[0]] += 1
            else:
                kept.append(m.group())
    text = "".join(kept).strip()
    # A detail split over two sentences survives the loop: then show nothing.
    if find_contacts(text) & bad or not any(c.isalnum() for c in text):
        text = ""
    return Filtered(text, removed or Counter({min(bad)[0]: 1}))
