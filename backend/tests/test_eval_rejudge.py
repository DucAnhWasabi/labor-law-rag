"""rejudge: only point changes are accepted; changed answers are graded again with the
new points, appended as new records; the run's dataset sha256 is updated at the end."""

import json
from dataclasses import replace

import pytest

from app.evaluation import dataset as ds
from app.evaluation import rejudge as rj
from app.evaluation import report
from app.evaluation.dataset import EvalItem
from app.providers import LLMQuotaExceededError

COMMON = dict(split="dev", verified=True, points_verified_by="assistant", schema=2)


class _Verdict:
    def __init__(self, n):
        self.n = n

    def as_dict(self):
        return {"correctness": "correct", "n_points": self.n}


class _Runner:
    def __init__(self, quota=False):
        self.calls, self.quota = [], quota

    def grade(self, item, answer, cited, context):
        if self.quota:
            raise LLMQuotaExceededError("tpd")
        self.calls.append((item.id, list(item.required_points), answer, cited, context))
        return _Verdict(len(item.required_points))


def _items():
    return [
        EvalItem("a", "Q a?", "direct", ["d25-k2"], "ref", required_points=["x", "y"], **COMMON),
        EvalItem("b", "Q b?", "direct", ["d26"], "ref", required_points=["z"], **COMMON),
    ]


@pytest.fixture
def run(tmp_path):
    old, new = tmp_path / "old.jsonl", tmp_path / "new.jsonl"
    ds.save(old, _items())
    a, b = _items()
    ds.save(
        new,
        [
            replace(a, required_points=["x"], optional_points=["y"]),
            replace(b, points_verified_by="human"),
        ],
    )
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    config = {"split": "dev", "dataset_sha256": rj.sha256_file(old)}
    (run_dir / "config.json").write_text(json.dumps(config), "utf-8")
    hit = {"chunk_id": "d25-k2", "status": "kept"}
    recs = [
        {
            "id": i,
            "type": "direct",
            "status": "ok",
            "refused": False,
            "answer": f"ans {i}",
            "citations": ["d25-k2"],
            "retrieval": [hit],
            "judge": {"correctness": "partial"},
        }
        for i in "ab"
    ]
    (run_dir / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs), "utf-8")
    return run_dir, old, new


def test_rejudges_only_changed_points_and_updates_sha(run) -> None:
    run_dir, old, new = run
    runner = _Runner()
    assert rj.rejudge_run(run_dir, old, new, runner, log=lambda *_: None) == "done"
    assert runner.calls == [("a", ["x"], "ans a", ["d25-k2"], ["d25-k2"])]
    last = report.last_records(report.load_records(run_dir / "results.jsonl"))
    assert last["a"]["judge"] == {"correctness": "correct", "n_points": 1}
    assert last["a"]["rejudged"]["previous_judge"] == {"correctness": "partial"}
    assert last["b"]["judge"] == {"correctness": "partial"}  # only verified_by changed
    config = json.loads((run_dir / "config.json").read_text("utf-8"))
    assert config["dataset_sha256"] == rj.sha256_file(new)
    upd = config["dataset_updates"][0]
    assert upd["rejudged"] == ["a"] and upd["changed"]["b"] == ["points_verified_by"]
    assert len((run_dir / "results.jsonl").read_text("utf-8").splitlines()) == 3


def test_quota_keeps_the_old_sha_and_resumes(run) -> None:
    run_dir, old, new = run
    assert rj.rejudge_run(run_dir, old, new, _Runner(quota=True), log=lambda *_: None) == "quota"
    config = json.loads((run_dir / "config.json").read_text("utf-8"))
    assert config["dataset_sha256"] == rj.sha256_file(old)
    assert rj.rejudge_run(run_dir, old, new, _Runner(), log=lambda *_: None) == "done"


def test_refuses_a_wrong_old_file_or_other_changes(run, tmp_path) -> None:
    run_dir, old, new = run
    with pytest.raises(rj.RejudgeError, match="sha256"):
        rj.rejudge_run(run_dir, new, new, _Runner(), log=lambda *_: None)
    a, b = _items()
    ds.save(new, [replace(a, question="Khác?"), b])
    with pytest.raises(rj.RejudgeError, match="other than the points"):
        rj.rejudge_run(run_dir, old, new, _Runner(), log=lambda *_: None)


def test_judge_upgrade_regrades_only_answers_not_fully_correct(run) -> None:
    run_dir, old, _new = run
    # a was graded partial, b correct (v2)
    lines = (run_dir / "results.jsonl").read_text("utf-8").splitlines()
    recs = [json.loads(x) for x in lines]
    recs[1]["judge"] = {"correctness": "correct", "judge_version": 2}
    (run_dir / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs), "utf-8")
    config = json.loads((run_dir / "config.json").read_text("utf-8"))
    config.update(judge_prompt_sha256="v2sha", judge_version=2)
    (run_dir / "config.json").write_text(json.dumps(config), "utf-8")
    runner = _Runner()
    out = rj.upgrade_judge(run_dir, ds.load(old), runner, "v3sha", 3, log=lambda *_: None)
    assert out == "done" and [c[0] for c in runner.calls] == ["a"]
    last = report.last_records(report.load_records(run_dir / "results.jsonl"))
    assert "v2 -> v3" in last["a"]["rejudged"]["reason"]
    assert last["b"]["judge"]["correctness"] == "correct" and "rejudged" not in last["b"]
    config = json.loads((run_dir / "config.json").read_text("utf-8"))
    assert (config["judge_prompt_sha256"], config["judge_version"]) == ("v3sha", 3)
    upd = config["judge_updates"][0]
    assert (upd["rejudged"], upd["kept_fully_correct"]) == (["a"], ["b"])
    again = _Runner()
    rj.upgrade_judge(run_dir, ds.load(old), again, "v3sha", 3, log=lambda *_: None)
    assert again.calls == []


def test_judge_upgrade_quota_keeps_the_old_prompt(run) -> None:
    run_dir, old, _new = run
    config = json.loads((run_dir / "config.json").read_text("utf-8"))
    config.update(judge_prompt_sha256="v2sha", judge_version=2)
    (run_dir / "config.json").write_text(json.dumps(config), "utf-8")
    out = rj.upgrade_judge(run_dir, ds.load(old), _Runner(quota=True), "v3sha", 3, log=print)
    assert out == "quota"
    assert json.loads((run_dir / "config.json").read_text("utf-8"))["judge_version"] == 2
