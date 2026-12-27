"""Does the product still answer as the frozen system does? No LLM is called.

    python -m app.evaluation.parity [--run-id 20261225-g0-dev-v3]

Asks every dev question of a frozen run through the real HTTP endpoint (POST /ask, with
the real embedding model and database) and checks, per question:

- top-8: same chunk ids in the same order as the run's record, and the scores;
- request to the LLM: the run cached each answer under the sha256 of the whole request
  (provider, model and parameters, system prompt, user message with the context, output
  schema, max_tokens). The same hash is computed for the request /ask makes now. It exists
  in the cache only if every byte is the same;
- answer, citations and refusal equal the record when that cached answer is replayed.

The LLM is replaced by a reader of the cache: a request that is not in it is a failure,
never a call. The configuration is also compared with eval/freeze/eval-freeze-v1.json.
Only dev runs are accepted. Writes eval/freeze/parity-<run_id>.json and .md.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from app.evaluation import dataset as ds
from app.evaluation import freeze as fz
from app.evaluation import report
from app.evaluation import run as rn
from app.providers import LLMError
from app.rag.guard import Budget, InMemoryLedger
from app.rag.llm_runtime import CachingLLM

DEFAULT_RUN = "20261225-g0-dev-v3"


class ReplayLLM:
    """Stands where the network call was. Computes the frozen cache key and reads it."""

    def __init__(self, real, cache_dir: Path) -> None:
        # `real` only names the provider and its parameters; it is never called.
        self._cache = CachingLLM(real, cache_dir)
        self.requests: list[tuple[str, bool]] = []  # (sha256, found)

    def params(self) -> dict:
        return self._cache.params()

    def generate(self, system, messages, *, json_schema=None, max_tokens=1024):
        key = self._cache.key(system, messages, json_schema, max_tokens)
        found = (self._cache.cache_dir / f"{key}.json").exists()
        self.requests.append((key, found))
        if not found:
            raise LLMError("request differs from the frozen one")
        return self._cache.generate(
            system, messages, json_schema=json_schema, max_tokens=max_tokens
        )


def compare(record: dict, body: dict, requests: list[tuple[str, bool]]) -> dict:
    """One question: the frozen record against the /ask response."""
    was = [(h["chunk_id"], h["status"]) for h in record["retrieval"]]
    now = [(h["chunk_id"], h["status"]) for h in body.get("retrieval", [])]
    diffs = [
        abs(a["score"] - b["score"])
        for a, b in zip(record["retrieval"], body.get("retrieval", []), strict=False)
    ]
    return {
        "id": record["id"],
        "top_k_same": was == now,
        "max_score_diff": max(diffs, default=0.0),
        "request_sha256": requests[0][0] if requests else None,
        "request_same": len(requests) == 1 and requests[0][1],
        "answer_same": all(body.get(k) == record[k] for k in ("answer", "refused"))
        and [c["chunk_id"] for c in body.get("citations", [])] == record["citations"],
    }


def main(argv: list[str] | None = None) -> int:
    import logging

    from fastapi.testclient import TestClient

    from app.config import get_settings
    from app.main import build_ask_pipeline, create_app

    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--run-id", default=DEFAULT_RUN)
    args = ap.parse_args(argv)
    # Only this process: many questions from one caller, and no answer from the API cache.
    s = get_settings().model_copy(
        update={"ask_rate_per_minute": 0, "ask_rate_per_day": 0, "answer_cache_ttl_seconds": 0}
    )
    eval_dir = Path(s.eval_dir)
    config = json.loads((eval_dir / "runs" / args.run_id / "config.json").read_text("utf-8"))
    if config["split"] != "dev":
        print("Only dev runs: the test split is not used here.")
        return 1
    freeze = json.loads(fz.freeze_path(eval_dir).read_text("utf-8"))
    current = rn.build_config(
        s,
        run_id="parity",
        split="dev",
        dataset_rel=config["dataset"],
        dataset_sha=freeze["dataset_sha256"],
        as_of=rn.EVAL_AS_OF,
    )
    answer_keys = [k for k in freeze["settings"] if not k.startswith("judge_")]
    config_diffs = [
        f"settings.{k}: {current['settings'][k]!r} != {freeze['settings'][k]!r}"
        for k in answer_keys
        if current["settings"][k] != freeze["settings"][k]
    ]
    for k in ("system_prompt_sha256", "verify_prompt_sha256"):
        if current[k] != freeze[k]:
            config_diffs.append(k)

    items = {i.id: i for i in ds.load(eval_dir / config["dataset"]) if i.split == "dev"}
    records = report.last_records(
        report.load_records(eval_dir / "runs" / args.run_id / "results.jsonl")
    )
    pipeline = build_ask_pipeline(s, Budget(InMemoryLedger(), max_tokens=10**9, max_requests=10**6))
    replay = ReplayLLM(pipeline.llm.inner, eval_dir / "cache" / "llm")
    pipeline.llm.inner = replay
    app = create_app(load_pipeline=False, settings=s)
    app.state.pipeline = pipeline
    logging.getLogger().setLevel(logging.ERROR)

    rows = []
    with TestClient(app) as client:
        for item_id, record in records.items():
            replay.requests.clear()
            r = client.post(
                "/ask",
                json={"question": items[item_id].question, "as_of": config["as_of"]},
            )
            rows.append(compare(record, r.json(), list(replay.requests)))
    n = len(rows)
    count = {k: sum(r[k] for r in rows) for k in ("top_k_same", "request_same", "answer_same")}
    ok = (
        not config_diffs
        and n == len(records) == len(items_scored(items))
        and all(v == n for v in count.values())
    )
    commit, dirty = rn.git_commit()
    result = {
        "run_id": args.run_id,
        "created_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "git_commit": commit,
        "git_dirty": dirty,
        "same": ok,
        "questions": n,
        **count,
        "max_score_diff": max((r["max_score_diff"] for r in rows), default=0.0),
        "config_diffs": config_diffs,
        "llm_calls": 0,
        "per_question": rows,
    }
    out = eval_dir / "freeze" / f"parity-{args.run_id}"
    ds.write_atomic(out.with_suffix(".json"), json.dumps(result, indent=1) + "\n")
    ds.write_atomic(out.with_suffix(".md"), to_markdown(result))
    print(to_markdown(result))
    return 0 if ok else 1


def items_scored(items: dict) -> list:
    return [i for i in items.values() if i.verified]


def to_markdown(r: dict) -> str:
    bad = [
        x["id"]
        for x in r["per_question"]
        if not (x["top_k_same"] and x["request_same"] and x["answer_same"])
    ]
    n = r["questions"]
    return "\n".join(
        [
            f"# /ask against the frozen run {r['run_id']}",
            "",
            "Produced by `python -m app.evaluation.parity` (what is compared, and how, is in "
            "`backend/app/evaluation/parity.py`). No LLM call was made.",
            "",
            f"- code: {r['git_commit']}{' + uncommitted changes' if r['git_dirty'] else ''}",
            f"- result: **{'identical' if r['same'] else 'DIFFERENT'}**",
            "",
            "| check, through POST /ask | same |",
            "|---|---|",
            f"| top-8: chunk ids, order and version status | {r['top_k_same']} / {n} |",
            f"| request to the LLM (sha256 of every byte) | {r['request_same']} / {n} |",
            f"| answer, citations, refusal on replay | {r['answer_same']} / {n} |",
            f"| largest difference of a similarity score | {r['max_score_diff']:.6f} |",
            f"| settings and prompt hashes against eval-freeze-v1 | "
            f"{'same' if not r['config_diffs'] else '; '.join(r['config_diffs'])} |",
            "",
            f"Questions that differ: {', '.join(bad) or 'none'}.",
            "",
        ]
    )


if __name__ == "__main__":
    sys.exit(main())
