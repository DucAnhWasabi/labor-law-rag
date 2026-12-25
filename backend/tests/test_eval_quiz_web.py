"""quiz_web (Streamlit AppTest): mode A reviews points with numbered buttons, shows the
AI proposal only after the choice, saves at once and goes back; mode B grades answers
without showing the judge and computes the verdict. Skipped without Streamlit."""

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


def test_mode_a_agree_finish_and_back(points_dataset) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    labels = [b.label for b in at.button]
    assert labels[:4] == [
        "1 · Có → bắt buộc",
        "2 · Không, chỉ là thông tin thêm → không bắt buộc",
        "3 · Ý này sai so với luật → sửa hoặc xóa",
        "4 · Không chắc → để sau",
    ]
    assert "Đề xuất của AI" not in _text(at)  # not before the choice
    assert "<mark>" in _text(at)  # the matching clause text is highlighted
    at = _click(at, "1 · Có")
    assert any("Đề xuất của AI cũng là: bắt buộc" in s.value for s in at.success)
    assert "Còn thiếu ý quan trọng nào không?" in _text(at)
    at = _click(at, "1 · Không")
    a = {i.id: i for i in ds.load(points_dataset)}["a"]
    assert a.points_verified_by == "human"
    assert "Lương thử việc?" in _text(at)  # moved on to b
    at = _click(at, "← Quay lại")
    assert {i.id: i for i in ds.load(points_dataset)}["a"].points_verified_by == "assistant"
    assert "Còn thiếu ý quan trọng nào không?" in _text(at)


def test_mode_a_disagreement_asks_which_to_keep(points_dataset) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    at = _click(at, "2 · Không")
    assert "Bạn chọn: <b>không bắt buộc</b>. Đề xuất của AI: <b>bắt buộc</b>" in _text(at)
    before = points_dataset.read_bytes()
    at = _click(at, "2 · Của AI")
    assert any("Đã lưu: bắt buộc" in s.value for s in at.success)
    meta = json.loads(ds.review_meta_path(points_dataset).read_text(encoding="utf-8"))
    entry = meta["items"]["a"]["points_review"]["log"][0]
    assert (entry["choice"], entry["final"], entry["kept"]) == ("optional", "required", "ai")
    assert points_dataset.read_bytes() == before  # lists change only when the item is done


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
            "answer": "Không quá 60 ngày.",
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


def test_mode_b_grades_blind_and_computes(run_dir) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    assert "BÍ-MẬT-JUDGE" not in _text(at)
    assert "Câu trả lời có nêu ý này không?" in _text(at)
    at = _click(at, "1 · Có, đúng")
    assert "Ngoài các ý vừa chấm, câu trả lời có thêm thông tin nào không ổn không?" in _text(at)
    at = _click(at, "1 · Không")
    assert "Số Điều/Khoản viết trong lời văn có đúng không?" in _text(at)
    at = _click(at, "3 · Lời văn không nhắc số nào")
    assert any("Tự tính: Đúng (1/1" in s.value for s in at.success)
    result = qg.QuizGrades(run_dir).items["a"]["result"]
    assert (result["correctness"], result["faithful"], result["references_match"]) == (
        "correct",
        True,
        "none",
    )
    assert "Từ chối như vậy có đúng không?" in _text(at)  # refused answer: one question
    at = _click(at, "1 · Đúng")
    assert qg.QuizGrades(run_dir).items["n"]["result"]["refusal_correct"] == "yes"
    at = _click(at, "← Quay lại")
    assert "n" not in qg.QuizGrades(run_dir).items
    assert "Từ chối như vậy có đúng không?" in _text(at)


@pytest.mark.parametrize(
    ("button", "value", "expected"),
    [
        ("2 · Có, không có trong các khoản luật nhưng không trái luật", "unsupported", "Đúng"),
        ("3 · Có, sai hoặc trái với luật", "wrong", "Sai"),
    ],
)
def test_mode_b_extra_information_picks_sentences(run_dir, button, value, expected) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    at = _click(at, "1 · Có, đúng")
    at = _click(at, button)
    assert "Chọn các câu" in _text(at)
    at = _click(at, "Lưu các câu đã chọn")  # nothing ticked: refused, still on this step
    assert any("Chọn ít nhất một câu" in e.value for e in at.error)
    assert "Chọn các câu" in _text(at)  # still picking sentences
    at.checkbox[0].check().run()
    at = _click(at, "Lưu các câu đã chọn")
    at = _click(at, "1 · Đúng")
    r = qg.QuizGrades(run_dir).items["a"]["result"]
    assert (r["extra"], r["faithful"], r["extra_sentences"]) == (
        value,
        False,
        ["Không quá 60 ngày."],
    )
    assert any(f"Tự tính: {expected} (1/1" in s.value for s in at.success)


def test_mode_b_extra_unsure_leaves_faithful_undecided(run_dir) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    at = _click(at, "1 · Có, đúng")
    at = _click(at, "4 · Không chắc")
    at = _click(at, "1 · Đúng")
    r = qg.QuizGrades(run_dir).items["a"]["result"]
    assert (r["extra"], r["faithful"], r["correctness"]) == ("unsure", None, "correct")


@pytest.mark.parametrize(
    ("button", "value"), [("1 · Đúng", "yes"), ("2 · Sai", "no"), ("3 · Không chắc", "unsure")]
)
def test_mode_b_refused_answer_screen(run_dir, button, value) -> None:
    """A refused answer: the answer and the clauses given to the model, no point list,
    one question with three choices; the choice is saved and the grading is done."""
    qg.QuizGrades(run_dir).answer("a", False, 1, "point", "covered", idx=0)
    qg.QuizGrades(run_dir).answer("a", False, 1, "extra", "no")
    qg.QuizGrades(run_dir).answer("a", False, 1, "references", "yes")
    at = AppTest.from_file(APP, default_timeout=120).run()
    text = _text(at)
    assert "Lương tối thiểu vùng?" in text and "Câu trả lời của hệ thống (từ chối)" in text
    assert "Không đủ căn cứ." in text and "Khoản luật đưa cho model (1)" in text
    assert "Ý bắt buộc" not in text and "câu 2/2" in text
    assert "Từ chối như vậy có đúng không?" in text
    labels = [b.label for b in at.button if b.label[:1].isdigit()]
    assert labels == ["1 · Đúng", "2 · Sai", "3 · Không chắc"]
    at = _click(at, button)
    assert qg.QuizGrades(run_dir).items["n"]["result"] == {
        "refused": True,
        "refusal_correct": value,
    }
    assert any("Đã chấm xong 2 câu" in s.value for s in at.success)


def test_mode_b_answered_refusal_item(run_dir) -> None:
    """A near_scope question the system answered: no point list, one question with four
    choices about the answer; no judge (none exists for it)."""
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
    labels = [b.label for b in at.button if b.label[:1].isdigit()]
    assert labels == [f"{n} · {label}" for n, (_v, label) in enumerate(qw.NEAR_CHOICES, 1)]
    at = _click(at, "3 · Không sai")
    assert qg.QuizGrades(run_dir).items["n"]["result"] == {
        "refused": False,
        "near_scope": True,
        "near_answer": "should_refuse",
    }
    assert any("lẽ ra phải từ chối" in s.value for s in at.success)
    at = _click(at, "← Quay lại")
    assert "n" not in qg.QuizGrades(run_dir).items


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
