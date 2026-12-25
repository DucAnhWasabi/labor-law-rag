"""Eval runner: resumes after a daily quota, API errors are not scored, pacing waits are
kept out of llm_ms."""

import datetime as dt
import json
import time

import pytest

from app.config import Settings
from app.evaluation import dataset as ds
from app.evaluation import report, run
from app.evaluation.dataset import EvalItem
from app.evaluation.judge import Judge
from app.evaluation.refs import Ref
from app.evaluation.run import Runner, lookup_ref
from app.law.chunks import build_chunks
from app.law.loader import load_law
from app.providers import (
    LLMError,
    LLMQuotaExceededError,
    LLMResponse,
)
from app.providers.fake import FakeEmbedding, FakeLLM
from app.rag.llm_runtime import PacedLLM
from app.rag.pipeline import AskPipeline
from app.rag.retrieval import InMemoryRetriever

AS_OF = dt.date(2026, 12, 24)


@pytest.fixture(scope="module")
def law():
    loaded = load_law(Settings().law_raw_dir)
    chunks = build_chunks(loaded.law, loaded.meta)
    emb = FakeEmbedding(dim=64)
    retriever = InMemoryRetriever(chunks, emb.embed([c.embed_text for c in chunks]), emb.identity)
    return {c.chunk_id: c for c in chunks}, loaded.meta, emb, retriever


class Flaky:
    """FakeLLM, but raises the given error on chosen call numbers (1-based)."""

    def __init__(self, errors: dict[int, Exception]) -> None:
        self.errors = errors
        self.calls = 0
        self.inner = FakeLLM()

    def generate(self, system, messages, *, json_schema=None, max_tokens=1024) -> LLMResponse:
        self.calls += 1
        if self.calls in self.errors:
            raise self.errors[self.calls]
        return self.inner.generate(system, messages, json_schema=json_schema)


ITEMS = [
    EvalItem("d1", "Thời gian thử việc tối đa?", "direct", ["d25-k1"], "ref", "dev", True),
    EvalItem("d2", "Nghỉ thai sản bao lâu?", "direct", ["d139-k1"], "ref", "dev", True),
    EvalItem("d3", "Giờ làm việc ban đêm?", "direct", ["d106"], "ref", "dev", True),
]


def _runner(law, tmp_path, llm, judge=True):
    chunks, meta, emb, retriever = law
    pipeline = AskPipeline(embedder=emb, retriever=retriever, llm=llm, meta=meta, top_k=8)
    return Runner(
        pipeline=pipeline,
        judge=Judge(FakeLLM()) if judge else None,
        chunks=chunks,
        run_dir=tmp_path,
        as_of=AS_OF,
        log=lambda *_: None,
    )


def test_quota_stops_and_a_resume_runs_only_what_is_left(law, tmp_path) -> None:
    first = _runner(law, tmp_path, Flaky({2: LLMQuotaExceededError("RPD")}))
    assert first.run(ITEMS) == "quota"
    recs = report.load_records(tmp_path / "results.jsonl")
    assert [r["id"] for r in recs] == ["d1"]  # nothing written for the quota hit
    second_llm = Flaky({})
    assert _runner(law, tmp_path, second_llm).run(ITEMS) == "done"
    assert second_llm.calls == 2  # d2 and d3 only
    latest = report.last_records(report.load_records(tmp_path / "results.jsonl"))
    assert set(latest) == {"d1", "d2", "d3"} and all(r["status"] == "ok" for r in latest.values())
    assert latest["d1"]["judge"]["correctness"] == "correct"


def test_api_error_is_excluded_then_retried(law, tmp_path) -> None:
    r = _runner(law, tmp_path, Flaky({1: LLMError("HTTP 500")}), judge=False)
    assert r.run(ITEMS) == "done"
    result = report.compute(ITEMS, report.load_records(tmp_path / "results.jsonl"), "dev")
    assert result["counts"]["errors_excluded"] == ["d1"] and result["counts"]["scored"] == 2
    assert result["overall"]["false_refusal"]["n"] == 2  # the error is neither wrong nor a refusal
    again = _runner(law, tmp_path, Flaky({}), judge=False)
    again.run(ITEMS)
    result = report.compute(ITEMS, report.load_records(tmp_path / "results.jsonl"), "dev")
    assert result["counts"]["errors_excluded"] == [] and result["counts"]["scored"] == 3


def test_records_hold_retrieval_citations_and_latency(law, tmp_path) -> None:
    _runner(law, tmp_path, FakeLLM()).run(ITEMS[:1], limit=1)
    rec = json.loads((tmp_path / "results.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert len(rec["retrieval"]) == 8 and rec["retrieval"][0]["rank"] == 1
    assert rec["citations"] and "pacing_wait_ms" in rec["latency_ms"]


def test_pacing_wait_is_not_llm_time(law) -> None:
    _, meta, emb, retriever = law
    now = [0.0]

    def sleep(s: float) -> None:
        time.sleep(s)
        now[0] += s

    paced = PacedLLM(FakeLLM(), requests_per_minute=1, clock=lambda: now[0], sleep=sleep)
    pipeline = AskPipeline(embedder=emb, retriever=retriever, llm=paced, meta=meta, top_k=8)
    pipeline.ask("Giờ làm việc ban đêm?", AS_OF)
    now[0] = 59.7  # the next call has to wait ~0.8 s for the 60 s window
    resp = pipeline.ask("Giờ làm việc ban đêm?", AS_OF)
    lat = resp.latency_ms
    assert 700 <= lat.pacing_wait_ms <= 900
    assert lat.llm_ms < 300  # the fake model itself is instant
    assert lat.total_ms >= lat.pacing_wait_ms


def test_eval_as_of_is_fixed() -> None:

    assert dt.date(2026, 12, 24) == run.EVAL_AS_OF
    assert "as_of" in run.PINNED  # a resume with another as_of is refused
    cfg = run.build_config(
        Settings(),
        run_id="r",
        split="dev",
        dataset_rel="d",
        dataset_sha="x",
        as_of=run.EVAL_AS_OF,
    )
    assert cfg["as_of"] == "2026-12-24"


def test_lookup_ref(law) -> None:
    chunks = law[0]
    assert lookup_ref(Ref(25, "2"), chunks).chunk_id == "d25-k2"
    assert lookup_ref(Ref(106), chunks).chunk_id == "d106"
    whole = lookup_ref(Ref(25), chunks)
    assert whole.citation == "Điều 25" and "06 ngày làm việc" in whole.content
    assert lookup_ref(Ref(25, "9"), chunks) is None and lookup_ref(Ref(999), chunks) is None


def test_resume_may_change_pacing_but_nothing_else() -> None:
    settings = {k: "1" for k in run.SETTINGS_KEYS}
    config = {**{k: "x" for k in run.PINNED}, "settings": settings}
    paced = {**config, "settings": {**settings, "judge_requests_per_minute": "2"}}
    assert run.resume_conflicts(config, paced) == []
    model = {**config, "settings": {**settings, "judge_max_tokens": "2"}}
    assert run.resume_conflicts(config, model) == ["settings.judge_max_tokens"]
    assert run.resume_conflicts(config, {**config, "as_of": "y"}) == ["as_of"]


def test_judge_needs_a_v2_dataset(tmp_path, capsys) -> None:
    path = tmp_path / "qa_v1.jsonl"
    ds.save(path, ITEMS)
    assert run.main(["--split", "dev", "--dataset", str(path)]) == 1
    assert "schema v1" in capsys.readouterr().out


def test_judge_message_carries_the_points(law, tmp_path) -> None:
    seen = []

    class Capture:
        def generate(self, system, messages, *, json_schema=None, max_tokens=1024):
            seen.append(messages[0].content)
            out = {
                "points": [
                    {"index": 1, "status": "covered", "note": "-"},
                    {"index": 2, "status": "missing", "note": "không có"},
                ],
                "extra_claims": [],
                "citation_unsupported": [],
                "references_match": "none",
                "explanation": "-",
            }
            return LLMResponse(json.dumps(out), 10, 5, "judge", "end_turn")

    item = EvalItem(
        "v",
        "Thời gian thử việc tối đa?",
        "direct",
        ["d25-k1"],
        "ref",
        "dev",
        True,
        required_points=["Không quá 180 ngày", "Thử việc một lần"],
        optional_points=["Hai bên thỏa thuận"],
        schema=2,
    )
    runner = _runner(law, tmp_path, FakeLLM())
    runner.judge = Judge(Capture())
    assert runner.run([item]) == "done"
    j = report.load_records(tmp_path / "results.jsonl")[0]["judge"]
    assert "1. Không quá 180 ngày\n2. Thử việc một lần" in seen[0]
    assert "- Hai bên thỏa thuận" in seen[0]
    assert (j["correctness"], j["required_covered"], j["required_total"]) == ("partial", 1, 2)
    # faithfulness is judged against every clause given to the model, the cited ones marked
    rec = report.load_records(tmp_path / "results.jsonl")[0]
    kept = [h["chunk_id"] for h in rec["retrieval"] if h["status"] == "kept"]
    assert len(kept) > 1
    context = seen[0].split("<khoan_dua_cho_he_thong>")[1].split("</khoan_dua_cho_he_thong>")[0]
    assert all(f"[{c}]" in context for c in kept)
    assert context.count("[ĐÃ TRÍCH DẪN]") == len(rec["citations"]) == 1
    assert f"<khoan_duoc_trich_dan>{rec['citations'][0]}</khoan_duoc_trich_dan>" in seen[0]
