"""The evaluation freeze before the single test run (ADR 0017).

    python -m app.evaluation.freeze write --dataset /eval/datasets/qa_v3.jsonl
    python -m app.evaluation.freeze check --run-id ID

`write` records, in eval/freeze/eval-freeze-v1.json, everything a test run depends on:
the dataset sha256 and its verified item counts per split and type, as_of, the answer
prompt and its sha256, the judge and near_scope judge versions and prompt sha256, every
setting a run pins (pacing excepted) and the code commit. It also records that no run
in eval/runs/ has used a test item: each run's split and how many test ids its records
hold. It refuses to write if any run holds a test id.

`check` compares a run's config.json with the freeze and lists every difference
(an empty list: the run used the frozen configuration).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

from app.evaluation import dataset as ds
from app.evaluation import judge as jg
from app.evaluation import near_judge as nj
from app.evaluation import run as rn

TAG = "eval-freeze-v1"
RECORD_FILES = ("results.jsonl", "rankings.jsonl")


def freeze_path(eval_dir: Path) -> Path:
    return Path(eval_dir) / "freeze" / f"{TAG}.json"


def near_prompt_sha() -> str:
    return rn.sha256_text(nj.NEAR_SYSTEM_PROMPT + json.dumps(nj.NEAR_SCHEMA))


def test_exposure(runs_dir: Path, test_ids: set[str]) -> list[dict]:
    """Per run: its split and how many of its records are test items."""
    out = []
    for run_dir in sorted(p for p in Path(runs_dir).iterdir() if p.is_dir()):
        config = run_dir / "config.json"
        split = json.loads(config.read_text("utf-8")).get("split") if config.exists() else None
        ids: set[str] = set()
        for name in RECORD_FILES:
            f = run_dir / name
            if f.exists():
                for line in f.read_text("utf-8").splitlines():
                    if line.strip():
                        ids.add(json.loads(line).get("id"))
        out.append({"run_id": run_dir.name, "split": split, "test_ids": len(ids & test_ids)})
    return out


def build(s, dataset_path: Path, dataset_rel: str, runs_dir: Path) -> dict:
    items = ds.load(dataset_path)
    counts: dict[str, dict[str, int]] = {}
    for i in items:
        if i.verified:
            by_type = counts.setdefault(i.split, {})
            by_type[i.type] = by_type.get(i.type, 0) + 1
    exposure = test_exposure(runs_dir, {i.id for i in items if i.split == "test"})
    run_config = rn.build_config(
        s,
        run_id=TAG,
        split="test",
        dataset_rel=dataset_rel,
        dataset_sha=hashlib.sha256(dataset_path.read_bytes()).hexdigest(),
        as_of=rn.EVAL_AS_OF,
    )
    return {
        "tag": TAG,
        "created_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "code_commit": run_config["git_commit"],
        "code_dirty": run_config["git_dirty"],
        "dataset": dataset_rel,
        "dataset_sha256": run_config["dataset_sha256"],
        "verified_items": {k: dict(sorted(v.items())) for k, v in sorted(counts.items())},
        "as_of": run_config["as_of"],
        "answer_prompt": s.answer_prompt,
        "system_prompt_sha256": run_config["system_prompt_sha256"],
        "verify_prompt_sha256": run_config["verify_prompt_sha256"],
        "judge_version": jg.JUDGE_VERSION,
        "judge_prompt_sha256": run_config["judge_prompt_sha256"],
        "near_judge_version": nj.NEAR_JUDGE_VERSION,
        "near_judge_prompt_sha256": near_prompt_sha(),
        "settings": {k: v for k, v in run_config["settings"].items() if k not in rn.PACING_KEYS},
        "runs_before_freeze": exposure,
    }


PINNED = (
    "dataset_sha256",
    "as_of",
    "system_prompt_sha256",
    "verify_prompt_sha256",
    "judge_version",
    "judge_prompt_sha256",
)


def check(freeze: dict, config: dict) -> list[str]:
    """Every pinned field and setting where the run's config differs from the freeze."""
    diffs = [
        f"{k}: {config.get(k)!r} != {freeze[k]!r}"
        for k in PINNED
        if config.get(k, rn.PINNED_DEFAULTS.get(k)) != freeze[k]
    ]
    for k, v in freeze["settings"].items():
        got = config["settings"].get(k, rn.SETTING_DEFAULTS.get(k))
        if got != v:
            diffs.append(f"settings.{k}: {got!r} != {v!r}")
    if config.get("split") != "test":
        diffs.append(f"split: {config.get('split')!r} != 'test'")
    return diffs


def main(argv: list[str] | None = None) -> int:
    from app.config import get_settings

    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("command", choices=("write", "check"))
    ap.add_argument("--dataset", type=Path)
    ap.add_argument("--run-id")
    args = ap.parse_args(argv)
    s = get_settings()
    eval_dir = Path(s.eval_dir)
    out = freeze_path(eval_dir)
    if args.command == "write":
        if out.exists():
            print(f"{out} already exists; a freeze is written once.")
            return 1
        path = args.dataset or ds.default_path(eval_dir)
        try:
            rel = str(path.resolve().relative_to(eval_dir.resolve())).replace("\\", "/")
        except ValueError:
            rel = str(path)
        data = build(s, path, rel, eval_dir / "runs")
        exposed = [r["run_id"] for r in data["runs_before_freeze"] if r["test_ids"]]
        if exposed or any(r["split"] == "test" for r in data["runs_before_freeze"]):
            print(f"Runs already used test items: {exposed}. Not writing the freeze.")
            return 1
        if data["code_dirty"]:
            print("The working tree is dirty; commit before freezing.")
            return 1
        out.parent.mkdir(parents=True, exist_ok=True)
        ds.write_atomic(out, json.dumps(data, ensure_ascii=False, indent=1) + "\n")
        print(json.dumps(data, ensure_ascii=False, indent=1))
        return 0
    if not args.run_id:
        ap.error("check needs --run-id")
    freeze = json.loads(out.read_text("utf-8"))
    config = json.loads((eval_dir / "runs" / args.run_id / "config.json").read_text("utf-8"))
    diffs = check(freeze, config)
    print("matches the freeze" if not diffs else "\n".join(diffs))
    return 0 if not diffs else 1


if __name__ == "__main__":
    sys.exit(main())
