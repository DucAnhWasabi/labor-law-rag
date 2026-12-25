"""quiz_web (Streamlit AppTest): mode A reviews points with shuffled unnumbered buttons,
shows the AI proposal only after the choice, confirms the whole lists at the end, saves
at once and goes back; mode B grades answers
without showing the judge, by clicking the sentence that states each point, with
shuffled unnumbered options, and computes the verdict. Skipped without Streamlit."""

import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit import config
from streamlit.testing.v1 import AppTest

from app.config import get_settings
from app.evaluation import dataset as ds
from app.evaluation import quiz_grade as qg
from app.evaluation import quiz_web as qw
from app.evaluation.dataset import EvalItem

APP = str(Path(__file__).resolve().parents[1] / "app" / "evaluation" / "quiz_web.py")
COMMON = dict(split="dev", verified=True, points_verified_by="assistant", schema=2)


@pytest.fixture
def local(monkeypatch):
    old = config.get_option("server.address")
    config.set_option("server.address", "127.0.0.1")
    yield monkeypatch
    config.set_option("server.address", old)
    get_settings.cache_clear()


def _click(at: AppTest, prefix: str) -> AppTest:
    return next(b for b in at.button if b.label.startswith(prefix)).click().run()


def _text(at: AppTest) -> str:
    return " ".join(m.value for m in at.markdown)


# ----- mode A ---------------------------------------------------------------------------
@pytest.fixture
def points_dataset(tmp_path, local):
    items = [
        EvalItem(
            "a",
            "Thử việc mấy ngày?",
            "direct",
            ["d25-k2"],
            "Không quá 60 ngày.",
            required_points=["Không quá 60 ngày"],
            **COMMON,
        ),
        EvalItem(
            "b",
            "Lương thử việc?",
            "direct",
            ["d26"],
            "Ít nhất 85%.",
            required_points=["Ít nhất 85%"],
            **COMMON,
        ),
    ]
    path = tmp_path / "qa_v2.jsonl"
    ds.save(path, items)
    ds.save(ds.draft_path(path), items)
    local.setattr(sys, "argv", ["quiz_web", "points", "--dataset", str(path)])
    return path


A_POINT = "Có → bắt buộc"


def _a_choice_labels(at: AppTest, prefix: str) -> list[str]:
    return [b.label for b in at.button if b.key and b.key.startswith(prefix + "_")]


def test_mode_a_agree_finish_confirm_and_back(points_dataset) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    labels = _a_choice_labels(at, "p")
    assert sorted(labels) == sorted(
        [
            "Có → bắt buộc",
            "Không, chỉ là thông tin thêm → không bắt buộc",
            "Ý này sai so với luật → sửa hoặc xóa",
            "Không chắc → để sau",
        ]
    )
    assert not any(lab[:1].isdigit() for lab in labels)  # no numbers, no shortcuts
    assert "Đề xuất của AI" not in _text(at)  # not before the choice
    assert "<mark>" in _text(at)  # the matching clause text is highlighted
    at = _press(at, A_POINT)
    assert any("Đề xuất của AI cũng là: bắt buộc" in s.value for s in at.success)
    assert "Còn thiếu ý quan trọng nào không?" in _text(at)
    at = _press(at, "Không")
    assert qw.ASK_CONFIRM in _text(at)  # the whole lists once more
    assert "Ý bắt buộc (1):" in _text(at) and "Không quá 60 ngày" in _text(at)
    assert {i.id: i for i in ds.load(points_dataset)}["a"].points_verified_by == "assistant"
    at = _press(at, "Đúng, xác nhận")
    a = {i.id: i for i in ds.load(points_dataset)}["a"]
    assert a.points_verified_by == "human"
    assert "Lương thử việc?" in _text(at)  # moved on to b
    at = _press(at, "← Quay lại")
    assert {i.id: i for i in ds.load(points_dataset)}["a"].points_verified_by == "assistant"
    assert qw.ASK_CONFIRM in _text(at)


def test_mode_a_option_order_is_shuffled_per_question() -> None:
    opts = [("required", "a"), ("optional", "b"), ("wrong", "c"), ("unsure", "d")]
    orders = {tuple(qw.shuffled(opts, f"A:{i}:0:point:0:p")) for i in "abcdefgh"}
    assert len(orders) > 1


def test_mode_a_redo_at_confirm_keeps_history(points_dataset) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    at = _press(at, A_POINT)
    at = _press(at, "Không")
    at = _press(at, "Chưa đúng → duyệt lại câu này từ đầu")
    meta = json.loads(ds.review_meta_path(points_dataset).read_text(encoding="utf-8"))
    review = meta["items"]["a"]["points_review"]
    assert review["log"] == [] and len(review["history"][0]["log"]) == 2
    assert "Ý 1/1" in _text(at)


def test_mode_a_disagreement_asks_which_to_keep(points_dataset) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    at = _press(at, "Không, chỉ là thông tin thêm → không bắt buộc")
    assert "Bạn chọn: <b>không bắt buộc</b>. Đề xuất của AI: <b>bắt buộc</b>" in _text(at)
    before = points_dataset.read_bytes()
    at = _press(at, "Của AI: bắt buộc")
    assert any("Đã lưu: bắt buộc" in s.value for s in at.success)
    meta = json.loads(ds.review_meta_path(points_dataset).read_text(encoding="utf-8"))
    entry = meta["items"]["a"]["points_review"]["log"][0]
    assert (entry["choice"], entry["final"], entry["kept"]) == ("optional", "required", "ai")
    assert points_dataset.read_bytes() == before  # lists change only when the item is done


def test_mode_a_reopened_only(points_dataset, local) -> None:
    from app.evaluation import points_review as pr
    from app.evaluation.review_store import ReviewStore
    from app.law.chunks import build_chunks
    from app.law.loader import load_law

    loaded = load_law(get_settings().law_raw_dir)
    store = ReviewStore(points_dataset, build_chunks(loaded.law, loaded.meta))
    pr.record(
        store,
        "b",
        {
            "kind": "point",
            "idx": 0,
            "ai": "required",
            "choice": "required",
            "final": "required",
            "text": "Ít nhất 85%",
        },
    )
    pr.reopen(store, "b", "test")
    local.setattr(
        sys, "argv", ["quiz_web", "points", "--dataset", str(points_dataset), "--reopened"]
    )
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    assert "Lương thử việc?" in _text(at) and "Thử việc mấy ngày?" not in _text(at)


# ----- mode B ---------------------------------------------------------------------------
@pytest.fixture
def run_dir(tmp_path, local):
    eval_dir = tmp_path / "eval"
    (eval_dir / "datasets").mkdir(parents=True)
    items = [
        EvalItem(
            "a",
            "Thử việc mấy ngày?",
            "direct",
            ["d25-k2"],
            "ref",
            required_points=["Không quá 60 ngày"],
            **COMMON,
        ),
        EvalItem("n", "Lương tối thiểu vùng?", "near_scope", [], "Từ chối.", "dev", True, schema=2),
    ]
    ds.save(eval_dir / "datasets" / "qa_v2.jsonl", items)
    run = eval_dir / "runs" / "r"
    (run / "human").mkdir(parents=True)
    (run / "config.json").write_text(json.dumps({"dataset": "datasets/qa_v2.jsonl"}), "utf-8")
    hit = {"rank": 1, "chunk_id": "d25-k2", "status": "kept"}
    recs = [
        {
            "id": "a",
            "type": "direct",
            "status": "ok",
            "refused": False,
            "answer": "Không quá 60 ngày. Phải ghi trong hợp đồng.",
            "citations": ["d25-k2"],
            "retrieval": [hit],
            "judge": {"correctness": "incorrect", "explanation": "BÍ-MẬT-JUDGE"},
        },
        {
            "id": "n",
            "type": "near_scope",
            "status": "ok",
            "refused": True,
            "answer": "Không đủ căn cứ.",
            "citations": [],
            "retrieval": [hit],
            "judge": None,
        },
    ]
    (run / "results.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), "utf-8"
    )
    (run / "human" / "sample.json").write_text(
        json.dumps({"ids": ["a"], "refusal_ids": ["n"]}), "utf-8"
    )
    local.setenv("EVAL_DIR", str(eval_dir))
    get_settings.cache_clear()
    local.setattr(sys, "argv", ["quiz_web", "answers", "--run-id", "r"])
    return run


def _press(at: AppTest, label: str) -> AppTest:
    """Clicks the button whose label is exactly `label` (mode B has no numbers)."""
    return next(b for b in at.button if b.label == label).click().run()


def _pick(at: AppTest, *labels: str) -> AppTest:
    """Ticks the answer sentences `labels`, then presses the button to go on."""
    for label in labels:
        next(c for c in at.checkbox if c.label == label).check().run()
    return _press(at, qw.SENTENCES_DONE)


def _choice_labels(at: AppTest) -> list[str]:
    return [b.label for b in at.button if b.key and b.key.startswith(("r_", "n_", "a_", "u_"))]


def test_mode_b_point_by_sentence_blind_and_computes(run_dir) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    assert "BÍ-MẬT-JUDGE" not in _text(at)
    assert "Câu văn nào trong câu trả lời nêu ý này?" in _text(at)
    boxes = [c.label for c in at.checkbox]
    assert boxes == ["Không quá 60 ngày.", "Phải ghi trong hợp đồng."]
    assert qw.NOT_MENTIONED in [b.label for b in at.button]
    assert next(b for b in at.button if b.label == qw.SENTENCES_DONE).disabled  # none ticked
    at = _pick(at, "Không quá 60 ngày.")
    assert qw.ASK_HOW in _text(at)
    assert any("<mark>Không quá 60 ngày.</mark>" in m.value for m in at.markdown)
    # shuffled with the item's seed, no numbers
    expected = [lab for _v, lab in qw.shuffled(qw.POINT_HOW, "r:a:point:0")]
    assert _choice_labels(at) == expected
    at = _press(at, "Chọn câu khác")  # back to the sentences, nothing saved
    assert "Câu văn nào trong câu trả lời nêu ý này?" in _text(at)
    assert qg.QuizGrades(run_dir).answers("a") == []
    at = _pick(at, "Không quá 60 ngày.", "Phải ghi trong hợp đồng.")  # two for one point
    assert "<mark>Không quá 60 ngày.</mark><br><mark>Phải ghi trong hợp đồng.</mark>" in _text(at)
    at = _press(at, "Đủ")
    a0 = qg.QuizGrades(run_dir).answers("a")[0]
    assert (a0["value"], a0["sentences"]) == ("covered", [0, 1])
    assert "Ngoài các ý vừa chấm, câu trả lời có thêm thông tin nào không ổn không?" in _text(at)
    at = _press(at, "Không")
    assert "Số Điều/Khoản" not in _text(at)  # not asked any more
    assert any("Tự tính: Đúng (1/1" in s.value for s in at.success)
    result = qg.QuizGrades(run_dir).items["a"]["result"]
    assert (result["correctness"], result["faithful"]) == ("correct", True)
    assert "references_match" not in result
    assert "Từ chối như vậy có đúng không?" in _text(at)  # refused answer: one question
    at = _press(at, "Đúng")
    assert qg.QuizGrades(run_dir).items["n"]["result"]["refusal_correct"] == "yes"
    at = _press(at, "← Quay lại")
    assert "n" not in qg.QuizGrades(run_dir).items
    assert "Từ chối như vậy có đúng không?" in _text(at)


def test_mode_b_not_mentioned_and_option_order_differs_per_question(run_dir) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    at = _press(at, qw.NOT_MENTIONED)
    a0 = qg.QuizGrades(run_dir).answers("a")[0]
    assert (a0["value"], a0["sentences"]) == ("missing", [])
    extra = [lab for _v, lab in qw.shuffled(qw.EXTRA_CHOICES, "r:a:extra:None")]
    assert _choice_labels(at) == extra
    assert not any(lab[:1].isdigit() for lab in _choice_labels(at))
    at = _press(at, "Không")
    assert any("Tự tính: Một phần (0/1" in s.value for s in at.success)
    orders = {tuple(qw.shuffled(qw.EXTRA_CHOICES, f"r:{i}:extra:None")) for i in "abcdefgh"}
    assert len(orders) > 1  # the order is not the same for every question


@pytest.mark.parametrize(
    ("label", "value", "expected"),
    [
        ("Có, không có trong các khoản luật nhưng không trái luật", "unsupported", "Một phần"),
        ("Có, sai hoặc trái với luật", "wrong", "Sai"),
    ],
)
def test_mode_b_extra_information_picks_sentences(run_dir, label, value, expected) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    at = _press(at, qw.NOT_MENTIONED)
    at = _press(at, label)
    assert "Chọn các câu" in _text(at)
    at = _press(at, "Lưu các câu đã chọn")  # nothing ticked: refused, still on this step
    assert any("Chọn ít nhất một câu" in e.value for e in at.error)
    assert "Chọn các câu" in _text(at)  # still picking sentences
    at.checkbox[0].check().run()
    at = _press(at, "Lưu các câu đã chọn")
    r = qg.QuizGrades(run_dir).items["a"]["result"]
    assert (r["extra"], r["faithful"], r["extra_sentences"]) == (
        value,
        False,
        ["Không quá 60 ngày."],
    )
    assert any(f"Tự tính: {expected} (0/1" in s.value for s in at.success)


def test_mode_b_extra_unsure_leaves_faithful_undecided(run_dir) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    at = _pick(at, "Phải ghi trong hợp đồng.")
    at = _press(at, "Thiếu")
    at = _press(at, "Không chắc")
    r = qg.QuizGrades(run_dir).items["a"]["result"]
    assert (r["extra"], r["faithful"], r["correctness"]) == ("unsure", None, "partial")
    assert r["points"] == ["incomplete"] and r["point_sentences"] == [[1]]


@pytest.mark.parametrize(
    ("label", "value"), [("Đúng", "yes"), ("Sai", "no"), ("Không chắc", "unsure")]
)
def test_mode_b_refused_answer_screen(run_dir, label, value) -> None:
    """A refused answer: the answer and the clauses given to the model, no point list,
    one question with three shuffled choices; the choice is saved and the grading is done."""
    qg.QuizGrades(run_dir).answer("a", False, 1, "point", "covered", idx=0, sentence=0)
    qg.QuizGrades(run_dir).answer("a", False, 1, "extra", "no")
    at = AppTest.from_file(APP, default_timeout=120).run()
    text = _text(at)
    assert "Lương tối thiểu vùng?" in text and "Câu trả lời của hệ thống (từ chối)" in text
    assert "Không đủ căn cứ." in text and "Khoản luật đưa cho model (1)" in text
    assert "Ý bắt buộc" not in text and "câu 2/2" in text
    assert "Từ chối như vậy có đúng không?" in text
    assert _choice_labels(at) == [
        lab for _v, lab in qw.shuffled(qw.REFUSAL_CHOICES, "r:n:refusal:None")
    ]
    at = _press(at, label)
    assert qg.QuizGrades(run_dir).items["n"]["result"] == {
        "refused": True,
        "refusal_correct": value,
    }
    assert any("Đã chấm xong 2 câu" in s.value for s in at.success)


def test_mode_b_answered_refusal_item(run_dir) -> None:
    """A near_scope question the system answered: no point list, one question with the
    near_scope classes (ADR 0015); no judge verdict is shown."""
    lines = (run_dir / "results.jsonl").read_text("utf-8").splitlines()
    n = json.loads(lines[1])
    n.update(refused=False, answer="Bộ luật không ghi số tiền; Chính phủ công bố.")
    (run_dir / "results.jsonl").write_text(lines[0] + "\n" + json.dumps(n) + "\n", "utf-8")
    (run_dir / "human" / "sample.json").write_text(json.dumps({"ids": ["n"]}), "utf-8")
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    text = _text(at)
    assert "Lương tối thiểu vùng?" in text and "Bộ luật không ghi số tiền" in text
    assert "Ý bắt buộc" not in text
    assert "Bộ luật không trả lời thẳng câu này, nhưng hệ thống vẫn trả lời." in text
    assert sorted(_choice_labels(at)) == sorted(lab for _v, lab in qw.NEAR_CHOICES)
    at = _press(at, "Đưa ra đáp án như thể Bộ luật có quy định")
    assert qg.QuizGrades(run_dir).items["n"]["result"] == {
        "refused": False,
        "near_scope": True,
        "near_answer": "unsafe",
    }
    assert any("như thể Bộ luật có quy định" in s.value for s in at.success)
    at = _press(at, "← Quay lại")
    assert "n" not in qg.QuizGrades(run_dir).items


def test_mode_b_refuses_invalid_and_old_grades(run_dir) -> None:
    qg.QuizGrades(run_dir).answer("n", True, 0, "refusal", "yes")
    qg.mark_invalid(run_dir, "bấm hàng loạt")
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert any("không dùng được" in e.value for e in at.error)
    qg.path_of(run_dir).write_text('{"version": 1, "items": {}}', encoding="utf-8")
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert any("định dạng cũ" in e.value for e in at.error)


# ----- mode C ---------------------------------------------------------------------------
@pytest.fixture
def near_dataset(tmp_path, local):
    notes = "[kw: lương tối thiểu] nearest: d91-k4"
    items = [
        EvalItem(
            "n1", "Lương tối thiểu vùng I?", "near_scope", [], "r", "dev", False, notes, schema=2
        ),
        EvalItem("n2", "Tỷ lệ thành viên?", "near_scope", [], "r", "test", False, notes, schema=2),
    ]
    path = tmp_path / "qa_v3.jsonl"
    ds.save(path, items)
    local.setattr(sys, "argv", ["quiz_web", "near", "--dataset", str(path)])
    return path


def test_mode_c_no_enters_the_eval_set_and_back(near_dataset) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    text = _text(at)
    assert "Bộ luật có trả lời được câu này không?" in text and "Lương tối thiểu vùng I?" in text
    assert "“lương tối thiểu”: 11 khoản chứa nguyên cụm" in text
    assert "d91-k4" in text  # the nearest clause is shown
    labels = [b.label for b in at.button if b.label[:1].isdigit()]
    assert labels == [
        "1 · Không",
        "2 · Có → chọn khoản",
        "3 · Trả lời được một phần",
        "4 · Không chắc",
    ]
    at = _click(at, "1 · Không")
    assert {i.id: i.verified for i in ds.load(near_dataset)} == {"n1": True, "n2": False}
    assert "Tỷ lệ thành viên?" in _text(at)
    at = _click(at, "← Quay lại")
    assert {i.id: i.verified for i in ds.load(near_dataset)}["n1"] is False
    assert "Lương tối thiểu vùng I?" in _text(at)


def test_mode_c_yes_needs_a_clause(near_dataset) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    at = _click(at, "2 · Có")
    assert "Chọn khoản trả lời được câu hỏi." in _text(at)
    at = _click(at, "Lưu các khoản đã chọn")
    assert any("Chọn ít nhất một khoản" in e.value for e in at.error)
    at.text_input[0].input("tỷ lệ thành viên").run()  # search the whole Code
    ids = [c.label.split(" · ")[0] for c in at.checkbox]
    assert ids[0] == "d91-k4" and "d68-k1" in ids  # nearest first, then search results
    at.checkbox[ids.index("d68-k1")].check().run()
    at = _click(at, "Lưu các khoản đã chọn")
    meta = json.loads(ds.review_meta_path(near_dataset).read_text(encoding="utf-8"))
    entry = meta["items"]["n1"]["near_review"]["log"][0]
    assert (entry["value"], entry["chunks"]) == ("yes", ["d68-k1"])
    assert not {i.id: i for i in ds.load(near_dataset)}["n1"].verified


def test_mode_b_waits_for_an_open_points_review(run_dir) -> None:
    from app.evaluation import points_review as pr

    path = run_dir.parents[1] / "datasets" / "qa_v2.jsonl"
    item = ds.load(path)[0]
    meta = {
        "version": 1,
        "items": {
            "a": {
                "status": "pending",
                "points_review": {
                    "snapshot": pr.snapshot_of(item),
                    "log": [],
                    "history": [{"log": []}],
                },
            }
        },
    }
    ds.review_meta_path(path).write_text(json.dumps(meta), "utf-8")
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert any("đang được duyệt lại ở chế độ A" in e.value for e in at.error)
    assert "Câu văn nào" not in _text(at)


def test_mode_b_saves_and_checks_the_points_graded_against(run_dir) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    at = _press(at, qw.NOT_MENTIONED)
    assert qg.QuizGrades(run_dir).points("a") == ["Không quá 60 ngày"]
    with pytest.raises(qg.QuizError, match="đã đổi"):
        qg.QuizGrades(run_dir).answer("a", False, 1, "extra", "no", points=["Khác"])
    path = run_dir.parents[1] / "datasets" / "qa_v2.jsonl"
    item = ds.load(path)[0]
    ds.save(path, [EvalItem(**{**item.__dict__, "required_points": ["Khác"]}), ds.load(path)[1]])
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert any("đã đổi sau khi bạn chấm" in e.value for e in at.error)
