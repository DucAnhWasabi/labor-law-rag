"""Review CLI: shows the law text, saves after every action, resumes."""

import pytest

from app.config import Settings
from app.evaluation import dataset as ds
from app.evaluation.dataset import EvalItem
from app.evaluation.review import Reviewer
from app.law.chunks import build_chunks
from app.law.loader import load_law


@pytest.fixture(scope="module")
def chunks():
    loaded = load_law(Settings().law_raw_dir)
    return build_chunks(loaded.law, loaded.meta)


def _setup(tmp_path, chunks, answers):
    items = [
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
    r = Reviewer(path, ds.load(path), chunks, input_fn=lambda _: next(feed), print_fn=out.append)
    return r, path, out


def test_accept_edit_drop_are_saved(tmp_path, chunks) -> None:
    answers = ["e", "r", "Không quá 60 ngày (khoản 2 Điều 25).", "a", "d", "trùng câu khác"]
    r, path, out = _setup(tmp_path, chunks, answers)
    assert r.review(list(r.items)) == "done"
    saved = ds.load(path)
    assert [i.id for i in saved] == ["a"]
    assert saved[0].verified and saved[0].reference_answer == "Không quá 60 ngày (khoản 2 Điều 25)."
    dropped = ds.load(ds.dropped_path(path))
    assert dropped[0].id == "b" and "[dropped: trùng câu khác]" in dropped[0].notes
    text = "\n".join(out)
    assert "Không quá 60 ngày đối với công việc có chức danh nghề nghiệp" in text  # gold verbatim
    assert "[d25-k1]" in text and "[d25-k3]" in text  # neighbours
    assert "câu dẫn: Thời gian thử việc do hai bên thỏa thuận" in text
    assert "khoản 1 Điều 26: KHÔNG TỒN TẠI" in text  # Điều 26 has no khoản


def test_quit_keeps_progress_and_bad_gold_is_rejected(tmp_path, chunks) -> None:
    r, path, out = _setup(tmp_path, chunks, ["e", "g", "d25-k2, d999-k1", "a", "q"])
    assert r.review(list(r.items)) == "quit"
    saved = {i.id: i for i in ds.load(path)}
    assert saved["a"].verified and saved["a"].gold_chunks == ["d25-k2"]
    assert not saved["b"].verified
    assert any("d999-k1" in line for line in out)
