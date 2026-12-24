"""Điều/Khoản references written in answer text."""

import pytest

from app.evaluation.refs import Ref, find_refs, ref_exists, ref_grounded


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("theo khoản 1 Điều 139", [Ref(139, "1")]),
        ("điểm a khoản 1 Điều 35 quy định", [Ref(35, "1")]),
        ("Khoản 1, Điều 35", [Ref(35, "1")]),
        ("khoản 1, 2 và 3 Điều 25", [Ref(25, "1"), Ref(25, "2"), Ref(25, "3")]),
        ("các khoản 1, 3 và 5 Điều 139", [Ref(139, "1"), Ref(139, "3"), Ref(139, "5")]),
        ("khoản 1 và khoản 2 Điều 98", [Ref(98, "1"), Ref(98, "2")]),
        ("khoản 1 đến khoản 4 Điều 124", [Ref(124, str(n)) for n in range(1, 5)]),
        ("khoản 8a Điều 154", [Ref(154, "8a")]),
        ("Điều 106", [Ref(106)]),
        ("các điều 200, 201 và 202", [Ref(200), Ref(201), Ref(202)]),
        ("Điều 35 và Điều 36", [Ref(35), Ref(36)]),
        ("theo Điều 113, 12 ngày làm việc", [Ref(113)]),  # 12 is a quantity
        ("khoản 2 quy định", []),  # a bare khoản is ambiguous
        ("điều kiện làm việc", []),
        ("Khoản 1 Điều 35 và khoản 1 Điều 35", [Ref(35, "1")]),  # no duplicates
    ],
)
def test_find_refs(text, expected) -> None:
    assert find_refs(text) == expected


def test_order_of_appearance() -> None:
    text = "Điều 46 áp dụng; xem thêm khoản 2 Điều 41."
    assert find_refs(text) == [Ref(46), Ref(41, "2")]


def test_chunk_ids_and_grounding() -> None:
    assert Ref(139, "1").chunk_id == "d139-k1" and Ref(106).chunk_id == "d106"
    assert ref_grounded(Ref(36), ["d36-k2"])  # article reference: any clause of it
    assert not ref_grounded(Ref(36, "1"), ["d36-k2"])
    ids = {"d106", "d36-k1", "d36-k2"}
    assert ref_exists(Ref(36), ids) and ref_exists(Ref(106), ids)
    assert not ref_exists(Ref(36, "9"), ids)
