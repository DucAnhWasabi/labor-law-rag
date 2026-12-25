"""Builds the pipeline from settings (real providers, Postgres retriever)."""

from __future__ import annotations

from app.config import Settings
from app.db import get_engine
from app.law.metadata import load_metadata
from app.providers import get_embedding_provider, get_llm_provider
from app.rag.pipeline import AskPipeline
from app.rag.prompt import system_prompt
from app.rag.retrieval import PgVectorRetriever
from app.rag.verify import Verifier


def build_pipeline(s: Settings) -> AskPipeline:
    llm = get_llm_provider(s)  # first: fails fast on a missing key, before loading models
    embedder = get_embedding_provider(s)
    return AskPipeline(
        embedder=embedder,
        retriever=PgVectorRetriever(get_engine(), embedder.identity),
        llm=llm,
        meta=load_metadata(s.law_raw_dir),
        top_k=s.retrieval_top_k,
        max_tokens=s.llm_max_tokens,
        system_prompt=system_prompt(s.answer_prompt),
        verifier=Verifier(llm, s.verify_max_tokens) if s.answer_verify else None,
    )
