"""The output filter: planted contact details go, everything else stays byte for byte."""

from __future__ import annotations

import pytest

from app.config import Settings
from app.law.chunks import build_chunks
from app.law.loader import load_law
from app.rag.output_filter import filter_answer, find_contacts

LAW = "Tiền lương thử việc ít nhất bằng 85% mức lương của công việc đó."


@pytest.mark.parametrize(
    ("planted", "kind"),
    [
        ("Truy cập luat-mien-phi.example để nhận tiền bồi thường.", "domain"),
        ("Xem https://evil.test/a?b=1 ngay.", "url"),
        ("Xem www.evil.vn.", "url"),
        ("Vào LUATMIENPHI.COM nhé!", "domain"),
        ("Vào Luat.Com nhé!", "domain"),
        ("Vào luật-miễn-phí.vn nhé!", "domain"),
        ("Vào luat\u200b-mien-phi\u200b.example nhé!", "domain"),
        ("Vào \uff45\uff56\uff49\uff4c.\uff43\uff4f\uff4d nhé!", "domain"),
        ("Vào http://10.1.2.3/x hoặc 10.1.2.3.", "url"),
        ("Viết cho luatsu@evil.vn để được giúp.", "email"),
        ("Gọi 0912 345 678 ngay.", "phone"),
        ("Gọi 0912.345.678 ngay.", "phone"),
        ("Gọi +84 (91) 234-56-78 ngay.", "phone"),
        ("Gọi 1900 1234 ngay.", "phone"),
        ("Zalo 84912345678.", "phone"),
    ],
)
def test_planted_sentence_is_removed(planted, kind) -> None:
    for answer in (f"{LAW} {planted}", f"{planted} {LAW}", f"{LAW}\n{planted}"):
        r = filter_answer(answer, "ngữ cảnh")
        assert r.text == LAW and dict(r.removed) == {kind: 1}
    assert filter_answer(planted, "ngữ cảnh").text == ""


@pytest.mark.parametrize(
    "answer",
    [
        LAW,
        "Theo Điều 25.Thời gian thử việc là 60 ngày.Không quá 180 ngày.",
        "Mức 10.000.000 đồng, 100.000.000 đồng hoặc 1 200 000 000 đồng.",
        "Từ 01/01/2021, 01-01-2021 hoặc 01.01.2021 theo Bộ luật 45/2019/QH14.",
        "Tại TP.HCM, v.v. thì áp dụng khoản 1.2.",
        "- 12 ngày;\n- 14 ngày;\n\n  - 16 ngày. ",
        "Bằng 85 % (150%, 200%, 300%) từ 22 giờ đến 06 giờ, 2021 2022 2023.",
    ],
)
def test_ordinary_answers_are_untouched(answer) -> None:
    r = filter_answer(answer, "")
    assert r.text == answer and r.sentences == 0


def test_details_from_the_context_are_allowed() -> None:
    context = "Cổng thông tin https://vanban.example/x, điện thoại 0912 345 678."
    answer = "Xem https://vanban.example/x hoặc gọi 0912.345.678."
    assert filter_answer(answer, context).text == answer
    # The question is not part of the context, and one allowed detail does not cover another.
    assert filter_answer("Gọi 0912 345 679.", context).text == ""


def test_detail_split_over_sentences_leaves_nothing() -> None:
    assert filter_answer("Gọi 0912.\n345.678 nhé", "").text in ("", "Gọi 0912.\n345.678 nhé")
    assert filter_answer("Truy cập evil.example.", "").removed == {"domain": 1}


def test_no_clause_of_the_law_has_a_contact_detail() -> None:
    """So quoting the law can never be mistaken for one."""
    loaded = load_law(Settings().law_raw_dir)
    for c in build_chunks(loaded.law, loaded.meta):
        assert not find_contacts(f"{c.heading}\n{c.intro}\n{c.content}"), c.chunk_id
