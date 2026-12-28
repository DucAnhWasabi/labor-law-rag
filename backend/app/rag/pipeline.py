"""Question answering: embed -> retrieve -> version rules -> context -> LLM -> citation check."""

from __future__ import annotations

import datetime as dt
import logging
import time
from typing import Any

from pydantic import ValidationError

from app import metrics
from app.law.chunks import Chunk
from app.law.metadata import LawMetadata
from app.providers import (
    ChatMessage,
    EmbeddingProvider,
    LLMProvider,
    LLMResponse,
    LLMSchemaError,
)
from app.rag.context import build_context
from app.rag.output_filter import filter_answer
from app.rag.prompt import ANSWER_SCHEMA, SYSTEM_PROMPT, build_user_message
from app.rag.retrieval import Retriever, ScoredChunk
from app.rag.schemas import (
    AskResponse,
    Citation,
    Latency,
    LLMAnswer,
    LLMUsage,
    RefusalReason,
    RetrievedHit,
)
from app.rag.verify import Verifier
from app.rag.versioning import VersionDecision, apply_version_rules, check_as_of

log = logging.getLogger(__name__)

VN_TZ = dt.timezone(dt.timedelta(hours=7))  # Vietnam has no DST

MSG_NO_CONTEXT = (
    "Không tìm thấy điều khoản nào áp dụng được tại ngày đã chọn để trả lời câu hỏi này."
)
MSG_NO_VALID_CITATION = (
    "Không đủ căn cứ trong Bộ luật Lao động để trả lời câu hỏi này: câu trả lời tạo ra không "
    "dẫn được điều khoản nào trong các trích đoạn đã tìm thấy."
)
MSG_FILTERED = (
    "Câu trả lời tạo ra chỉ gồm địa chỉ hoặc số liên hệ không có trong luật nên đã bị bỏ."
)
MSG_LLM_REFUSAL = "Hệ thống không thể trả lời câu hỏi này."

# Clauses shown with a refusal for lack of grounds.
NEAREST_SHOWN = 3

# Retries after an LLM answer that does not match the schema.
SCHEMA_RETRIES = 1


def today_vn() -> dt.date:
    return dt.datetime.now(VN_TZ).date()


def to_citation(c: Chunk) -> Citation:
    return Citation(
        chunk_id=c.chunk_id,
        citation=c.citation,
        article=c.article,
        clause=c.clause,
        article_title=c.article_title,
        intro=c.intro,
        content=c.content,
        text_effective_from=c.text_effective_from,
        change_type=c.change_type,
        amended_by=list(c.amended_by),
        source_page=c.source_page,
    )


def _ms(t0: float) -> float:
    return round((time.perf_counter() - t0) * 1000, 1)


class AskPipeline:
    def __init__(
        self,
        *,
        embedder: EmbeddingProvider,
        retriever: Retriever,
        llm: LLMProvider,
        meta: LawMetadata,
        top_k: int = 8,
        max_tokens: int = 16000,
        system_prompt: str = SYSTEM_PROMPT,
        verifier: Verifier | None = None,
    ) -> None:
        self.system_prompt = system_prompt
        self.verifier = verifier
        self.embedder = embedder
        self.retriever = retriever
        self.llm = llm
        self.meta = meta
        self.top_k = top_k
        self.max_tokens = max_tokens

    def retrieve(self, question: str, lat: Latency) -> list[ScoredChunk]:
        t = time.perf_counter()
        vector = self.embedder.embed([question])[0]
        lat.embed_ms = _ms(t)
        t = time.perf_counter()
        hits = self.retriever.search(vector, self.top_k)
        lat.retrieve_ms = _ms(t)
        log.info(
            "retrieval top-%d: %s",
            self.top_k,
            ", ".join(f"{h.rank}:{h.chunk.chunk_id}={h.score:.4f}" for h in hits),
        )
        return hits

    def ask(self, question: str, as_of: dt.date | None = None) -> AskResponse:
        t_total = time.perf_counter()
        as_of = as_of or today_vn()
        lat = Latency()

        def respond(**kw) -> AskResponse:
            lat.total_ms = _ms(t_total)
            return AskResponse(question=question, as_of=as_of, latency_ms=lat, **kw)

        def refuse(reason: RefusalReason, message: str, **kw) -> AskResponse:
            return respond(answer=message, refused=True, refusal_reason=reason, **kw)

        early, warnings = check_as_of(as_of, self.meta)
        if early is not None:  # no text exists for that date: skip retrieval entirely
            return refuse(early.reason, early.message, warnings=warnings)  # type: ignore[arg-type]

        hits = self.retrieve(question, lat)
        t = time.perf_counter()
        decision = apply_version_rules(hits, as_of, self.meta)
        trace = _trace(hits, decision)
        if decision.refusal is not None:
            lat.filter_ms = _ms(t)
            return refuse(
                decision.refusal.reason,  # type: ignore[arg-type]
                decision.refusal.message,
                warnings=decision.warnings,
                retrieval=trace,
            )
        if not decision.kept:
            lat.filter_ms = _ms(t)
            return refuse("no_context", MSG_NO_CONTEXT, warnings=decision.warnings, retrieval=trace)
        context = build_context(decision.kept)
        lat.filter_ms = _ms(t)

        t = time.perf_counter()
        try:
            _, out, usage = self._generate(context, question, as_of, lat)
        finally:
            lat.llm_ms = round(_ms(t) - lat.pacing_wait_ms, 1)
        common: dict[str, Any] = dict(warnings=decision.warnings, retrieval=trace, llm_usage=usage)
        if out is None:  # the model's safety layer declined
            return refuse("llm_refusal", MSG_LLM_REFUSAL, **common)

        # Contact details that are not in the law text are dropped (ADR 0020).
        clean = filter_answer(out.answer, context)
        if clean.sentences:
            log.warning("output filter removed sentences: %s", dict(clean.removed))
            common["removed_sentences"] = clean.sentences
            for kind, n in clean.removed.items():
                metrics.FILTERED.labels(kind).inc(n)
            metrics.FILTER_ANSWERS.labels("trimmed" if clean.text else "emptied").inc()
            out = out.model_copy(update={"answer": clean.text or MSG_FILTERED})

        in_context = {h.chunk.chunk_id: h.chunk for h in decision.kept}
        valid: list[str] = []
        rejected: list[str] = []
        for cid in out.citations:
            target = valid if cid in in_context else rejected
            if cid not in target:
                target.append(cid)
        if rejected:
            log.warning("rejected citations not in context: %s", rejected)

        nearest = [to_citation(h.chunk) for h in decision.kept[:NEAREST_SHOWN]]
        if out.refused:
            return refuse(
                "insufficient_evidence",
                out.answer,
                nearest=nearest,
                rejected_citations=rejected,
                **common,
            )
        if not clean.text:
            return refuse(
                "output_filtered",
                MSG_FILTERED,
                nearest=nearest,
                rejected_citations=rejected,
                **common,
            )
        if not valid:
            return refuse(
                "no_valid_citation",
                MSG_NO_VALID_CITATION,
                nearest=nearest,
                rejected_citations=rejected,
                **common,
            )
        if self.verifier is not None:
            t = time.perf_counter()
            v, wait = self.verifier.verify(question, out.answer, valid, context, in_context)
            lat.pacing_wait_ms += wait
            lat.verify_ms = round(_ms(t) - wait, 1)
            vu = LLMUsage(
                model=v.model,
                input_tokens=v.input_tokens,
                output_tokens=v.output_tokens,
                cached=v.cached,
            )
            extra = dict(verification=v.as_dict(), verify_usage=vu, rejected_citations=rejected)
            if v.refused:
                return refuse("not_specified", v.answer, **extra, **common)
            return respond(
                answer=v.answer,
                refused=False,
                citations=[to_citation(in_context[cid]) for cid in v.citations],
                **extra,
                **common,
            )
        return respond(
            answer=out.answer,
            refused=False,
            citations=[to_citation(in_context[cid]) for cid in valid],
            rejected_citations=rejected,
            **common,
        )

    def _generate(
        self, context: str, question: str, as_of: dt.date, lat: Latency
    ) -> tuple[LLMResponse, LLMAnswer | None, LLMUsage]:
        """Calls the LLM and validates the answer with Pydantic.

        A schema mismatch (invalid JSON, wrong fields, or the provider's own schema
        error) is retried once; a second mismatch raises LLMSchemaError. Tokens of
        every attempt are counted, and so is the pacing wait of every attempt (into
        `lat.pacing_wait_ms`). Returns answer None for a safety refusal.
        """
        messages = [ChatMessage(role="user", content=build_user_message(context, question, as_of))]
        usage = LLMUsage(model="", input_tokens=0, output_tokens=0)
        last_error = ""
        for attempt in range(1 + SCHEMA_RETRIES):
            try:
                resp = self.llm.generate(
                    self.system_prompt,
                    messages,
                    json_schema=ANSWER_SCHEMA,
                    max_tokens=self.max_tokens,
                )
            except LLMSchemaError as e:
                lat.pacing_wait_ms += getattr(e, "pacing_wait_ms", 0.0)
                last_error = str(e)
                log.warning("LLM schema error (attempt %d): %s", attempt + 1, last_error)
                continue
            except Exception as e:
                lat.pacing_wait_ms += getattr(e, "pacing_wait_ms", 0.0)
                raise
            lat.pacing_wait_ms += resp.pacing_wait_ms
            usage = LLMUsage(
                model=resp.model,
                input_tokens=usage.input_tokens + resp.input_tokens,
                output_tokens=usage.output_tokens + resp.output_tokens,
                cached=resp.cached,
            )
            if resp.stop_reason == "refusal":
                return resp, None, usage
            try:
                return resp, LLMAnswer.model_validate_json(resp.text), usage
            except ValidationError as e:
                last_error = f"{e.error_count()} validation error(s): {e.errors()[0]['msg']}"
                log.warning(
                    "LLM output fails the answer schema (attempt %d): %s", attempt + 1, last_error
                )
        raise LLMSchemaError(
            f"LLM output did not match the answer schema after {1 + SCHEMA_RETRIES} attempts "
            f"({last_error})"
        )


def _trace(hits: list[ScoredChunk], decision: VersionDecision) -> list[RetrievedHit]:
    return [
        RetrievedHit(
            rank=h.rank,
            chunk_id=h.chunk.chunk_id,
            score=round(h.score, 6),
            status=decision.status.get(h.chunk.chunk_id, "kept"),
            text_effective_from=h.chunk.text_effective_from,
            change_type=h.chunk.change_type,
        )
        for h in hits
    ]
