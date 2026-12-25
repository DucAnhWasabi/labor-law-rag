"""Mode C logic: each drafted near_scope question gets "can the Code answer it?";
only "no" makes it verified (in the eval set); saved at once; back across items."""

import json

import pytest

from app.config import Settings
from app.evaluation import dataset as ds
from app.evaluation import near_review as nr
from app.evaluation.dataset import EvalItem
from app.evaluation.review_store import ReviewError, ReviewStore
from app.law.chunks import build_chunks
from app.law.loader import load_law

T0 = "2026-12-25T10:00:00+07:00"


@pytest.fixture(scope="module")
def chunks():
    loaded = load_law(Settings().law_raw_dir)
    return build_chunks(loaded.law, loaded.meta)


def _near(i, verified=False, notes="[kw: lương tối thiểu | tỷ lệ thành viên] nearest: d91-k4"):
    return EvalItem(i, f"Câu {i}?", "near_scope", [], "Từ chối.", "dev", verified, notes, schema=2)


def _store(tmp_path, chunks) -> ReviewStore:
    path = tmp_path / "qa_v3.jsonl"
    items = [
        EvalItem(
            "a",
            "Thử việc?",
            "direct",
            ["d25-k2"],
            "r",
            "dev",
            True,
            required_points=["x"],
            schema=2,
        ),
        _near("old", verified=True, notes=""),  # already in the eval set: not in mode C
        _near("n1"),
        _near("n2"),
    ]
    ds.save(path, items)
    return ReviewStore(path, chunks, clock=lambda: T0)


def test_notes_give_keywords_and_nearest_clauses() -> None:
    it = _near("n", notes="draft [kw: lương tối thiểu | thang lương ] nearest: d91-k4, d93-k1")
    assert nr.keywords(it) == ["lương tối thiểu", "thang lương"]
    assert nr.nearest(it) == ["d91-k4", "d93-k1"]
    assert nr.keywords(_near("m", notes="")) == [] and nr.nearest(_near("m", notes="")) == []


def test_phrase_hits_match_whole_phrase_without_accents(chunks) -> None:
    hits = [c.chunk_id for c in nr.phrase_hits(chunks, "TY LE thanh vien")]
    assert hits == ["d68-k1"]
    assert nr.phrase_hits(chunks, "án phí") == []


def test_only_no_enters_the_eval_set_and_back_undoes(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    assert [i.id for i in nr.queue(store)] == ["n1", "n2"]
    assert nr.current(store).id == "n1"
    nr.record(store, "n1", "no")
    assert store.get("n1").verified is True
    nr.record(store, "n2", "yes", ["d91-k4", "d91-k4"])
    assert store.get("n2").verified is False
    assert nr.current(store) is None
    assert nr.progress(store) == {
        "total": 2,
        "done": 2,
        "no": 1,
        "yes": 1,
        "partial": 0,
        "unsure": 0,
    }
    on_disk = {i.id: i for i in ds.load(store.path)}
    assert on_disk["n1"].verified and not on_disk["n2"].verified
    meta = json.loads(ds.review_meta_path(store.path).read_text(encoding="utf-8"))
    assert meta["items"]["n2"][nr.KEY]["log"][0]["chunks"] == ["d91-k4"]  # de-duplicated
    restarted = ReviewStore(store.path, chunks, clock=lambda: T0)
    assert nr.back(restarted) == "n2" and nr.current(restarted).id == "n2"
    assert nr.back(restarted) == "n1"
    assert restarted.get("n1").verified is False
    assert nr.queue(restarted)[0].id == "n1" and nr.back(restarted) is None


@pytest.mark.parametrize("value", ["partial", "unsure"])
def test_other_answers_keep_the_item_out(tmp_path, chunks, value) -> None:
    store = _store(tmp_path, chunks)
    nr.record(store, "n1", "no")
    nr.record(store, "n1", value)  # a later answer replaces the earlier one
    assert store.get("n1").verified is False


def test_record_validates(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    with pytest.raises(ReviewError, match="Chọn ít nhất một khoản"):
        nr.record(store, "n1", "yes")
    with pytest.raises(ReviewError, match="d999"):
        nr.record(store, "n1", "yes", ["d999"])
    with pytest.raises(ReviewError):
        nr.record(store, "n1", "maybe")
    with pytest.raises(ReviewError, match="chỉ duyệt câu near_scope"):
        nr.record(store, "a", "no")
    assert nr.log_of(store, "n1") == []


def test_scan_markdown_lists_hits_and_quotes_the_nearest_clause(chunks) -> None:
    md = nr.scan_markdown([_near("n1")], chunks, "qa_v3.jsonl")
    assert "220 Điều" in md
    assert "“tỷ lệ thành viên”: 1 clauses: d68-k1" in md
    assert "nearest **d91-k4**" in md and "Chính phủ quy định chi tiết Điều này" in md
