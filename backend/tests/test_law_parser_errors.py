"""Failure modes of the parser, footnote classifier and integrity check (synthetic input)."""

import dataclasses
import datetime as dt

import pytest

from app.law.docx_reader import BodyItem, RawFootnote
from app.law.footnotes import FootnoteError, classify
from app.law.integrity import IntegrityError, check
from app.law.models import Paragraph
from app.law.parser import ParseError, parse_items

D = dt.date(2021, 1, 1)


def _items(*lines: str) -> list[BodyItem]:
    return [
        BodyItem(kind="p", paragraph=Paragraph(index=i, raw_text=s, text=s))
        for i, s in enumerate(lines)
    ]


def _full_law(extra_clause_lines: dict[int, list[str]] | None = None) -> list[str]:
    """17 chapters, 220 articles, each with clause 1 (overridable per article)."""
    out = ["Quốc hội ban hành Bộ luật Lao động."]
    art = 1
    for ch in range(1, 18):
        out += [f"Chương {_roman(ch)}", f"TÊN CHƯƠNG {ch}"]
        for _ in range(13 if ch < 17 else 220 - 16 * 13):
            out.append(f"Điều {art}. Tiêu đề {art}")
            out += (extra_clause_lines or {}).get(art, ["1. Nội dung."])
            art += 1
    return out


def _roman(n: int) -> str:
    vals = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, s in vals:
        while n >= v:
            out += s
            n -= v
    return out


def test_synthetic_full_law_parses() -> None:
    law = parse_items(_items(*_full_law()), [], default_effective_from=D)
    assert len(law.articles) == 220


def test_clause_gap_raises() -> None:
    lines = _full_law({5: ["1. Một.", "3. Ba."]})
    with pytest.raises(ParseError, match="Điều 5: clause numbers not continuous"):
        parse_items(_items(*lines), [], default_effective_from=D)


def test_inserted_clause_without_base_raises() -> None:
    lines = _full_law({5: ["1. Một.", "2a. Hai a."]})
    with pytest.raises(ParseError, match="inserted clause 2a out of place"):
        parse_items(_items(*lines), [], default_effective_from=D)


def test_unclosed_quote_raises() -> None:
    lines = _full_law({7: ["1. Sửa đổi như sau:", "“Điều 3. Nội dung"]})
    with pytest.raises(ParseError, match="Điều 7: unclosed quotation"):
        parse_items(_items(*lines), [], default_effective_from=D)


def test_quoted_article_does_not_start_new_article() -> None:
    lines = _full_law({7: ["1. Sửa đổi như sau:", "“Điều 3. Nội dung", "1. Khoản trích.”"]})
    law = parse_items(_items(*lines), [], default_effective_from=D)
    assert [c.number for c in law.article(7).clauses] == ["1"]
    assert law.article(7).clauses[0].lines[-1] == "1. Khoản trích.”"


def test_wrong_chapter_count_raises() -> None:
    lines = _full_law()
    lines.remove("Chương XVII")
    lines.remove("TÊN CHƯƠNG 17")
    with pytest.raises(ParseError, match="Expected 17 chapters"):
        parse_items(_items(*lines), [], default_effective_from=D)


def test_missing_article_raises() -> None:
    lines = [s for s in _full_law() if not s.startswith("Điều 100.")]
    with pytest.raises(ParseError):
        parse_items(_items(*lines), [], default_effective_from=D)


def test_table_inside_law_raises() -> None:
    items = _items(*_full_law())
    items.insert(10, BodyItem(kind="table", table_text="x"))
    with pytest.raises(ParseError, match="Table inside the law text"):
        parse_items(items, [], default_effective_from=D)


def test_clause_footnote_on_wrong_element_raises() -> None:
    items = _items(*_full_law())
    # Attach a clause-scope footnote to a chapter title line.
    idx = next(i for i, it in enumerate(items) if it.paragraph.text == "TÊN CHƯƠNG 2")
    items[idx] = BodyItem(
        kind="p", paragraph=dataclasses.replace(items[idx].paragraph, footnote_ids=(1,))
    )
    fn = RawFootnote(
        id=1,
        text="Khoản này được sửa đổi, bổ sung theo quy định tại khoản 1 Điều 2 của Luật X, "
        "có hiệu lực kể từ ngày 01 tháng 01 năm 2026.",
    )
    with pytest.raises(ParseError, match="attached to chapter_title"):
        parse_items(items, [fn], default_effective_from=D)


def test_classify_footnote() -> None:
    fn = classify(
        RawFootnote(
            id=4,
            text="Khoản này được sửa đổi, bổ sung theo quy định tại khoản 1 Điều 29 của "
            "Luật Dân số số 113/2025/QH15, có hiệu lực kể từ ngày 01 tháng 7 năm 2026.",
        )
    )
    assert fn.scope == "clause"
    assert fn.effective_from == dt.date(2026, 7, 1)
    assert fn.amended_by == "khoản 1 Điều 29 của Luật Dân số số 113/2025/QH15"
    assert fn.kind == "sửa đổi, bổ sung"


def test_classify_unparseable_amendment_note_raises() -> None:
    with pytest.raises(FootnoteError):
        classify(RawFootnote(id=9, text="Khoản này được thay thế bởi Luật Y."))


def test_integrity_detects_dropped_line() -> None:
    items = _items(*_full_law({3: ["1. Một.", "Đoạn tiếp nối."]}))
    law = parse_items(items, [], default_effective_from=D)
    assert check(law, items).paragraphs == len(items) - 1  # preamble excluded
    law.article(3).clauses[0].lines.pop()
    with pytest.raises(IntegrityError, match="Đoạn tiếp nối"):
        check(law, items)


def test_integrity_rejects_unexplained_change() -> None:
    items = _items(*_full_law())
    law = parse_items(items, [], default_effective_from=D)
    law.article(3).clauses[0].lines[0] = "1. Nội dung khác."
    with pytest.raises(IntegrityError):
        check(law, items)
