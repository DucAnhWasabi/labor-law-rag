"""RAG pipeline tests with fake providers (no network, no database)."""

from __future__ import annotations

import datetime as dt
import json
import threading
import time
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import main, metrics
from app.config import Settings
from app.law.chunks import Chunk, build_chunks
from app.law.loader import load_law
from app.law.metadata import LawMetadata
from app.main import create_app
from app.providers import (
    ChatMessage,
    EmbeddingIdentity,
    LLMError,
    LLMQuotaExceededError,
    LLMRateLimitError,
    LLMResponse,
    LLMSchemaError,
    MissingSecretError,
    get_llm_provider,
)
from app.providers.fake import FakeEmbedding, FakeLLM
from app.rag.context import build_context
from app.rag.ingest import Existing, plan_ingest, row_hash
from app.rag.pipeline import AskPipeline
from app.rag.retrieval import EmbeddingMismatchError, InMemoryRetriever, ScoredChunk, StoreStatus

BEFORE_AMENDMENTS = dt.date(2025, 6, 1)
AFTER_AMENDMENTS = dt.date(2026, 12, 24)
AFTER_COVERAGE = dt.date(2027, 3, 1)


@pytest.fixture(scope="module")
def corpus() -> tuple[dict[str, Chunk], LawMetadata]:
    loaded = load_law(Settings().law_raw_dir)
    chunks = build_chunks(loaded.law, loaded.meta)
    return {c.chunk_id: c for c in chunks}, loaded.meta


FAKE_ID = EmbeddingIdentity("fake", "hashed-bag-of-words", "dim16")
OTHER_ID = EmbeddingIdentity("bge-m3", "BAAI/bge-m3", "5617a9f61b028005a4858fdac845db406aefb181")


class StaticRetriever:
    """Returns the given chunk ids in order, as if they were the top-k."""

    def __init__(self, chunks: dict[str, Chunk], ranked_ids: list[str]) -> None:
        self.hits = [
            ScoredChunk(chunk=chunks[cid], score=0.9 - 0.01 * i, rank=i + 1)
            for i, cid in enumerate(ranked_ids)
        ]
        self.store = StoreStatus(FAKE_ID, 674, {FAKE_ID: 674})

    def status(self) -> StoreStatus:
        return self.store

    def search(self, vector: list[float], k: int) -> list[ScoredChunk]:
        if problem := self.store.problem():
            raise EmbeddingMismatchError(problem)
        return self.hits[:k]


class ScriptedLLM:
    """Returns a fixed answer object; records prompts."""

    def __init__(self, answer: dict[str, Any] | None = None, raw: str | None = None) -> None:
        self.raw = raw if raw is not None else json.dumps(answer, ensure_ascii=False)
        self.prompts: list[str] = []

    def generate(self, system, messages, *, json_schema=None, max_tokens=1024) -> LLMResponse:
        self.prompts.append(messages[-1].content)
        return LLMResponse(
            text=self.raw,
            input_tokens=100,
            output_tokens=20,
            model="scripted",
            stop_reason="end_turn",
        )


class CountingEmbedding(FakeEmbedding):
    def __init__(self) -> None:
        super().__init__(dim=16)
        self.calls = 0

    def embed(self, texts):
        self.calls += 1
        return super().embed(texts)


FILLER = ["d25-k2", "d25-k1", "d35-k1", "d36-k1", "d37-k1", "d139-k2", "d139-k3"]


def make(corpus, ranked_ids, llm=None) -> tuple[AskPipeline, Any, CountingEmbedding]:
    chunks, meta = corpus
    llm = llm or ScriptedLLM({"answer": "Trả lời.", "citations": [ranked_ids[0]], "refused": False})
    emb = CountingEmbedding()
    p = AskPipeline(
        embedder=emb, retriever=StaticRetriever(chunks, ranked_ids), llm=llm, meta=meta, top_k=8
    )
    return p, llm, emb


# --- version rules -----------------------------------------------------------------


def test_d139_k1_rank1_before_amendment_refuses(corpus) -> None:
    p, llm, _ = make(corpus, ["d139-k1", *FILLER])
    r = p.ask("Sinh con thứ hai được nghỉ thai sản mấy tháng?", BEFORE_AMENDMENTS)
    assert r.refused and r.refusal_reason == "version_unavailable"
    assert "Khoản 1 Điều 139" in r.answer and "01/07/2026" in r.answer
    assert r.citations == []
    assert llm.prompts == []  # the LLM is not called
    assert r.retrieval[0].status == "refused_amended"


def test_d139_k1_rank1_after_amendment_answers(corpus) -> None:
    p, _, _ = make(corpus, ["d139-k1", *FILLER])
    r = p.ask("Sinh con thứ hai được nghỉ thai sản mấy tháng?", AFTER_AMENDMENTS)
    assert not r.refused and r.refusal_reason is None
    assert [c.chunk_id for c in r.citations] == ["d139-k1"]
    assert r.warnings == []
    assert all(h.status == "kept" for h in r.retrieval)


def test_amended_rank3_refuses_rank4_drops_with_warning(corpus) -> None:
    p, _, _ = make(corpus, ["d25-k2", "d25-k1", "d139-k1", *FILLER[2:]])
    assert p.ask("q", BEFORE_AMENDMENTS).refusal_reason == "version_unavailable"

    p, llm, _ = make(corpus, ["d25-k2", "d25-k1", "d35-k1", "d139-k1", *FILLER[3:]])
    r = p.ask("q", BEFORE_AMENDMENTS)
    assert not r.refused
    assert r.retrieval[3].chunk_id == "d139-k1" and r.retrieval[3].status == "dropped_amended"
    assert any("Khoản 1 Điều 139" in w for w in r.warnings)
    assert 'id="d139-k1"' not in llm.prompts[0]


def test_d154_k8a_added_is_dropped_without_refusal(corpus) -> None:
    ranked = ["d154-k8a", *FILLER]
    llm = ScriptedLLM({"answer": "Trả lời.", "citations": ["d25-k2"], "refused": False})
    p, _, _ = make(corpus, ranked, llm)
    r = p.ask("q", BEFORE_AMENDMENTS)
    assert not r.refused
    assert r.retrieval[0].chunk_id == "d154-k8a" and r.retrieval[0].status == "dropped_added"
    assert 'id="d154-k8a"' not in llm.prompts[0]
    assert r.warnings == []

    # After its effective date it is used normally.
    llm = ScriptedLLM({"answer": "Trả lời.", "citations": ["d154-k8a"], "refused": False})
    p, _, _ = make(corpus, ranked, llm)
    r = p.ask("q", AFTER_AMENDMENTS)
    assert [c.chunk_id for c in r.citations] == ["d154-k8a"]


def test_as_of_after_coverage_warns_about_law_52(corpus) -> None:
    p, _, _ = make(corpus, ["d25-k2", *FILLER[1:]])
    r = p.ask("Thử việc tối đa bao lâu?", AFTER_COVERAGE)
    assert not r.refused
    assert any("Luật 52/2026/QH16" in w for w in r.warnings)
    assert p.ask("q", AFTER_AMENDMENTS).warnings == []


def test_as_of_before_code_refuses_without_retrieval(corpus) -> None:
    p, llm, emb = make(corpus, ["d25-k2", *FILLER[1:]])
    r = p.ask("q", dt.date(2020, 12, 31))
    assert r.refused and r.refusal_reason == "version_unavailable"
    assert emb.calls == 0 and llm.prompts == [] and r.retrieval == []


def test_as_of_defaults_to_today_in_vietnam(corpus, monkeypatch) -> None:
    import app.rag.pipeline as pl

    monkeypatch.setattr(pl, "today_vn", lambda: dt.date(2026, 12, 24))
    p, _, _ = make(corpus, ["d25-k2", *FILLER[1:]])
    assert p.ask("q").as_of == dt.date(2026, 12, 24)


# --- citations -----------------------------------------------------------------------


def test_fabricated_citation_is_removed(corpus) -> None:
    llm = ScriptedLLM(
        {"answer": "Trả lời.", "citations": ["d999-k1", "d25-k2", "d25-k2"], "refused": False}
    )
    p, _, _ = make(corpus, ["d25-k2", *FILLER[1:]], llm)
    r = p.ask("q", AFTER_AMENDMENTS)
    assert not r.refused
    assert [c.chunk_id for c in r.citations] == ["d25-k2"]
    assert r.rejected_citations == ["d999-k1"]


def test_only_fabricated_citations_turn_into_refusal(corpus) -> None:
    # d200-k3 is a real chunk id but was not in the context.
    llm = ScriptedLLM({"answer": "Bịa.", "citations": ["d999-k1", "d200-k3"], "refused": False})
    p, _, _ = make(corpus, ["d25-k2", *FILLER[1:]], llm)
    r = p.ask("q", AFTER_AMENDMENTS)
    assert r.refused and r.refusal_reason == "no_valid_citation"
    assert r.citations == [] and r.rejected_citations == ["d999-k1", "d200-k3"]
    assert "Bịa" not in r.answer


def test_llm_refusal_is_passed_through(corpus) -> None:
    llm = ScriptedLLM({"answer": "Không có căn cứ.", "citations": ["d25-k2"], "refused": True})
    p, _, _ = make(corpus, ["d25-k2", *FILLER[1:]], llm)
    r = p.ask("Thời tiết Hà Nội hôm nay?", AFTER_AMENDMENTS)
    assert r.refused and r.refusal_reason == "insufficient_evidence"
    assert r.answer == "Không có căn cứ." and r.citations == []


def test_citation_fields(corpus) -> None:
    p, _, _ = make(corpus, ["d25-k2", *FILLER[1:]])
    r = p.ask("Thử việc tối đa bao lâu?", AFTER_AMENDMENTS)
    c = r.citations[0]
    assert (c.chunk_id, c.article, c.clause, c.citation) == ("d25-k2", 25, "2", "Khoản 2 Điều 25")
    assert c.article_title == "Thời gian thử việc"
    assert c.intro.startswith("Thời gian thử việc do hai bên thỏa thuận")
    assert c.content.startswith("2. Không quá 60 ngày")
    assert c.source_page.startswith("https://congbao.chinhphu.vn/")
    assert r.llm_usage is not None and r.llm_usage.input_tokens == 100
    assert r.latency_ms.total_ms >= r.latency_ms.llm_ms >= 0


# --- context -------------------------------------------------------------------------


def test_context_groups_clauses_by_article_with_intro_once(corpus) -> None:
    chunks, _ = corpus
    hits = [
        ScoredChunk(chunks["d25-k3"], 0.9, 1),
        ScoredChunk(chunks["d139-k1"], 0.8, 2),
        ScoredChunk(chunks["d25-k1"], 0.7, 3),
        ScoredChunk(chunks["d1"], 0.6, 4),
    ]
    ctx = build_context(hits)
    assert ctx.count('<dieu so="25"') == 1
    assert ctx.count("Thời gian thử việc do hai bên thỏa thuận") == 1
    assert ctx.index('<dieu so="25"') < ctx.index('<dieu so="139"') < ctx.index('<dieu so="1"')
    assert ctx.index('id="d25-k1"') < ctx.index('id="d25-k3"')
    assert 'tieu_de="Điều 25. Thời gian thử việc"' in ctx
    assert 'hieu_luc_tu="01/07/2026"' in ctx
    assert '<noi_dung id="d1" trich_dan="Điều 1"' in ctx
    # Điều 139 has no câu dẫn.
    seg = ctx[ctx.index('<dieu so="139"') :]
    assert seg.split("\n")[1].startswith('<khoan id="d139-k1"')


def test_content_and_embed_text_are_separate(corpus) -> None:
    chunks, _ = corpus
    k2 = chunks["d25-k2"]
    assert k2.content.startswith("2. Không quá 60 ngày")
    assert k2.embed_text == "\n".join([k2.heading, k2.intro, k2.content])
    d1 = chunks["d1"]
    assert d1.intro == "" and d1.embed_text == f"{d1.heading}\n{d1.content}"
    # Very short chunks are kept as they are.
    assert chunks["d107-k5"].content == "5. Chính phủ quy định chi tiết Điều này."
    assert chunks["d200-k3"].content == "3. Tiến hành đình công."


def test_change_types(corpus) -> None:
    chunks, _ = corpus
    changed = {cid: c.change_type for cid, c in chunks.items() if c.change_type}
    assert changed == {
        "d59-k2": "amended",
        "d61-k3": "amended",
        "d139-k1": "amended",
        "d154-k8a": "added",
    }


# --- ingestion / retrieval -----------------------------------------------------------


def test_ingest_plan_is_idempotent(corpus) -> None:
    chunks = list(corpus[0].values())
    first = plan_ingest(chunks, {}, FAKE_ID)
    assert len(first.write) == 676 and len(first.embed) == 674
    import hashlib

    def existing(ident: EmbeddingIdentity) -> dict[str, Existing]:
        return {
            c.chunk_id: Existing(
                row_hash(c),
                hashlib.sha256(c.embed_text.encode()).hexdigest() if c.searchable else None,
                ident if c.searchable else None,
            )
            for c in chunks
        }

    again = plan_ingest(chunks, existing(FAKE_ID), FAKE_ID)
    assert (len(again.write), len(again.embed), again.delete, again.unchanged) == (0, 0, [], 676)

    new_model = plan_ingest(chunks, existing(FAKE_ID), OTHER_ID)
    assert len(new_model.embed) == 674 and len(new_model.write) == 674

    stale = existing(FAKE_ID) | {"d999": Existing("x", None, None)}
    assert plan_ingest(chunks, stale, FAKE_ID).delete == ["d999"]


def test_in_memory_retriever_skips_non_searchable(corpus) -> None:
    chunks = list(corpus[0].values())
    emb = FakeEmbedding(dim=256)
    r = InMemoryRetriever(chunks, emb.embed([c.embed_text for c in chunks]), emb.identity)
    assert r.status().ok and r.status().matching == 674
    hits = r.search(emb.embed(["Điều 219"])[0], 676)
    assert all(h.chunk.article != 219 for h in hits)
    assert [h.rank for h in hits[:3]] == [1, 2, 3]
    assert hits[0].score >= hits[1].score >= hits[2].score


# --- API ---------------------------------------------------------------------------


def test_ask_endpoint(corpus) -> None:
    app = create_app(load_pipeline=False)
    client = TestClient(app)
    assert client.post("/ask", json={"question": "q"}).status_code == 503
    assert client.get("/ready").status_code == 503

    app.state.pipeline, _, _ = make(corpus, ["d25-k2", *FILLER[1:]])
    assert client.get("/ready").json()["status"] == "ready"
    r = client.post("/ask", json={"question": "Thử việc tối đa bao lâu?", "as_of": "2026-12-24"})
    assert r.status_code == 200
    body = r.json()
    assert body["citations"][0]["chunk_id"] == "d25-k2"
    assert set(body["latency_ms"]) == {
        "embed_ms",
        "retrieve_ms",
        "filter_ms",
        "llm_ms",
        "verify_ms",
        "pacing_wait_ms",
        "total_ms",
    }
    assert body["latency_ms"]["pacing_wait_ms"] == 0.0  # /ask never paces
    assert client.post("/ask", json={"question": "  "}).status_code == 422


def test_ready_waits_for_the_first_embedding(corpus, monkeypatch) -> None:
    pipeline, llm, _ = make(corpus, ["d25-k2", *FILLER[1:]])
    started, release, texts = threading.Event(), threading.Event(), []

    class SlowEmbedder:
        dim, identity = pipeline.embedder.dim, pipeline.embedder.identity

        def embed(self, batch):
            texts.extend(batch)
            started.set()
            assert release.wait(10)
            return [[0.0] * self.dim for _ in batch]

    pipeline.embedder = SlowEmbedder()
    monkeypatch.setattr(main, "build_ask_pipeline", lambda settings, budget: pipeline)
    monkeypatch.setattr(metrics.BUDGET, "budget", metrics.BUDGET.budget)  # restored afterwards
    with TestClient(create_app()) as client:
        assert started.wait(10)
        assert client.get("/ready").json()["status"] == "starting"
        assert client.get("/health").status_code == 200
        release.set()
        deadline = time.monotonic() + 10
        while client.get("/ready").status_code != 200 and time.monotonic() < deadline:
            time.sleep(0.01)
        assert client.get("/ready").json()["status"] == "ready"
    assert texts == [main.WARM_UP_TEXT]  # once, fixed
    assert llm.prompts == []  # no LLM call


def test_invalid_llm_output_is_502(corpus) -> None:
    app = create_app(load_pipeline=False)
    app.state.pipeline, _, _ = make(corpus, ["d25-k2", *FILLER[1:]], ScriptedLLM(raw="not json"))
    r = TestClient(app).post("/ask", json={"question": "q", "as_of": "2026-12-24"})
    assert r.status_code == 502


def test_fake_llm_with_pipeline(corpus) -> None:
    p, _, _ = make(corpus, ["d25-k2", *FILLER[1:]], FakeLLM())
    r = p.ask("q", AFTER_AMENDMENTS)
    assert [c.chunk_id for c in r.citations] == ["d25-k1"]  # first clause of first group


# --- Anthropic adapter (no network: the SDK client is replaced) ---------------------


def test_anthropic_provider_requires_key() -> None:
    s = Settings(llm_provider="anthropic", llm_model="claude-opus-5-5", anthropic_api_key=None)
    with pytest.raises(MissingSecretError, match="ANTHROPIC_API_KEY"):
        get_llm_provider(s)


def _anthropic_llm(responses: list[SimpleNamespace]):
    pytest.importorskip("anthropic")
    from app.providers.anthropic_llm import AnthropicLLM

    llm = AnthropicLLM(api_key="test-key", model="claude-sonnet-5-6", effort="medium")
    sent: list[dict[str, Any]] = []

    def create(**kw):
        sent.append(kw)
        return responses[len(sent) - 1]

    llm._client = SimpleNamespace(messages=SimpleNamespace(create=create))
    return llm, sent


def _resp(stop_reason="end_turn", texts=('{"answer":"a","citations":[],"refused":true}',)):
    return SimpleNamespace(
        model="claude-sonnet-5-6-20261201",  # what the API reports
        stop_reason=stop_reason,
        stop_details=None,
        usage=SimpleNamespace(input_tokens=1200, output_tokens=80),
        content=[
            SimpleNamespace(type="thinking", thinking=""),
            *(SimpleNamespace(type="text", text=t) for t in texts),
        ],
    )


def test_anthropic_adapter_request_shape() -> None:
    llm, sent = _anthropic_llm([_resp(texts=('{"answer": "partial', '{"answer":"ok"}'))])
    out = llm.generate("sys", [ChatMessage("user", "hi")], json_schema={"type": "object"})
    req = sent[0]
    assert req["model"] == "claude-sonnet-5-6" and req["system"] == "sys"
    assert req["thinking"] == {"type": "adaptive"}
    assert req["output_config"] == {
        "effort": "medium",
        "format": {"type": "json_schema", "schema": {"type": "object"}},
    }
    # No refusal fallback, no beta, no sampling parameters.
    assert not {"fallbacks", "betas", "temperature", "top_p", "top_k"} & set(req)
    assert out.text == '{"answer":"ok"}'  # last text block
    assert out.model == "claude-sonnet-5-6-20261201"


def test_anthropic_adapter_refusal_and_schema_retry() -> None:
    llm, _ = _anthropic_llm([_resp(stop_reason="refusal", texts=())])
    out = llm.generate("sys", [ChatMessage("user", "hi")], json_schema={"type": "object"})
    assert out.stop_reason == "refusal" and out.text == ""

    llm, sent = _anthropic_llm([_resp(stop_reason="schema_enforcement_failed"), _resp()])
    out = llm.generate("sys", [ChatMessage("user", "hi")], json_schema={"type": "object"})
    assert len(sent) == 2 and out.input_tokens == 2400  # both attempts are counted

    llm, _ = _anthropic_llm([_resp(stop_reason="schema_enforcement_failed")] * 3)
    with pytest.raises(LLMError, match="schema_enforcement_failed"):
        llm.generate("sys", [ChatMessage("user", "hi")], json_schema={"type": "object"})


def test_api_refusal_has_its_own_reason(corpus) -> None:
    class RefusingLLM(ScriptedLLM):
        def generate(self, system, messages, *, json_schema=None, max_tokens=1024):
            return LLMResponse("", 50, 0, "claude-sonnet-5-6-20261201", "refusal")

    p, _, _ = make(corpus, ["d25-k2", *FILLER[1:]], RefusingLLM({}))
    r = p.ask("q", AFTER_AMENDMENTS)
    assert r.refused and r.refusal_reason == "llm_refusal" and r.citations == []
    assert r.llm_usage is not None and r.llm_usage.model == "claude-sonnet-5-6-20261201"


# --- embedding identity latch ------------------------------------------------------


def test_store_status() -> None:
    assert StoreStatus(FAKE_ID, 674, {FAKE_ID: 674}).ok
    assert "empty" in StoreStatus(FAKE_ID, 0, {}).problem()
    left_over = StoreStatus(OTHER_ID, 674, {OTHER_ID: 600, FAKE_ID: 74})
    assert not left_over.ok and "fake:hashed-bag-of-words@dim16 (74)" in left_over.problem()
    partial = StoreStatus(OTHER_ID, 674, {OTHER_ID: 600})
    assert not partial.ok and "74 of 674" in partial.problem()


def test_foreign_vectors_block_ready_and_ask(corpus) -> None:
    app = create_app(load_pipeline=False)
    client = TestClient(app)
    pipeline, llm, _ = make(corpus, ["d25-k2", *FILLER[1:]])
    pipeline.retriever.store = StoreStatus(OTHER_ID, 674, {OTHER_ID: 600, FAKE_ID: 74})
    app.state.pipeline = pipeline

    ready = client.get("/ready")
    assert ready.status_code == 503
    assert ready.json()["foreign_vectors"] == {FAKE_ID.key: 74}

    r = client.post("/ask", json={"question": "q", "as_of": "2026-12-24"})
    assert r.status_code == 503 and r.json()["error"]["code"] == "STORE_MISMATCH"
    assert llm.prompts == []  # nothing searched, nothing generated


# --- schema retry and LLM error mapping ----------------------------------------------


class SequenceLLM(ScriptedLLM):
    """Returns the given raw texts (or raises the given errors) in order."""

    def __init__(self, items: list) -> None:
        super().__init__(raw="")
        self.items = items

    def generate(self, system, messages, *, json_schema=None, max_tokens=1024):
        self.prompts.append(messages[-1].content)
        item = self.items[len(self.prompts) - 1]
        if isinstance(item, Exception):
            raise item
        return LLMResponse(item, 100, 20, "openai/gpt-oss-120b", "end_turn")


GOOD = json.dumps({"answer": "Trả lời.", "citations": ["d25-k2"], "refused": False})


@pytest.mark.parametrize(
    "first", ['{"answer": "x"}', "not json", LLMSchemaError("provider schema 400")]
)
def test_schema_mismatch_is_retried_once(corpus, first) -> None:
    llm = SequenceLLM([first, GOOD])
    p, _, _ = make(corpus, ["d25-k2", *FILLER[1:]], llm)
    r = p.ask("q", AFTER_AMENDMENTS)
    assert len(llm.prompts) == 2 and not r.refused
    assert [c.chunk_id for c in r.citations] == ["d25-k2"]


def test_second_schema_mismatch_is_a_clear_error(corpus) -> None:
    llm = SequenceLLM(['{"answer": 1}', "[]"])
    app = create_app(load_pipeline=False)
    app.state.pipeline, _, _ = make(corpus, ["d25-k2", *FILLER[1:]], llm)
    r = TestClient(app).post("/ask", json={"question": "q", "as_of": "2026-12-24"})
    assert r.status_code == 502 and r.json()["error"]["code"] == "LLM_BAD_OUTPUT"
    assert "sai định dạng" in r.json()["error"]["message"]
    assert len(llm.prompts) == 2


@pytest.mark.parametrize(
    ("error", "status", "phrase"),
    [
        (LLMQuotaExceededError("Daily quota exhausted"), 429, "hạn mức"),
        (LLMRateLimitError("Rate limited"), 503, "giới hạn tốc độ"),
    ],
)
def test_rate_and_quota_errors_are_not_refusals(corpus, error, status, phrase) -> None:
    app = create_app(load_pipeline=False)
    app.state.pipeline, _, _ = make(corpus, ["d25-k2", *FILLER[1:]], SequenceLLM([error]))
    r = TestClient(app).post("/ask", json={"question": "q", "as_of": "2026-12-24"})
    assert r.status_code == status and phrase in r.json()["error"]["message"]
    assert "refused" not in r.json()
