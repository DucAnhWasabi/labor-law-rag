"""Web review UI (Streamlit AppTest, headless): buttons go through ReviewStore, errors are
shown in Vietnamese and nothing is saved, undo works, the page refuses non-local
addresses. Skipped where Streamlit is not installed (it is a dev-only dependency)."""

import sys
from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit import config
from streamlit.testing.v1 import AppTest

from app.evaluation import dataset as ds
from app.evaluation.dataset import EvalItem

APP = str(Path(__file__).resolve().parents[1] / "app" / "evaluation" / "review_web.py")


@pytest.fixture
def dataset(tmp_path, monkeypatch):
    items = [
        EvalItem("a", "Thử việc mấy ngày?", "direct", ["d25-k2"], "Không quá 60 ngày.", "dev"),
        EvalItem("b", "Lương tối thiểu vùng 1?", "near_scope", [], "Từ chối.", "test"),
    ]
    path = tmp_path / "qa.jsonl"
    ds.save(path, items)
    ds.save(ds.draft_path(path), items)
    monkeypatch.setattr(sys, "argv", ["review_web", "--dataset", str(path)])
    old = config.get_option("server.address")
    config.set_option("server.address", "127.0.0.1")
    yield path
    config.set_option("server.address", old)


def _app(item_id: str = "a") -> AppTest:
    at = AppTest.from_file(APP, default_timeout=120)
    at.query_params["id"] = item_id
    return at.run()


def _button(at: AppTest, label: str):
    return next(b for b in at.button if b.label == label)


def _saved(path) -> dict[str, EvalItem]:
    return {i.id: i for i in ds.load(path)}


def test_accept_then_undo(dataset) -> None:
    at = _app()
    assert not at.exception
    assert any("Thử việc mấy ngày?" in m.value for m in at.markdown)
    _button(at, "✔ Duyệt").click().run()
    assert _saved(dataset)["a"].verified
    assert any("Đã duyệt a" in s.value for s in at.success)
    _button(at, "↶ Hoàn tác: Duyệt a").click().run()
    assert not _saved(dataset)["a"].verified
    assert any("Đã hoàn tác" in s.value for s in at.success)


def test_search_and_add_gold_without_typing_ids(dataset) -> None:
    at = _app()
    at.text_input(key="search_a").input("Điều 26").run()
    add = next(b for b in at.button if b.key.startswith("s_add_gold_chunks_d26_"))
    assert add.label == "+ Thêm vào gold"
    add.click().run()
    assert _saved(dataset)["a"].gold_chunks == ["d25-k2", "d26"]
    assert not _saved(dataset)["a"].verified


def test_invalid_change_shows_vietnamese_error_and_saves_nothing(dataset) -> None:
    before = dataset.read_bytes()
    at = _app()
    _button(at, "Xóa d25-k2 khỏi gold").click().run()
    assert any("cần ít nhất một khoản gold" in e.value for e in at.error)
    assert dataset.read_bytes() == before


def test_drop_needs_a_reason(dataset) -> None:
    at = _app("b")
    _button(at, "✖ Bỏ").click().run()
    assert any("lý do" in e.value for e in at.error) and "b" in _saved(dataset)
    reason = next(t for t in at.text_input if t.key.startswith("drop_reason_b"))
    reason.input("không rõ ràng").run()
    _button(at, "✖ Bỏ").click().run()
    assert "b" not in _saved(dataset)
    assert ds.load(ds.dropped_path(dataset))[0].id == "b"


def test_refuses_non_local_address(dataset) -> None:
    config.set_option("server.address", "0.0.0.0")
    at = _app()
    assert any("localhost" in e.value for e in at.error)
    assert not at.button  # nothing else rendered


def test_points_are_shown_with_the_answer_and_editable(tmp_path, monkeypatch) -> None:
    item = EvalItem(
        "a",
        "Thử việc mấy ngày?",
        "direct",
        ["d25-k2"],
        "Không quá 60 ngày.",
        "dev",
        required_points=["Không quá 60 ngày"],
        optional_points=["Hai bên thỏa thuận"],
        schema=2,
    )
    path = tmp_path / "qa_v2.jsonl"
    ds.save(path, [item])
    ds.save(ds.draft_path(path), [item])
    monkeypatch.setattr(sys, "argv", ["review_web", "--dataset", str(path)])
    old = config.get_option("server.address")
    config.set_option("server.address", "127.0.0.1")
    try:
        at = _app()
        assert not any("Không quá 60 ngày</p>" in m.value for m in at.markdown)  # hidden
        _button(at, "Hiện đáp án").click().run()
        assert any("Ý bắt buộc (1)" in m.value for m in at.markdown)
        keys = [t.key for t in at.text_area]
        rp = next(k for k in keys if k.startswith("e_required_points_a_"))
        op = next(k for k in keys if k.startswith("e_optional_points_a_"))
        at.text_area(key=rp).input("Không quá 60 ngày\nHai bên thỏa thuận").run()
        at.text_area(key=op).input("").run()
        _button(at, "💾 Lưu sửa").click().run()
        saved = _saved(path)["a"]
        assert saved.required_points == ["Không quá 60 ngày", "Hai bên thỏa thuận"]
        assert saved.optional_points == [] and not saved.verified
    finally:
        config.set_option("server.address", old)
