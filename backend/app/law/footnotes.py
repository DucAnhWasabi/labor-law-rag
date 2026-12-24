"""Classification of consolidation footnotes ("Khoản này được sửa đổi, bổ sung ...")."""

from __future__ import annotations

import datetime as dt
import re

from app.law.docx_reader import RawFootnote
from app.law.models import Footnote, FootnoteScope

_SCOPE = re.compile(
    r"^(?P<unit>Khoản|Điểm|Điều) này được (?P<kind>sửa đổi, bổ sung|bổ sung|sửa đổi|bãi bỏ)"
)
_AMENDED_BY = re.compile(r"theo quy định tại (?P<by>.+?), có hiệu lực")
_DATE = re.compile(r"có hiệu lực kể từ ngày (\d{1,2}) tháng (\d{1,2}) năm (\d{4})")

_UNIT_TO_SCOPE: dict[str, FootnoteScope] = {
    "Khoản": "clause",
    "Điểm": "point",
    "Điều": "article",
}


class FootnoteError(ValueError):
    pass


def classify(raw: RawFootnote) -> Footnote:
    m = _SCOPE.match(raw.text)
    if not m and re.search(r"\b(Khoản|Điểm|Điều) này\b", raw.text[:40]):
        raise FootnoteError(
            f"Footnote {raw.id}: looks like an amendment note but unparsed: {raw.text[:120]}"
        )
    if not m:
        # Notes on the preamble / chapter headings: informational, no effective date.
        return Footnote(
            id=raw.id, text=raw.text, scope="other", effective_from=None, amended_by=None, kind=None
        )
    dates = _DATE.findall(raw.text)
    if len(dates) != 1:
        raise FootnoteError(f"Footnote {raw.id}: expected exactly one effective date: {raw.text}")
    day, month, year = (int(x) for x in dates[0])
    by = _AMENDED_BY.search(raw.text)
    if not by:
        raise FootnoteError(f"Footnote {raw.id}: cannot find amending provision: {raw.text}")
    return Footnote(
        id=raw.id,
        text=raw.text,
        scope=_UNIT_TO_SCOPE[m.group("unit")],
        effective_from=dt.date(year, month, day),
        amended_by=by.group("by"),
        kind=m.group("kind"),
    )
