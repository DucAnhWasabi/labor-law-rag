"""Re-grade a run's answers whose required / optional points changed after the run.

A run pins its dataset by sha256, so a resume is refused once the dataset changes. When
only the points changed (a human review of the lists), the answers are still valid but
their judge verdicts were made against the old lists. This command:

1. takes the run's original dataset file (`--old-dataset`, e.g. from git) and checks its
   sha256 against the run's config, so it is exactly the file the run used;
2. compares it with the current dataset: every difference must be in the point fields
   (required_points, optional_points, points_verified_by, verified), otherwise it stops;
3. grades again, with the current points, each answer of the run's split whose
   required or optional points changed and that the judge had graded. The new verdict
   is appended to results.jsonl as a new record (the old one stays; the newest wins),
   marked "rejudged";
4. when every such answer is graded, records the change in config.json
   ("dataset_updates") and pins the new dataset sha256, so the run can be resumed.

Stopping on the judge's daily quota saves what is done; run it again later (answers
already graded against the current points are skipped).

    python -m app.evaluation.rejudge --run-id ID --old-dataset PATH [--dataset PATH]

`--judge-upgrade` instead moves a run to the current judge version (ADR 0016): v3
only loosens v2 (conditions the question already states need not be repeated), so an
answer v2 graded fully correct stays correct and keeps its verdict; every other
judged answer is graded again with the current judge, appended as a new record. When
all are graded, config.json records the change ("judge_updates") and pins the new
judge prompt.

    python -m app.evaluation.rejudge --run-id ID --judge-upgrade
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
import time
from pathlib import Path

from app.evaluation import dataset as ds
from app.evaluation import report

POINT_FIELDS = ("required_points", "optional_points", "points_verified_by", "verified")
EXIT_QUOTA = 3


class RejudgeError(Exception):
    pass


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def points_sha(item) -> str:
    body = json.dumps([item.required_points, item.optional_points], ensure_ascii=False)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def diff(old_items, new_items) -> dict[str, list[str]]:
    """{id: changed fields}. Raises if anything but the point fields changed, or if
    items were added or removed."""
    old = {i.id: i for i in old_items}
    new = {i.id: i for i in new_items}
    if set(old) != set(new):
        raise RejudgeError(f"items added or removed: {sorted(set(old) ^ set(new))}")
    out = {}
    for item_id, a in old.items():
        b = new[item_id]
        fields = [f for f in a.__dataclass_fields__ if getattr(a, f) != getattr(b, f)]
        other = [f for f in fields if f not in POINT_FIELDS]
        if other:
            raise RejudgeError(f"{item_id}: fields other than the points changed: {other}")
        if fields:
            out[item_id] = fields
    return out


def to_rejudge(changes: dict[str, list[str]], new_items, split: str) -> list[str]:
    """Ids of the split whose required or optional points changed."""
    new = {i.id: i for i in new_items}
    return [
        i
        for i, fields in changes.items()
        if new[i].split == split
        and new[i].answerable
        and ({"required_points", "optional_points"} & set(fields))
    ]


def rejudge_run(run_dir: Path, old_path: Path, new_path: Path, runner, log=print) -> str:
    """Returns "done", "quota" or "error" (some answers failed; run again).
    `runner`: an object with .grade(item, answer, cited, context) -> Verdict
    (run.Runner)."""
    import httpx

    from app.providers import LLMError, LLMQuotaExceededError

    config_path = run_dir / "config.json"
    config = json.loads(config_path.read_text("utf-8"))
    if sha256_file(old_path) != config["dataset_sha256"]:
        raise RejudgeError(f"{old_path} is not the dataset this run used (sha256 differs)")
    new_sha = sha256_file(new_path)
    if new_sha == config["dataset_sha256"]:
        log("dataset unchanged; nothing to do")
        return "done"
    new_items = ds.load(new_path)
    changes = diff(ds.load(old_path), new_items)
    ids = to_rejudge(changes, new_items, config["split"])
    items = {i.id: i for i in new_items}
    results = run_dir / "results.jsonl"
    last = report.last_records(report.load_records(results))
    done, skipped, failed = [], [], []
    for item_id in ids:
        r = last.get(item_id)
        if r is None or r["status"] != "ok" or r["refused"] or not r.get("judge"):
            skipped.append(item_id)  # not graded: a resume grades it with the new points
            continue
        item = items[item_id]
        if (r.get("rejudged") or {}).get("points_sha256") == points_sha(item):
            done.append(item_id)
            continue
        context = [h["chunk_id"] for h in r["retrieval"] if h["status"] == "kept"]
        try:
            verdict = runner.grade(item, r["answer"], r["citations"], context)
        except LLMQuotaExceededError as e:
            log(f"{item_id}: daily quota of the judge exhausted, stopping: {e}")
            return "quota"
        except (LLMError, httpx.HTTPError) as e:
            log(f"{item_id}: judge API error (left for the next run): {e}")
            failed.append(item_id)
            continue
        record = {
            **r,
            "ts": time.time(),
            "judge": verdict.as_dict(),
            "rejudged": {
                "reason": "required / optional points changed after the run",
                "points_sha256": points_sha(item),
                "previous_judge": r["judge"],
            },
        }
        with results.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        done.append(item_id)
        log(f"{item_id}: rejudged")
    if failed:
        log(f"not all graded ({', '.join(failed)}); dataset sha256 not updated, run again")
        return "error"
    config.setdefault("dataset_updates", []).append(
        {
            "at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            "from_sha256": config["dataset_sha256"],
            "to_sha256": new_sha,
            "changed": changes,
            "rejudged": done,
            "not_graded_yet": skipped,
        }
    )
    config["dataset_sha256"] = new_sha
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"rejudged {len(done)}: {', '.join(done) or '-'}; dataset sha256 updated")
    return "done"


def upgrade_judge(run_dir: Path, items, runner, judge_sha: str, version: int, log=print) -> str:
    """Grades again, with the current judge, the judged answers of the run that the
    older judge did not grade fully correct. Returns "done", "quota" or "error"."""
    import httpx

    from app.providers import LLMError, LLMQuotaExceededError

    config_path = run_dir / "config.json"
    config = json.loads(config_path.read_text("utf-8"))
    if config["judge_prompt_sha256"] == judge_sha:
        log("run already graded with the current judge; nothing to do")
        return "done"
    old_version = config.get("judge_version")
    by_id = {i.id: i for i in items}
    results = run_dir / "results.jsonl"
    last = report.last_records(report.load_records(results))
    regraded, kept, failed = [], [], []
    for item_id, r in sorted(last.items()):
        item = by_id.get(item_id)
        if item is None or item.split != config["split"] or not item.answerable:
            continue
        if r["status"] != "ok" or r["refused"] or not r.get("judge"):
            continue
        if r["judge"].get("judge_version") == version:
            regraded.append(item_id)
            continue
        if r["judge"]["correctness"] == "correct":
            kept.append(item_id)
            continue
        context = [h["chunk_id"] for h in r["retrieval"] if h["status"] == "kept"]
        try:
            verdict = runner.grade(item, r["answer"], r["citations"], context)
        except LLMQuotaExceededError as e:
            log(f"{item_id}: daily quota of the judge exhausted, stopping: {e}")
            return "quota"
        except (LLMError, httpx.HTTPError) as e:
            log(f"{item_id}: judge API error (left for the next run): {e}")
            failed.append(item_id)
            continue
        record = {
            **r,
            "ts": time.time(),
            "judge": verdict.as_dict(),
            "rejudged": {
                "reason": f"judge v{old_version} -> v{version} "
                f"(not fully correct under v{old_version})",
                "previous_judge": r["judge"],
            },
        }
        with results.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        regraded.append(item_id)
        log(f"{item_id}: rejudged")
    if failed:
        log(f"not all graded ({', '.join(failed)}); judge prompt not updated, run again")
        return "error"
    config.setdefault("judge_updates", []).append(
        {
            "at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            "from_version": old_version,
            "to_version": version,
            "from_sha256": config["judge_prompt_sha256"],
            "to_sha256": judge_sha,
            "rejudged": regraded,
            "kept_fully_correct": kept,
        }
    )
    config["judge_prompt_sha256"] = judge_sha
    config["judge_version"] = version
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"judge v{version}: rejudged {len(regraded)}, kept {len(kept)} fully correct")
    return "done"


def main(argv: list[str] | None = None) -> int:
    from app.config import get_settings
    from app.evaluation import judge as jg
    from app.evaluation.run import Runner, batch_llm
    from app.law.chunks import build_chunks
    from app.law.loader import load_law
    from app.providers import get_llm_provider

    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--old-dataset", type=Path)
    ap.add_argument("--judge-upgrade", action="store_true")
    ap.add_argument("--dataset", type=Path, help="default: the run's dataset")
    args = ap.parse_args(argv)
    s = get_settings()
    eval_dir = Path(s.eval_dir)
    run_dir = eval_dir / "runs" / args.run_id
    config = json.loads((run_dir / "config.json").read_text("utf-8"))
    new_path = args.dataset or eval_dir / config["dataset"]
    js = jg.judge_settings(s)
    for k in (
        "judge_provider",
        "judge_model",
        "judge_base_url",
        "judge_effort",
        "judge_max_tokens",
        "judge_json_strict",
    ):
        if str(getattr(s, k)) != config["settings"][k]:
            print(f"{k} differs from the run's ({config['settings'][k]}); refusing")
            return 1
    judge = jg.Judge(
        batch_llm(
            get_llm_provider(js),
            tpm=s.judge_tokens_per_minute,
            rpm=s.judge_requests_per_minute,
            cache_dir=eval_dir / "cache" / "judge",
            validator=jg.valid_judge_text,
        ),
        max_tokens=s.judge_max_tokens,
    )
    loaded = load_law(s.law_raw_dir)
    chunks = {c.chunk_id: c for c in build_chunks(loaded.law, loaded.meta)}
    runner = Runner(pipeline=None, judge=judge, chunks=chunks, run_dir=run_dir, as_of=None)
    try:
        if args.judge_upgrade:
            from app.evaluation.run import judge_prompt_sha

            outcome = upgrade_judge(
                run_dir, ds.load(new_path), runner, judge_prompt_sha(), jg.JUDGE_VERSION
            )
        elif args.old_dataset is None:
            print("give --old-dataset or --judge-upgrade")
            return 1
        else:
            outcome = rejudge_run(run_dir, args.old_dataset, new_path, runner)
    except RejudgeError as e:
        print(f"refused: {e}")
        return 1
    report.write(run_dir, ds.load(new_path))
    if outcome == "quota":
        print("Daily quota reached; run the same command again later.")
        return EXIT_QUOTA
    return 0 if outcome == "done" else 2


if __name__ == "__main__":
    sys.exit(main())
