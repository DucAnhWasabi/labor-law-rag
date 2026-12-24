"""Offline, deterministic stub providers for tests and local wiring.

They carry no real retrieval/generation quality and must not be used to produce metrics.
"""

import hashlib
import json
import math
import re
from typing import Any

from app.providers.base import ChatMessage, EmbeddingIdentity, LLMResponse, RerankResult

_WORD_RE = re.compile(r"\w+")
_CHUNK_ID_RE = re.compile(r'id="([^"]+)"')


class FakeEmbedding:
    """Hashed bag-of-words vectors: texts sharing words get a positive cosine."""

    def __init__(self, dim: int) -> None:
        self.dim = dim
        self.identity = EmbeddingIdentity("fake", "hashed-bag-of-words", f"dim{dim}")

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]

    def _one(self, text: str) -> list[float]:
        v = [0.0] * self.dim
        for w in _WORD_RE.findall(text.lower()):
            h = int.from_bytes(hashlib.blake2b(w.encode(), digest_size=8).digest(), "big")
            v[h % self.dim] += 1.0
        norm = math.sqrt(sum(x * x for x in v))
        if norm == 0.0:
            v[0], norm = 1.0, 1.0
        return [x / norm for x in v]


class FakeLLM:
    """Answers with a fixed text, citing the first chunk id found in the prompt."""

    def generate(
        self,
        system: str,
        messages: list[ChatMessage],
        *,
        json_schema: dict[str, Any] | None = None,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        prompt = "\n".join(m.content for m in messages)
        if json_schema is None:
            text = "[fake-llm]"
        elif {"answer", "citations", "refused"} <= set(json_schema.get("properties", {})):
            ids = _CHUNK_ID_RE.findall(prompt)
            text = json.dumps(
                {"answer": "[fake-llm]", "citations": ids[:1], "refused": not ids},
                ensure_ascii=False,
            )
        else:  # any other schema (e.g. the eval judge): a minimal valid instance
            text = json.dumps(_instance(json_schema), ensure_ascii=False)
        return LLMResponse(
            text=text,
            input_tokens=len(_WORD_RE.findall(system + prompt)),
            output_tokens=len(_WORD_RE.findall(text)),
            model="fake",
            stop_reason="end_turn",
        )


def _instance(schema: dict[str, Any]) -> Any:
    """First enum value, true, "[fake-llm]", [] or 0, recursively for objects."""
    if "enum" in schema:
        return schema["enum"][0]
    kind = schema.get("type")
    if kind == "object":
        return {k: _instance(v) for k, v in schema.get("properties", {}).items()}
    return {"boolean": True, "string": "[fake-llm]", "array": [], "integer": 0, "number": 0}.get(
        kind
    )


class FakeReranker:
    def rerank(self, query: str, documents: list[str]) -> list[RerankResult]:
        return [RerankResult(index=i, score=0.0) for i in range(len(documents))]
