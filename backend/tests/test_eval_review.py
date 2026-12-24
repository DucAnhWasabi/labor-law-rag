"""Review CLI (front end of ReviewStore): shows the law text, validates every change,
saves at once, never moves an item between dev and test, never marks verified without `a`."""

import pytest

from app.config import Settings
from app.evaluation import dataset as ds
from app.evaluation.dataset import EvalItem
from app.evaluation.review import Reviewer, fold
from app.evaluation.review_store import ReviewStore
from app.law.chunks import build_chunks
from app.law.loader import load_law


@pytest.fixture(scope="module")
def chunks():
    loaded = load_law(Settings().law_raw_dir)
    return build_chunks(loaded.law, loaded.meta)


def _setup(tmp_path, chunks, answers, items=None):
    items = items or [
        EvalItem(
            "a",
            "Thử việc mấy ngày?",
            "direct",
            ["d25-k2"],
            "Không quá 60 ngày (khoản 2 Điều 25), xem thêm khoản 1 Điều 26.",
            "dev",
        ),
        EvalItem("b", "Câu xấu?", "direct", ["d26"], "x", "test"),
    ]
    path = tmp_path / "qa.jsonl"
    ds.save(path, items)
    out: list[str] = []
    feed = iter(answers)
    store = ReviewStore(path, chunks)
    r = Reviewer(store, input_fn=lambda _: next(feed), print_fn=out.append)
    return r, path, out


def _saved(path) -> dict[str, EvalItem]:
    return {i.id: i for i in ds.load(path)}


def test_show_has_gold_verbatim_neighbours_and_named_clauses(tmp_path, chunks) -> None:
    r, _, out = _setup(tmp_path, chunks, [])
    r.show(r.store.items[0])
    text = "\n".join(out)
    assert "Không quá 60 ngày đối với công việc có chức danh nghề nghiệp" in text
    assert "[d25-k1]" in text and "[d25-k3]" in text  # neighbours
    assert "câu dẫn: Thời gian thử việc do hai bên thỏa thuận" in text
    assert "khoản 1 Điều 26: KHÔNG TỒN TẠI" in text  # Điều 26 has no khoản


def test_accept_edit_drop(tmp_path, chunks) -> None:
    answers = ["e r", "Không quá 60 ngày (khoản 2 Điều 25).", "a", "d", "trùng câu khác"]
    r, path, _ = _setup(tmp_path, chunks, answers)
    assert r.review(["a", "b"]) == "done"
    saved = _saved(path)
    assert list(saved) == ["a"]
    assert saved["a"].verified and saved["a"].reference_answer.endswith("(khoản 2 Điều 25).")
    dropped = ds.load(ds.dropped_path(path))
    assert dropped[0].id == "b" and "[dropped: trùng câu khác]" in dropped[0].notes


def test_add_and_remove_gold_and_acceptable(tmp_path, chunks) -> None:
    answers = [
        "g+ d25-k1, d25-k3",
        "c+ d25-k4",
        "c+ d25-k1",  # already gold: refused
        "g- d25-k3",
        "g- d25-k1 d25-k2",  # would leave a direct item without gold: refused
        "g+ d999-k1",  # unknown id: refused
        "q",
    ]
    r, path, out = _setup(tmp_path, chunks, answers)
    assert r.review(["a", "b"]) == "quit"
    a = _saved(path)["a"]
    assert a.gold_chunks == ["d25-k2", "d25-k1"] and a.acceptable_chunks == ["d25-k4"]
    assert not a.verified  # edits never verify
    text = "\n".join(out)
    assert "đang ở danh sách kia" in text and "cần ít nhất một khoản gold" in text
    assert "d999-k1" in text
    assert "KHOẢN CHẤP NHẬN (không bắt buộc)" in text


def test_type_change_checks_constraints_and_keeps_split(tmp_path, chunks) -> None:
    answers = [
        "t near_scope",
        "n",  # declined: nothing changes
        "t near_scope",
        "y",  # gold and acceptable cleared
        "t direct",
        "",  # answerable needs gold: no id given, nothing changes
        "t direct",
        "d26",
        "t bogus",
        "q",
    ]
    r, path, out = _setup(tmp_path, chunks, ["c+ d25-k4", *answers])
    r.review(["a"])
    a = _saved(path)["a"]
    assert a.type == "direct" and a.gold_chunks == ["d26"] and a.acceptable_chunks == []
    assert a.split == "dev" and not a.verified
    assert any("split giữ nguyên: dev" in line for line in out)


def test_test_item_cannot_get_smoke_gold(tmp_path, chunks) -> None:
    r, path, out = _setup(tmp_path, chunks, ["g+ d35-k1", "q"])
    r.review(["b"])  # item b is in test
    assert _saved(path)["b"].gold_chunks == ["d26"]
    assert any("tập test" in line for line in out)


def test_find_by_keyword_and_article(tmp_path, chunks) -> None:
    r, _, out = _setup(tmp_path, chunks, ["f 35", "f Điều 106", "f lam viec ban dem", "q"])
    assert [c.chunk_id for c in r.find("35")] == ["d35-k1", "d35-k2"]
    assert [c.chunk_id for c in r.find("Điều 106")] == ["d106"]
    assert "d106" in [c.chunk_id for c in r.find("ban đêm 22 giờ")]
    assert "d106" in [c.chunk_id for c in r.find("ban dem 22 gio")]  # accents optional
    r.review(["a"])
    assert any("[d35-k2]" in line for line in out) and any("[d106]" in line for line in out)


def test_fold() -> None:
    assert fold("Điều Khoản ĐÊM") == "dieu khoan dem"


def test_defer_and_undo(tmp_path, chunks) -> None:
    # accept a, then undo it (back to a), defer a, accept b, quit
    r, path, out = _setup(tmp_path, chunks, ["a", "u", "s", "a", "q"])
    assert r.review(["a", "b"]) == "done"
    saved = _saved(path)
    assert not saved["a"].verified and saved["b"].verified
    assert r.store.status("a") == "deferred"
    assert any("Đã hoàn tác: Duyệt a" in line for line in out)
