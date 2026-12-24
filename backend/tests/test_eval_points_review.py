"""Mode A logic: points reviewed one at a time, saved at once, back across items and
after a restart, points_verified_by = human only when nothing is left unsure."""

import pytest

from app.config import Settings
from app.evaluation import dataset as ds
from app.evaluation import points_review as pr
from app.evaluation.dataset import EvalItem
from app.evaluation.review_store import ReviewError, ReviewStore
from app.law.chunks import build_chunks
from app.law.loader import load_law

T0 = "2026-12-25T10:00:00+07:00"


@pytest.fixture(scope="module")
def chunks():
    loaded = load_law(Settings().law_raw_dir)
    return build_chunks(loaded.law, loaded.meta)


def _items() -> list[EvalItem]:
    common = dict(split="dev", verified=True, points_verified_by="assistant", schema=2)
    return [
        EvalItem(
            "a",
            "Thử việc mấy ngày?",
            "direct",
            ["d25-k2"],
            "ref a",
            required_points=["Không quá 60 ngày", "Chỉ thử việc một lần"],
            optional_points=["Hai bên thỏa thuận"],
            **common,
        ),
        EvalItem(
            "b",
            "Lương thử việc?",
            "direct",
            ["d26"],
            "ref b",
            required_points=["Ít nhất 85%"],
            **common,
        ),
        EvalItem("c", "Lương tối thiểu vùng?", "near_scope", [], "Từ chối.", "dev", True, schema=2),
    ]


def _store(tmp_path, chunks) -> ReviewStore:
    path = tmp_path / "qa_v2.jsonl"
    ds.save(path, _items())
    ds.save(ds.draft_path(path), _items())
    return ReviewStore(path, chunks, clock=lambda: T0)


def _answer(store, item_id, final, text=None, choice=None):
    """Answers the current point of `item_id` with `final`; returns its snapshot point."""
    it = store.get(item_id)
    st = pr.state(it, pr.review_of(store, item_id))
    step, idx = pr.next_step(st)
    assert step == "point"
    p = st.points[idx]
    pr.record(
        store,
        item_id,
        {
            "kind": "point",
            "idx": idx,
            "ai": p["ai"],
            "choice": choice or final,
            "final": final,
            "text": text if text is not None else p["text"],
        },
    )
    return p


def test_order_hides_the_proposal_and_is_fixed(tmp_path, chunks) -> None:
    item = _items()[0]
    snap = pr.snapshot_of(item)
    assert sorted(snap["order"]) == [0, 1, 2] and snap == pr.snapshot_of(item)
    assert [p["ai"] for p in snap["points"]] == ["required", "required", "optional"]


def test_agree_with_ai_then_finish_sets_human(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    assert pr.current(store).id == "a"  # refusal item c is never in the queue
    for _ in range(3):
        st = pr.state(store.get("a"), pr.review_of(store, "a"))
        _, idx = pr.next_step(st)
        _answer(store, "a", st.points[idx]["ai"])
        assert store.get("a").points_verified_by == "assistant"  # not finished yet
    assert pr.next_step(pr.state(store.get("a"), pr.review_of(store, "a")))[0] == "missing"
    pr.record(store, "a", {"kind": "missing_done"})
    a = ReviewStore(store.path, chunks).get("a")  # saved to disk
    assert a.points_verified_by == "human" and a.verified
    assert a.required_points == ["Không quá 60 ngày", "Chỉ thử việc một lần"]
    assert a.optional_points == ["Hai bên thỏa thuận"]
    assert pr.current(store).id == "b"
    assert pr.progress(store) == {"total": 2, "done": 1, "deferred": 0, "remaining": 1}


def test_human_choices_edit_delete_add(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    finals = {
        "Không quá 60 ngày": ("optional", None),
        "Chỉ thử việc một lần": ("required", "Chỉ được thử việc một lần cho một công việc"),
        "Hai bên thỏa thuận": ("deleted", None),
    }
    for _ in range(3):
        st = pr.state(store.get("a"), pr.review_of(store, "a"))
        _, idx = pr.next_step(st)
        final, text = finals[st.points[idx]["text"]]
        _answer(store, "a", final, text=text)
    pr.record(store, "a", {"kind": "add", "text": "Lương ít nhất 85%", "final": "required"})
    pr.record(store, "a", {"kind": "missing_done"})
    a = store.get("a")
    assert a.required_points == ["Chỉ được thử việc một lần cho một công việc", "Lương ít nhất 85%"]
    assert a.optional_points == ["Không quá 60 ngày"]
    assert a.points_verified_by == "human"
    assert store.is_edited("a")


def test_unsure_keeps_proposal_and_comes_back_last(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    _answer(store, "b", "unsure")
    pr.record(store, "b", {"kind": "missing_done"})
    b = store.get("b")
    assert b.required_points == ["Ít nhất 85%"] and b.points_verified_by == "assistant"
    assert pr.current(store).id == "a"  # b is deferred: after every other item
    assert pr.progress(store)["deferred"] == 1
    for _ in range(3):
        st = pr.state(store.get("a"), pr.review_of(store, "a"))
        _answer(store, "a", st.points[pr.next_step(st)[1]]["ai"])
    pr.record(store, "a", {"kind": "missing_done"})
    assert pr.current(store).id == "b"
    _answer(store, "b", "required")  # the second pass asks only the unsure point
    assert store.get("b").points_verified_by == "human"
    assert pr.current(store) is None


def test_back_removes_the_newest_answer_across_items_and_restarts(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    for _ in range(3):
        st = pr.state(store.get("a"), pr.review_of(store, "a"))
        _answer(
            store,
            "a",
            "optional" if st.points[pr.next_step(st)[1]]["ai"] == "optional" else "required",
        )
    pr.record(store, "a", {"kind": "missing_done"})
    _answer(store, "b", "required")
    restarted = ReviewStore(store.path, chunks, clock=lambda: T0)  # no in-memory undo
    assert pr.back(restarted) == "b"
    assert "points_review" not in restarted.meta["b"]
    assert pr.back(restarted) == "a"  # the "missing" answer of a
    a = restarted.get("a")
    assert a.points_verified_by == "assistant" and a.verified  # back to the snapshot
    assert pr.current(restarted).id == "a"
    assert pr.next_step(pr.state(a, pr.review_of(restarted, "a")))[0] == "missing"


def test_no_required_point_left_is_refused_and_nothing_saved(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    _answer(store, "b", "optional")
    before = store.path.read_bytes(), store.meta_path.read_bytes()
    with pytest.raises(ReviewError, match="ít nhất một ý bắt buộc"):
        pr.record(store, "b", {"kind": "missing_done"})
    assert (store.path.read_bytes(), store.meta_path.read_bytes()) == before


def test_refusal_items_are_not_reviewed(tmp_path, chunks) -> None:
    store = _store(tmp_path, chunks)
    with pytest.raises(ReviewError):
        pr.record(store, "c", {"kind": "missing_done"})


def test_locate_highlights_only_a_clear_match(chunks) -> None:
    by_id = {c.chunk_id: c for c in chunks}
    c, other = by_id["d25-k2"], by_id["d26"]
    sentence = pr.sentences(c)[0]
    assert pr.locate(sentence, [c, other]) == ("d25-k2", sentence)
    assert pr.locate("hoàn toàn không liên quan xyz", [c, other]) is None
    assert pr.locate(sentence, [c, c]) is None  # two equal candidates: not sure
    assert pr.locate(sentence.replace("60", "61"), [c]) is None  # a number differs
