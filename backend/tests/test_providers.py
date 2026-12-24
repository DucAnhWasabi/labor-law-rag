import pytest

from app.config import Settings
from app.providers import (
    ChatMessage,
    EmbeddingProvider,
    LLMProvider,
    RerankerProvider,
    get_embedding_provider,
    get_llm_provider,
    get_reranker_provider,
)


def test_fake_providers_satisfy_interfaces() -> None:
    s = Settings(embedding_dim=8)

    emb = get_embedding_provider(s)
    llm = get_llm_provider(s)
    rr = get_reranker_provider(s)

    assert isinstance(emb, EmbeddingProvider)
    assert isinstance(llm, LLMProvider)
    assert isinstance(rr, RerankerProvider)

    vectors = emb.embed(["a", "b"])
    assert len(vectors) == 2
    assert all(len(v) == 8 for v in vectors)
    out = llm.generate("system", [ChatMessage(role="user", content="xin chào")])
    assert out.text == "[fake-llm]" and out.output_tokens > 0
    assert all(abs(sum(x * x for x in v) - 1.0) < 1e-9 for v in vectors)
    assert emb.embed(["thử việc"]) == emb.embed(["thử việc"])
    assert [r.index for r in rr.rerank("q", ["x", "y", "z"])] == [0, 1, 2]


@pytest.mark.parametrize(
    ("field", "factory"),
    [
        ("embedding_provider", get_embedding_provider),
        ("llm_provider", get_llm_provider),
        ("reranker_provider", get_reranker_provider),
    ],
)
def test_unknown_provider_raises(field: str, factory) -> None:
    s = Settings(**{field: "does-not-exist"})
    with pytest.raises(ValueError, match="Unknown"):
        factory(s)
