"""Blind grading page (Streamlit AppTest): reads the dataset the run used, shows the
required points of a v2 item, never shows the judge verdict, and labels criterion 3
as the Điều/Khoản numbers written in the answer, with a "Không nhắc" option.
Skipped where Streamlit is not installed (dev-only dependency)."""

import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("streamlit")

from streamlit import config
from streamlit.testing.v1 import AppTest

from app.config import get_settings
from app.evaluation import dataset as ds
from app.evaluation import human
from app.evaluation.dataset import EvalItem

APP = str(Path(__file__).resolve().parents[1] / "app" / "evaluation" / "grade_web.py")


@pytest.fixture
def run_dir(tmp_path, monkeypatch):
    eval_dir = tmp_path / "eval"
    item = EvalItem(
        "a",
        "Thử việc mấy ngày?",
        "direct",
        ["d25-k2"],
        "Không quá 60 ngày.",
        "dev",
        True,
        required_points=["Không quá 60 ngày"],
        optional_points=["Hai bên thỏa thuận"],
        schema=2,
    )
    (eval_dir / "datasets").mkdir(parents=True)
    ds.save(eval_dir / "datasets" / "qa_v2.jsonl", [item])
    run = eval_dir / "runs" / "r"
    run.mkdir(parents=True)
    (run / "config.json").write_text(json.dumps({"dataset": "datasets/qa_v2.jsonl"}), "utf-8")
    rec = {
        "id": "a",
        "type": "direct",
        "status": "ok",
        "refused": False,
        "answer": "Không quá 60 ngày.",
        "citations": ["d25-k2"],
        "judge": {
            "correctness": "partial",
            "faithful": False,
            "references_match": "no",
            "explanation": "BÍ-MẬT-CỦA-JUDGE",
        },
    }
    (run / "results.jsonl").write_text(json.dumps(rec, ensure_ascii=False) + "\n", "utf-8")
    human.export(run)
    monkeypatch.setenv("EVAL_DIR", str(eval_dir))
    get_settings.cache_clear()
    monkeypatch.setattr(sys, "argv", ["grade_web", "--run-id", "r"])
    old = config.get_option("server.address")
    config.set_option("server.address", "127.0.0.1")
    yield run
    config.set_option("server.address", old)
    get_settings.cache_clear()


def test_labels_points_and_blindness(run_dir) -> None:
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "Không quá 60 ngày" in text and "Hai bên thỏa thuận" in text
    assert "BÍ-MẬT-CỦA-JUDGE" not in text
    third = next(r for r in at.radio if r.label.startswith("3."))
    assert third.label == "3. Số Điều/Khoản viết trong câu trả lời"
    assert any(o.startswith("Không nhắc") for o in third.options)
    first = next(r for r in at.radio if r.label.startswith("1."))
    assert first.label == "1. Đúng so với các ý bắt buộc?"
