"""Eval runner: answers the verified questions of one split, grades them with the
judge, and writes everything under eval/runs/<run_id>/:

    config.json     settings (no secrets), dataset sha256, git commit, prompt hashes
    results.jsonl   one record per question attempt (appended; the last one counts)
    metrics.json    metrics with bootstrap 95% CIs, overall and per type
    report.md       the same as a table

Resumable: a daily quota (LLMQuotaExceededError) saves progress and stops; run the
same command with --run-id to continue the next day. Answers and judge verdicts come
back from the on-disk cache, so a resume does not pay twice. Other API errors are
recorded with status "error": they are not wrong answers nor refusals, are excluded
from the metrics, and are retried on resume.

    python -m app.evaluation.run --split dev [--run-id ID]
                                 [--limit N] [--no-judge] [--allow-test]

The test split is refused unless --allow-test is given.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

import httpx

from app.config import Settings, get_settings
from app.evaluation import dataset as ds
from app.evaluation import judge as jg
from app.evaluation import report
from app.evaluation.dataset import EvalItem
from app.evaluation.refs import Ref, find_refs
from app.law.chunks import Chunk
from app.providers import LLMError, LLMQuotaExceededError
from app.rag.llm_runtime import CachingLLM, PacedLLM
from app.rag.pipeline import AskPipeline
from app.rag.prompt import system_prompt
from app.rag.schemas import LLMAnswer

EXIT_QUOTA = 3
# Every eval run applies the law as of this date (stored in config.json), so results do
# not change when a later amendment takes effect. Changing it means a new run.
EVAL_AS_OF = dt.date(2026, 12, 24)

SETTINGS_KEYS = (
    "llm_provider",
    "llm_model",
    "llm_base_url",
    "llm_effort",
    "llm_max_tokens",
    "answer_prompt",
    "answer_verify",
    "verify_max_tokens",
    "llm_json_strict",
    "llm_tokens_per_minute",
    "llm_requests_per_minute",
    "embedding_provider",
    "embedding_model",
    "embedding_model_revision",
    "retrieval_top_k",
    "reranker_provider",
    "judge_provider",
    "judge_model",
    "judge_base_url",
    "judge_effort",
    "judge_max_tokens",
    "judge_json_strict",
    "judge_tokens_per_minute",
    "judge_requests_per_minute",
)
# Must be equal for a resume to append to the same run.
PINNED = (
    "dataset_sha256",
    "split",
    "as_of",
    "system_prompt_sha256",
    "judge_prompt_sha256",
    "verify_prompt_sha256",
)
# Pinned keys added after some runs were made: what those runs used.
PINNED_DEFAULTS = {"verify_prompt_sha256": ""}
# Pacing only decides when requests are sent, not what they return, so a resume may change
# it (e.g. to stay under a provider limit discovered mid-run). Each resume records its own.
PACING_KEYS = (
    "llm_tokens_per_minute",
    "llm_requests_per_minute",
    "judge_tokens_per_minute",
    "judge_requests_per_minute",
)


# Settings added after some runs were made: what those runs used.
SETTING_DEFAULTS = {"answer_prompt": "v1", "answer_verify": "False", "verify_max_tokens": "16000"}


def resume_conflicts(config: dict, fresh: dict) -> list[str]:
    """What differs between a run's config and the current one, pacing excepted."""
    changed = [k for k in PINNED if config.get(k, PINNED_DEFAULTS.get(k)) != fresh[k]]
    changed += [
        f"settings.{k}"
        for k in SETTINGS_KEYS
        if k not in PACING_KEYS
        and config["settings"].get(k, SETTING_DEFAULTS.get(k)) != fresh["settings"][k]
    ]
    return changed


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def git_commit() -> tuple[str, bool | None]:
    """(commit, dirty). GIT_COMMIT / GIT_DIRTY override (the container has no .git)."""
    if os.environ.get("GIT_COMMIT"):
        dirty = os.environ.get("GIT_DIRTY")
        return os.environ["GIT_COMMIT"], None if dirty is None else dirty.lower() == "true"
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
        status = subprocess.run(
            ["git", "status", "--porcelain"], capture_output=True, text=True, check=True
        ).stdout
        return commit, bool(status.strip())
    except (OSError, subprocess.CalledProcessError):
        return "unknown", None


def verify_prompt_sha() -> str:
    from app.rag import verify

    return sha256_text(verify.VERIFY_SYSTEM_PROMPT + json.dumps(verify.VERIFY_SCHEMA))


def judge_prompt_sha() -> str:
    return sha256_text(jg.JUDGE_SYSTEM_PROMPT + json.dumps(jg.JUDGE_SCHEMA))


def build_config(
    s: Settings, *, run_id: str, split: str, dataset_rel: str, dataset_sha: str, as_of: dt.date
) -> dict:
    commit, dirty = git_commit()
    return {
        "run_id": run_id,
        "created_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "split": split,
        "dataset": dataset_rel,
        "dataset_sha256": dataset_sha,
        "as_of": as_of.isoformat(),
        "git_commit": commit,
        "git_dirty": dirty,
        "settings": {k: str(getattr(s, k)) for k in SETTINGS_KEYS},
        "system_prompt_sha256": sha256_text(system_prompt(s.answer_prompt)),
        "judge_prompt_sha256": judge_prompt_sha(),
        "verify_prompt_sha256": verify_prompt_sha() if s.answer_verify else "",
        "judge_version": jg.JUDGE_VERSION,
        "judge_family_check": jg.check_judge_family(s),
        "resumes": [],
    }


def _valid_answer(text: str) -> bool:
    """A cacheable output of the answer LLM: an answer, or an answer check (G3)."""
    from app.rag.verify import _Out

    for model in (LLMAnswer, _Out):
        try:
            model.model_validate_json(text)
        except ValueError:
            continue
        return True
    return False


def batch_llm(provider, *, tpm: int, rpm: int, cache_dir: Path | None, validator):
    paced = PacedLLM(provider, tokens_per_minute=tpm, requests_per_minute=rpm)
    return CachingLLM(paced, cache_dir, validator=validator) if cache_dir else paced


class Runner:
    """The loop, independent of how the pipeline and judge are built (testable)."""

    def __init__(
        self,
        *,
        pipeline: AskPipeline,
        judge: jg.Judge | None,
        chunks: dict[str, Chunk],
        run_dir: Path,
        as_of: dt.date,
        log=print,
    ) -> None:
        self.pipeline = pipeline
        self.judge = judge
        self.chunks = chunks
        self.run_dir = run_dir
        self.as_of = as_of
        self.log = log

    @property
    def results_path(self) -> Path:
        return self.run_dir / "results.jsonl"

    def _append(self, record: dict) -> None:
        with self.results_path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def todo(self, items: list[EvalItem]) -> list[EvalItem]:
        done = {
            i
            for i, r in report.last_records(report.load_records(self.results_path)).items()
            if r["status"] == "ok"
        }
        return [i for i in items if i.id not in done]

    def run(self, items: list[EvalItem], limit: int | None = None) -> str:
        """Returns "done", "quota" (stopped on a daily quota) or "limit"."""
        pending = self.todo(items)
        self.log(f"{len(items) - len(pending)} already done, {len(pending)} to run")
        for n, item in enumerate(pending):
            if limit is not None and n >= limit:
                return "limit"
            base = {"id": item.id, "type": item.type, "ts": time.time()}
            try:
                resp = self.pipeline.ask(item.question, self.as_of)
            except LLMQuotaExceededError as e:
                self.log(f"{item.id}: daily quota of the answer model exhausted, stopping: {e}")
                return "quota"
            except (LLMError, httpx.HTTPError) as e:
                self.log(f"{item.id}: API error (excluded, retried on resume): {e}")
                self._append({**base, "status": "error", "stage": "answer", "error": repr(e)})
                continue
            record = {
                **base,
                "status": "ok",
                "refused": resp.refused,
                "refusal_reason": resp.refusal_reason,
                "answer": resp.answer,
                "citations": [c.chunk_id for c in resp.citations],
                "rejected_citations": resp.rejected_citations,
                "text_refs": [str(r) for r in find_refs(resp.answer)],
                "retrieval": [h.model_dump(mode="json") for h in resp.retrieval],
                "warnings": resp.warnings,
                "latency_ms": resp.latency_ms.model_dump(),
                "llm_usage": resp.llm_usage.model_dump() if resp.llm_usage else None,
                "verify_usage": resp.verify_usage.model_dump() if resp.verify_usage else None,
                "verification": resp.verification,
                "judge": None,
            }
            if self.judge is not None and item.answerable and not resp.refused:
                try:
                    context = [h.chunk_id for h in resp.retrieval if h.status == "kept"]
                    record["judge"] = self.grade(
                        item, resp.answer, record["citations"], context
                    ).as_dict()
                except LLMQuotaExceededError as e:
                    self.log(f"{item.id}: daily quota of the judge exhausted, stopping: {e}")
                    return "quota"
                except (LLMError, httpx.HTTPError) as e:
                    self.log(f"{item.id}: judge API error (excluded, retried on resume): {e}")
                    self._append({**base, "status": "error", "stage": "judge", "error": repr(e)})
                    continue
            self._append(record)
            verdict = record["judge"]["correctness"] if record["judge"] else "-"
            self.log(f"{item.id}: refused={resp.refused} cited={record['citations']} {verdict}")
        return "done"

    def grade(
        self, item: EvalItem, answer: str, cited: list[str], context: list[str]
    ) -> jg.Verdict:
        """`context`: the chunk ids given to the answer model (faithfulness is judged
        against all of them); `cited`: the ones the answer cites."""
        assert self.judge is not None
        referenced = [(ref, lookup_ref(ref, self.chunks)) for ref in find_refs(answer)]
        message = jg.build_judge_message(
            item.question,
            item.reference_answer,
            item.required_points,
            item.optional_points,
            answer,
            [self.chunks[c] for c in context if c in self.chunks],
            cited,
            referenced,
        )
        return self.judge.grade(message, len(item.required_points))


def lookup_ref(ref: Ref, chunks: dict[str, Chunk]) -> Chunk | None:
    """The text a reference points at; None if it does not exist in the Code.
    "Điều N" of an article with clauses gets all its clauses joined."""
    if ref.clause is not None:
        return chunks.get(ref.chunk_id)
    if ref.chunk_id in chunks:
        return chunks[ref.chunk_id]
    parts = [c for c in chunks.values() if c.article == ref.article]
    if not parts:
        return None
    return replace(
        parts[0], chunk_id=ref.chunk_id, clause=None, content="\n".join(p.content for p in parts)
    )


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--split", required=True, choices=ds.SPLITS)
    ap.add_argument("--run-id")
    ap.add_argument("--dataset", type=Path)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--no-judge", action="store_true")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--allow-test", action="store_true")
    args = ap.parse_args(argv)

    if args.split == "test" and not args.allow_test:
        print("Refusing to run the test split without --allow-test.")
        return 1
    s = get_settings()
    eval_dir = Path(s.eval_dir)
    path = args.dataset or ds.default_path(eval_dir)
    items = [i for i in ds.load(path) if i.split == args.split and i.verified]
    if not items:
        print(f"No verified items in split {args.split!r} of {path}; review them first.")
        return 1
    if not args.no_judge and any(i.schema != 2 for i in items):
        print(
            f"{path} has no required points (schema v1); the judge (v2) grades each required "
            "point. Use a v2 dataset (qa_v2.jsonl) or --no-judge."
        )
        return 1
    try:
        rel = str(path.resolve().relative_to(eval_dir.resolve())).replace("\\", "/")
    except ValueError:
        rel = str(path)
    dataset_sha = hashlib.sha256(path.read_bytes()).hexdigest()

    run_id = args.run_id or f"{dt.datetime.now().strftime('%Y%m%d-%H%M')}-{args.split}"
    run_dir = eval_dir / "runs" / run_id
    config_path = run_dir / "config.json"
    if config_path.exists():
        config = json.loads(config_path.read_text(encoding="utf-8"))
        as_of = EVAL_AS_OF  # a run made with another as_of is not resumed
        fresh = build_config(
            s,
            run_id=run_id,
            split=args.split,
            dataset_rel=rel,
            dataset_sha=dataset_sha,
            as_of=as_of,
        )
        changed = resume_conflicts(config, fresh)
        if changed:
            print(f"Cannot resume {run_id}: changed since the run started: {changed}")
            return 1
        config["resumes"].append(
            {
                "at": fresh["created_at"],
                "git_commit": fresh["git_commit"],
                "pacing": {k: fresh["settings"][k] for k in PACING_KEYS},
            }
        )
    else:
        as_of = EVAL_AS_OF
        config = build_config(
            s,
            run_id=run_id,
            split=args.split,
            dataset_rel=rel,
            dataset_sha=dataset_sha,
            as_of=as_of,
        )
        run_dir.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"run {run_id}: {len(items)} verified {args.split} items; {config['judge_family_check']}")

    from app.law.chunks import build_chunks
    from app.law.loader import load_law
    from app.providers import get_llm_provider
    from app.rag.service import build_pipeline

    pipeline = build_pipeline(s)
    if not (s.llm_tokens_per_minute or s.llm_requests_per_minute):
        print("WARNING: answer pacing is off (LLM_TOKENS_PER_MINUTE / LLM_REQUESTS_PER_MINUTE)")
    cache = None if args.no_cache else eval_dir / "cache"
    pipeline.llm = batch_llm(
        pipeline.llm,
        tpm=s.llm_tokens_per_minute,
        rpm=s.llm_requests_per_minute,
        cache_dir=cache and cache / "llm",
        validator=_valid_answer,
    )
    if pipeline.verifier is not None:
        # same paced, cached client as the answers (the check is an answer-LLM call)
        pipeline.verifier.llm = pipeline.llm
        if not args.no_judge and s.llm_model == s.judge_model:
            print("The answer check model must not be the judge model.")
            return 1
    judge = None
    if not args.no_judge:
        js = jg.judge_settings(s)
        judge = jg.Judge(
            batch_llm(
                get_llm_provider(js),
                tpm=s.judge_tokens_per_minute,
                rpm=s.judge_requests_per_minute,
                cache_dir=cache and cache / "judge",
                validator=jg.valid_judge_text,
            ),
            max_tokens=s.judge_max_tokens,
        )
    loaded = load_law(s.law_raw_dir)
    chunks = {c.chunk_id: c for c in build_chunks(loaded.law, loaded.meta)}
    runner = Runner(pipeline=pipeline, judge=judge, chunks=chunks, run_dir=run_dir, as_of=as_of)
    outcome = runner.run(items, limit=args.limit)
    if not args.no_judge and outcome != "quota":
        from app.evaluation import near_judge

        outcome = near_judge.classify_run(
            run_dir, ds.load(path), near_judge.build_judge(s, cache), chunks
        )
        near_judge.write_markdown(run_dir, ds.load(path))
    result = report.write(run_dir, ds.load(path))
    c = result["counts"]
    print(
        f"{outcome}: scored {c['scored']}/{c['verified_in_split']}, "
        f"errors {len(c['errors_excluded'])}, pending {len(c['pending'])}; "
        f"report: {run_dir / 'report.md'}"
    )
    if outcome == "quota":
        print(f"Daily quota reached. Resume later with: --split {args.split} --run-id {run_id}")
        return EXIT_QUOTA
    return 0


if __name__ == "__main__":
    sys.exit(main())
