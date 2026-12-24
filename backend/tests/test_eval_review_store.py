"""ReviewStore: atomic writes, undo, validation (nothing written on error), progress
metadata, edited-vs-draft, protection against outside changes."""

import json
import os

import pytest

from app.config import Settings
from app.evaluation import dataset as ds
from app.evaluation.dataset import EvalItem
from app.evaluation.review_store import ReviewError, ReviewStore
from app.law.chunks import build_chunks
from app.law.loader import load_law

T0 = "2026-12-24T10:00:00+07:00"


@pytest.fixture(scope="module")
def chunks():
    loaded = load_law(Settings().law_raw_dir)
    return build_chunks(loaded.law, loaded.meta)


def _items() -> list[EvalItem]:
    return [
        EvalItem("a", "Thử việc mấy ngày?", "direct", ["d25-k2"], "Không quá 60 ngày.", "dev"),
        EvalItem("b", "Lương tối thiểu vùng 1?", "near_scope", [], "Từ chối.", "test"),
        EvalItem("c", "Câu đã duyệt", "direct", ["d26"], "x", "test", verified=True),
    ]


def _store(tmp_path, chunks, *, draft=True) -> ReviewStore:
    path = tmp_path / "qa.jsonl"
    ds.save(path, _items())
    if draft:
        ds.save(ds.draft_path(path), _items())
    return ReviewStore(path, chunks, clock=lambda: T0)


def _bytes(store: ReviewStore) -> dict:
    return {p.name: (p.read_bytes() if p.exists() else None) for p in store._files}


def _meta(store: ReviewStore) -> dict:
    return json.loads(store.meta_path.read_text(encoding="utf-8"))["items"]


# ----- atomic writes ------------------------------------------------------------------
def test_write_atomic_keeps_old_file_when_rename_fails(tmp_path, monkeypatch) -> None:
    path = tmp_path / "f.jsonl"
    path.write_text("old\n", encoding="utf-8")

    def boom(*_):
        raise OSError("disk full")

    monkeypatch.setattr(ds.os, "replace", boom)
    with pytest.raises(OSError):
        ds.write_atomic(path, "new\n")
    assert path.read_text(encoding="utf-8") == "old\n"
    assert [p.name for p in tmp_path.iterdir()] == ["f.jsonl"]  # temp file removed


def test_write_atomic_retries_a_locked_target(tmp_path, monkeypatch) -> None:
    path = tmp_path / "f.jsonl"
    real, calls = os.replace, []

    def flaky(src, dst):
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError("locked by antivirus")
        real(src, dst)

    monkeypatch.setattr(ds.os, "replace", flaky)
    monkeypatch.setattr(ds.time, "sleep", lambda _: None)
    ds.write_atomic(path, "x\n")
    assert path.read_text(encoding="utf-8") == "x\n" and len(calls) == 3


def test_store_save_is_not_half_written_on_crash(tmp_path, chunks, monkeypatch) -> None:
    store = _store(tmp_path, chunks)
    before = store.path.read_bytes()
    monkeypatch.setattr(ds.os, "replace", lambda *_: (_ for _ in ()).throw(OSError("crash")))
    with pytest.raises(OSError):
        store.accept("a")
    assert store.path.read_bytes() == before
    assert not store.get("a").verified  # in-memory state untouched as well


# ----- accept / defer / drop and the progress file ------------------------------------
def test_accept_records_status_and_time_and_keeps_existing_progress(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    assert store.status("c") == "verified"  # verified progress from before is kept
    store.accept("a")
    saved = {i.id: i for i in ds.load(store.path)}
    assert saved["a"].verified and saved["c"].verified and not saved["b"].verified
    meta = _meta(store)
    assert meta["a"] == {
        "status": "verified",
        "reviewed_at": T0,
        "edited": False,
        "changed_fields": [],
    }
    assert meta["b"]["status"] == "pending"
    assert store.stats() == {
        "total": 3,
        "verified": 2,
        "deferred": 0,
        "pending": 1,
        "remaining": 1,
        "dropped": 0,
        "edited": 0,
    }


def test_defer_and_drop(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    store.defer("a")
    assert store.status("a") == "deferred" and _meta(store)["a"]["reviewed_at"] == T0
    with pytest.raises(ReviewError, match="lý do"):
        store.drop("b", "  ")
    store.drop("b", "trùng câu khác")
    assert [i.id for i in ds.load(store.path)] == ["a", "c"]
    gone = ds.load(store.dropped_path)
    assert gone[0].id == "b" and gone[0].notes.endswith("[dropped: trùng câu khác]")
    assert _meta(store)["b"]["status"] == "dropped"
    assert _meta(store)["b"]["drop_reason"] == "trùng câu khác"
    assert store.stats()["dropped"] == 1 and store.stats()["total"] == 3


# ----- undo ---------------------------------------------------------------------------
def test_undo_restores_files_byte_for_byte(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    original = _bytes(store)
    assert original["qa.review.json"] is None and original["qa.dropped.jsonl"] is None
    store.accept("a")
    after_accept = _bytes(store)
    store.add_chunk("a", "acceptable_chunks", "d25-k1")
    store.drop("b", "lỗi")
    assert store.last_action == "Bỏ b"

    assert store.undo() == "Bỏ b"
    assert [i.id for i in store.items] == ["a", "b", "c"]  # back in its place
    assert not store.dropped_path.exists()
    assert store.undo().startswith("Sửa a")
    assert _bytes(store) == after_accept
    assert store.undo() == "Duyệt a"
    assert _bytes(store) == original  # the progress file did not exist: removed again
    with pytest.raises(ReviewError, match="hoàn tác"):
        store.undo()


def test_undo_after_an_outside_change_is_refused(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    store.accept("a")
    other = ReviewStore(store.path, chunks, clock=lambda: T0)  # e.g. the CLI or a 2nd tab
    other.defer("b")
    with pytest.raises(ReviewError, match="thay đổi"):
        store.undo()  # would wipe the other program's change
    assert store.status("b") == "deferred"  # reloaded
    assert store.last_action is None


def test_operation_after_outside_change_is_refused_and_reloads(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    items = ds.load(store.path)
    items[0].question = "Sửa từ bên ngoài?"
    ds.save(store.path, items)
    with pytest.raises(ReviewError, match="thay đổi"):
        store.accept("a")
    assert store.get("a").question == "Sửa từ bên ngoài?" and not store.get("a").verified
    store.accept("a")  # fresh now: allowed
    assert ds.load(store.path)[0].verified


# ----- validation: nothing is written on error ----------------------------------------
@pytest.mark.parametrize(
    ("op", "message"),
    [
        (lambda s: s.add_chunk("b", "gold_chunks", "d25-k1"), "không được có khoản gold"),
        (lambda s: s.remove_chunk("a", "gold_chunks", "d25-k2"), "cần ít nhất một khoản gold"),
        (lambda s: s.add_chunk("c", "gold_chunks", "d35-k1"), "tập test"),  # smoke gold
        (lambda s: s.add_chunk("a", "gold_chunks", "d999-k1"), "Không có khoản"),
        (lambda s: s.add_chunk("a", "acceptable_chunks", "d25-k2"), "danh sách gold"),
        (lambda s: s.update("a", question="   "), "câu hỏi đang trống"),
        (lambda s: s.update("a", reference_answer=""), "Đáp án mẫu"),
        (lambda s: s.update("a", question="Thử việc mấy ngày?"), "Không có thay đổi"),
        (lambda s: s.change_type("b", "direct"), "cần ít nhất một khoản gold"),
        (lambda s: s.change_type("a", "bogus"), "type phải là"),
    ],
)
def test_invalid_change_raises_in_vietnamese_and_writes_nothing(
    tmp_path, chunks, op, message
) -> None:
    store = _store(tmp_path, chunks)
    before = _bytes(store)
    with pytest.raises(ReviewError) as e:
        op(store)
    assert message in str(e.value)
    assert _bytes(store) == before
    assert store.last_action is None


def test_edit_unverifies_and_tracks_edited_against_draft(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    store.update("c", question="Câu đã duyệt, sửa lại?", notes="ghi chú mới")
    assert not ds.load(store.path)[2].verified  # an edit never keeps verified
    meta = _meta(store)["c"]
    assert meta["edited"] and meta["changed_fields"] == ["question"]  # notes don't count
    assert meta["status"] == "pending" and meta["edited_at"] == T0
    assert store.stats()["edited"] == 1
    store.update("c", question="Câu đã duyệt")  # back to the draft text
    assert not _meta(store)["c"]["edited"] and store.stats()["edited"] == 0


def test_change_type_keeps_split_and_checks_gold(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    store.add_chunk("a", "acceptable_chunks", "d25-k1")
    store.change_type("a", "off_topic")
    a = store.get("a")
    assert (a.type, a.gold_chunks, a.acceptable_chunks, a.split) == ("off_topic", [], [], "dev")
    store.change_type("b", "paraphrase", gold=["d91-k1"])
    b = store.get("b")
    assert (b.type, b.gold_chunks, b.split) == ("paraphrase", ["d91-k1"], "test")
    assert _meta(store)["b"]["changed_fields"] == ["type", "gold_chunks"]


def test_without_draft_nothing_counts_as_edited(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks, draft=False)
    store.update("a", question="Khác?")
    assert not store.is_edited("a")


# ----- v2: required / optional points ---------------------------------------------------
def _store_v2(tmp_path, chunks) -> ReviewStore:
    items = [
        EvalItem(
            "a",
            "Thử việc mấy ngày?",
            "direct",
            ["d25-k2"],
            "Không quá 60 ngày.",
            "dev",
            required_points=["Không quá 60 ngày"],
            optional_points=["Hai bên thỏa thuận"],
            schema=2,
        ),
        EvalItem("b", "Lương tối thiểu vùng 1?", "near_scope", [], "Từ chối.", "dev", schema=2),
    ]
    path = tmp_path / "qa_v2.jsonl"
    ds.save(path, items)
    ds.save(ds.draft_path(path), items)
    return ReviewStore(path, chunks, clock=lambda: T0)


def test_points_are_edited_validated_and_undone(tmp_path, chunks) -> None:
    store = _store_v2(tmp_path, chunks)
    store.update("a", required_points=[" Không quá 60 ngày ", "", "Lương thử việc ≥ 85%"])
    a = store.get("a")
    assert a.required_points == ["Không quá 60 ngày", "Lương thử việc ≥ 85%"]
    assert store.is_edited("a") and ds.load(store.path)[0].required_points == a.required_points
    with pytest.raises(ReviewError):  # an answerable item needs a required point
        store.update("a", required_points=[])
    with pytest.raises(ReviewError):  # a refusal item has no points
        store.update("b", required_points=["x"])
    store.undo()
    assert store.get("a").required_points == ["Không quá 60 ngày"]
    assert not store.is_edited("a")


def test_change_type_moves_points_with_it(tmp_path, chunks) -> None:
    store = _store_v2(tmp_path, chunks)
    store.change_type("a", "near_scope")
    assert store.get("a").required_points == [] and store.get("a").optional_points == []
    with pytest.raises(ReviewError):  # back to answerable without a point
        store.change_type("b", "direct", gold=["d25-k2"])
    store.change_type("b", "direct", gold=["d25-k2"], required_points=["Không quá 60 ngày"])
    assert store.get("b").required_points == ["Không quá 60 ngày"]


def test_v1_items_have_no_points(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    with pytest.raises(ReviewError):
        store.update("a", required_points=["x"])
