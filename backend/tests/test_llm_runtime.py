"""OpenAI-compatible adapter, schema retry, rate limits, cache and pacing (no network)."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from app.config import Settings
from app.providers import (
    ChatMessage,
    LLMError,
    LLMQuotaExceededError,
    LLMRateLimitError,
    LLMResponse,
    LLMSchemaError,
    get_llm_provider,
)
from app.providers.openai_compatible import OpenAICompatibleLLM
from app.rag.llm_runtime import CachingLLM, PacedLLM
from app.rag.prompt import ANSWER_SCHEMA, SYSTEM_PROMPT

ANSWER = {"answer": "Trả lời.", "citations": ["d1"], "refused": False}
MSGS = [ChatMessage("user", "câu hỏi")]


def ok_body(content: str | None = None, **message: Any) -> dict:
    return {
        "model": "openai/gpt-oss-120b",
        "choices": [
            {
                "finish_reason": "stop",
                "message": {"role": "assistant", "content": content, **message},
            }
        ],
        "usage": {"prompt_tokens": 1500, "completion_tokens": 300},
    }


def make_llm(responses: list[httpx.Response], **kw) -> tuple[OpenAICompatibleLLM, list, list]:
    seen: list[httpx.Request] = []
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return responses[len(seen) - 1]

    llm = OpenAICompatibleLLM(
        base_url="https://api.groq.com/openai/v1/",
        model="openai/gpt-oss-120b",
        api_key="test-key",
        reasoning_effort="medium",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=sleeps.append,
        **kw,
    )
    return llm, seen, sleeps


def test_request_shape_and_parsing() -> None:
    llm, seen, _ = make_llm([httpx.Response(200, json=ok_body(json.dumps(ANSWER)))])
    out = llm.generate("hệ thống", MSGS, json_schema=ANSWER_SCHEMA, max_tokens=4000)
    req = seen[0]
    assert str(req.url) == "https://api.groq.com/openai/v1/chat/completions"
    assert req.headers["authorization"] == "Bearer test-key"
    body = json.loads(req.content)
    assert body["model"] == "openai/gpt-oss-120b"
    assert body["messages"][0] == {"role": "system", "content": "hệ thống"}
    assert body["max_completion_tokens"] == 4000
    assert body["reasoning_effort"] == "medium"
    assert body["response_format"] == {
        "type": "json_schema",
        "json_schema": {"name": "answer", "strict": True, "schema": ANSWER_SCHEMA},
    }
    assert not {"temperature", "top_p"} & set(body)
    assert json.loads(out.text) == ANSWER
    assert (out.input_tokens, out.output_tokens, out.model) == (1500, 300, "openai/gpt-oss-120b")


def test_strict_schema_meets_groq_strict_requirements() -> None:
    # strict mode: every property required, additionalProperties false.
    assert set(ANSWER_SCHEMA["required"]) == set(ANSWER_SCHEMA["properties"])
    assert ANSWER_SCHEMA["additionalProperties"] is False


def test_no_api_key_sends_no_auth_header() -> None:
    seen: list[httpx.Request] = []
    llm = OpenAICompatibleLLM(
        base_url="http://localhost:11434/v1",
        model="gpt-oss:120b",
        api_key=None,
        client=httpx.Client(
            transport=httpx.MockTransport(
                lambda r: seen.append(r) or httpx.Response(200, json=ok_body("{}"))
            )
        ),
    )
    llm.generate("s", MSGS)
    assert "authorization" not in seen[0].headers
    assert "reasoning_effort" not in json.loads(seen[0].content)


def test_429_waits_retry_after_then_succeeds() -> None:
    limited = httpx.Response(
        429, headers={"retry-after": "7"}, json={"error": {"message": "tokens per minute (TPM)"}}
    )
    llm, seen, sleeps = make_llm([limited, httpx.Response(200, json=ok_body("{}"))])
    llm.generate("s", MSGS)
    assert len(seen) == 2 and sleeps == [7.0]


def test_429_retries_are_bounded() -> None:
    limited = httpx.Response(429, headers={"retry-after": "2"}, json={"error": {"message": "TPM"}})
    llm, seen, sleeps = make_llm([limited] * 4, max_retries=3)
    with pytest.raises(LLMRateLimitError):
        llm.generate("s", MSGS)
    assert len(seen) == 4 and sleeps == [2.0, 2.0, 2.0]

    long_wait = httpx.Response(429, headers={"retry-after": "600"}, json={"error": {}})
    llm, seen, sleeps = make_llm([long_wait], max_retry_wait=60)
    with pytest.raises(LLMRateLimitError):
        llm.generate("s", MSGS)
    assert sleeps == []


def test_daily_quota_is_its_own_error_and_not_retried() -> None:
    msg = (
        "Rate limit reached for model `openai/gpt-oss-120b` in organization `org_abc` "
        "service tier `on_demand` on tokens per day (TPD): Limit 200000, Used 199000"
    )
    daily = httpx.Response(429, headers={"retry-after": "30"}, json={"error": {"message": msg}})
    llm, seen, sleeps = make_llm([daily])
    with pytest.raises(LLMQuotaExceededError) as e:
        llm.generate("s", MSGS)
    assert len(seen) == 1 and sleeps == []
    assert "org_abc" not in str(e.value)  # organization id is not leaked
    assert not isinstance(e.value, LLMRateLimitError)


def test_refusal_truncation_and_schema_400() -> None:
    llm, _, _ = make_llm([httpx.Response(200, json=ok_body(None, refusal="I can't help."))])
    assert llm.generate("s", MSGS).stop_reason == "refusal"

    body = ok_body("{")
    body["choices"][0]["finish_reason"] = "length"
    llm, _, _ = make_llm([httpx.Response(200, json=body)])
    with pytest.raises(LLMError, match="truncated"):
        llm.generate("s", MSGS)

    bad = httpx.Response(
        400,
        json={
            "error": {
                "message": "Generated JSON does not match the expected schema. Please adjust."
            }
        },
    )
    llm, _, _ = make_llm([bad])
    with pytest.raises(LLMSchemaError):
        llm.generate("s", MSGS)


def test_factory_reads_settings() -> None:
    s = Settings(
        llm_provider="openai_compatible",
        llm_base_url="https://api.groq.com/openai/v1",
        llm_model="openai/gpt-oss-120b",
        llm_api_key="k",
        llm_effort="low",
    )
    llm = get_llm_provider(s)
    assert isinstance(llm, OpenAICompatibleLLM) and llm.reasoning_effort == "low"
    with pytest.raises(ValueError, match="LLM_BASE_URL"):
        get_llm_provider(Settings(llm_provider="openai_compatible", llm_model="m"))
    assert Settings().llm_provider == "fake"  # no paid provider by default


# --- cache and pacing ------------------------------------------------------------


class CountingLLM:
    def __init__(self, texts: list[str], tokens: int = 1000) -> None:
        self.texts = texts
        self.calls = 0
        self.tokens = tokens
        self.effort = "medium"

    def params(self) -> dict:
        return {"model": "m", "effort": self.effort}

    def generate(self, system, messages, *, json_schema=None, max_tokens=1024) -> LLMResponse:
        self.calls += 1
        text = self.texts[min(self.calls - 1, len(self.texts) - 1)]
        return LLMResponse(text, self.tokens // 2, self.tokens // 2, "m", "end_turn")


def test_cache_keys_on_params_prompt_and_context(tmp_path) -> None:
    inner = CountingLLM([json.dumps(ANSWER)])
    llm = CachingLLM(inner, tmp_path)
    a = llm.generate("s", [ChatMessage("user", "ngữ cảnh A")], json_schema=ANSWER_SCHEMA)
    b = llm.generate("s", [ChatMessage("user", "ngữ cảnh A")], json_schema=ANSWER_SCHEMA)
    assert inner.calls == 1 and not a.cached and b.cached and b.text == a.text
    llm.generate("s", [ChatMessage("user", "ngữ cảnh B")], json_schema=ANSWER_SCHEMA)
    llm.generate("s2", [ChatMessage("user", "ngữ cảnh A")], json_schema=ANSWER_SCHEMA)
    llm.generate("s", [ChatMessage("user", "ngữ cảnh A")], json_schema=ANSWER_SCHEMA, max_tokens=9)
    inner.effort = "high"
    llm.generate("s", [ChatMessage("user", "ngữ cảnh A")], json_schema=ANSWER_SCHEMA)
    assert inner.calls == 5 and (llm.hits, llm.misses) == (1, 5)


def test_cache_does_not_store_invalid_answers(tmp_path) -> None:
    inner = CountingLLM(["not json", json.dumps(ANSWER)])
    llm = CachingLLM(inner, tmp_path, validator=lambda t: t.startswith("{"))
    assert llm.generate("s", MSGS).text == "not json"
    assert llm.generate("s", MSGS).text == json.dumps(ANSWER)  # retried, not cached
    assert llm.generate("s", MSGS).cached and inner.calls == 2


def test_pacing_waits_for_the_token_window() -> None:
    now = [0.0]
    sleeps: list[float] = []

    def sleep(s: float) -> None:
        sleeps.append(s)
        now[0] += s

    inner = CountingLLM([json.dumps(ANSWER)], tokens=6000)
    llm = PacedLLM(inner, tokens_per_minute=8000, clock=lambda: now[0], sleep=sleep)
    llm.generate("s", MSGS)
    assert sleeps == []
    llm.generate("s", MSGS)  # 6000 used + ~3000 estimate > 8000 -> wait for the window
    assert len(sleeps) == 1 and 59 < sleeps[0] < 61
    assert inner.calls == 2


def test_pacing_respects_requests_per_minute() -> None:
    now = [0.0]
    sleeps: list[float] = []
    inner = CountingLLM([json.dumps(ANSWER)], tokens=10)
    llm = PacedLLM(
        inner,
        requests_per_minute=2,
        clock=lambda: now[0],
        sleep=lambda s: (sleeps.append(s), now.__setitem__(0, now[0] + s)),
    )
    for _ in range(3):
        llm.generate("s", MSGS)
    assert len(sleeps) == 1


# --- prompt -----------------------------------------------------------------------


def test_prompt_has_no_examples_from_smoke_questions() -> None:
    p = SYSTEM_PROMPT.lower()
    for phrase in (
        "thử việc",
        "thai sản",
        "báo trước",
        "văn bằng",
        "bằng đại học",
        "lương tối thiểu",
        "thời tiết",
        "điều 25",
        "d25",
        "d139",
        "d35",
        "d17",
        "d91",
    ):
        assert phrase not in p, phrase
    assert "người sử dụng lao động" in p and "không quy định cụ thể" in p
