"""The test-run freeze: it refuses when a run has touched test items, and `check`
lists every pinned difference between a run and the freeze."""

import json

from app.evaluation import freeze


def _run(runs, name, split, ids):
    d = runs / name
    d.mkdir(parents=True)
    (d / "config.json").write_text(json.dumps({"split": split}), "utf-8")
    (d / "results.jsonl").write_text("".join(json.dumps({"id": i}) + "\n" for i in ids), "utf-8")


def test_exposure_counts_test_ids_per_run(tmp_path) -> None:
    _run(tmp_path, "a-dev", "dev", ["d1", "d2"])
    _run(tmp_path, "b-dev", "dev", ["d1", "t1"])
    out = freeze.test_exposure(tmp_path, {"t1", "t2"})
    assert out == [
        {"run_id": "a-dev", "split": "dev", "test_ids": 0},
        {"run_id": "b-dev", "split": "dev", "test_ids": 1},
    ]


def _freeze():
    return {
        "dataset_sha256": "abc",
        "as_of": "2026-12-24",
        "system_prompt_sha256": "s",
        "verify_prompt_sha256": "",
        "judge_version": 3,
        "judge_prompt_sha256": "j",
        "settings": {"llm_model": "m", "retrieval_top_k": "8", "answer_prompt": "v1"},
    }


def test_check_matches_and_lists_differences() -> None:
    f = _freeze()
    config = {k: v for k, v in f.items() if k != "settings"}
    config["split"] = "test"
    config["settings"] = {"llm_model": "m", "retrieval_top_k": "8", "llm_tokens_per_minute": "1"}
    assert freeze.check(f, config) == []  # answer_prompt missing -> old default v1
    config["settings"]["retrieval_top_k"] = "5"
    config["judge_prompt_sha256"] = "other"
    diffs = freeze.check(f, config)
    assert len(diffs) == 2
    assert diffs[0].startswith("judge_prompt_sha256") and diffs[1].startswith("settings.retrieval")


def test_check_requires_the_test_split() -> None:
    f = _freeze()
    config = {**{k: v for k, v in f.items() if k != "settings"}, "split": "dev"}
    config["settings"] = dict(f["settings"])
    assert freeze.check(f, config) == ["split: 'dev' != 'test'"]
