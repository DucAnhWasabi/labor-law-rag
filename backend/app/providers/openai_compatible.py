"""OpenAI-compatible Chat Completions over plain HTTP (LLM_PROVIDER=openai_compatible).

Works with Groq (LLM_BASE_URL=https://api.groq.com/openai/v1) and Ollama
(LLM_BASE_URL=http://localhost:11434/v1). Request shape follows the Groq docs for
openai/gpt-oss-120b:
- structured output: response_format = json_schema with `strict: true` (constrained
  decoding; every property required, additionalProperties false);
- `reasoning_effort` (low | medium | high) when LLM_EFFORT is set;
- `max_completion_tokens`.

429 handling: wait `retry-after` seconds (exponential backoff if absent), at most
`max_retries` times and never longer than `max_retry_wait` per wait. A daily quota
(requests/tokens per day) raises LLMQuotaExceededError at once: it is not a refusal
and retrying within the request makes no sense.
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from typing import Any

import httpx

from app.providers.base import (
    ChatMessage,
    LLMError,
    LLMQuotaExceededError,
    LLMRateLimitError,
    LLMResponse,
    LLMSchemaError,
)

log = logging.getLogger(__name__)

_DAILY_RE = re.compile(r"per day|\b(TPD|RPD)\b", re.IGNORECASE)
# Error messages can name the organization; keep it out of logs and API responses.
_ORG_RE = re.compile(r"\s*in organization `[^`]*`")
_SCHEMA_400_RE = re.compile(r"does not match the expected schema", re.IGNORECASE)


def _error_message(r: httpx.Response) -> str:
    try:
        msg = r.json().get("error", {}).get("message") or r.text
    except ValueError:
        msg = r.text
    return _ORG_RE.sub("", str(msg))[:500]


def _retry_after(r: httpx.Response) -> float | None:
    value = r.headers.get("retry-after")
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None


class OpenAICompatibleLLM:
    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str | None,
        reasoning_effort: str | None = None,
        strict: bool = True,
        timeout: float = 120.0,
        max_retries: int = 3,
        max_retry_wait: float = 60.0,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not base_url:
            raise ValueError("LLM_BASE_URL must be set when LLM_PROVIDER=openai_compatible")
        if not model:
            raise ValueError("LLM_MODEL must be set when LLM_PROVIDER=openai_compatible")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.reasoning_effort = reasoning_effort or None
        self.strict = strict
        self.max_retries = max_retries
        self.max_retry_wait = max_retry_wait
        self._sleep = sleep
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = client or httpx.Client(timeout=timeout)
        self._headers = headers

    def params(self) -> dict[str, Any]:
        """Generation parameters that change the output (used as cache key material)."""
        return {
            "base_url": self.base_url,
            "model": self.model,
            "reasoning_effort": self.reasoning_effort,
            "strict": self.strict,
        }

    def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/chat/completions"
        for attempt in range(self.max_retries + 1):
            try:
                r = self._client.post(url, json=body, headers=self._headers)
            except httpx.HTTPError as e:
                raise LLMError(f"Cannot reach the LLM endpoint: {type(e).__name__}") from None
            if r.status_code == 200:
                return r.json()
            msg = _error_message(r)
            if r.status_code == 429:
                if _DAILY_RE.search(msg) or r.headers.get("x-ratelimit-remaining-requests") == "0":
                    raise LLMQuotaExceededError(f"Daily quota exhausted: {msg}")
                wait = _retry_after(r)
                wait = wait if wait is not None else float(2**attempt)
                if attempt == self.max_retries or wait > self.max_retry_wait:
                    raise LLMRateLimitError(
                        f"Rate limited after {attempt + 1} attempt(s) (retry-after={wait}s): {msg}"
                    )
                log.warning("429 from LLM, waiting %.1fs (attempt %d)", wait, attempt + 1)
                self._sleep(wait)
                continue
            if r.status_code == 400 and _SCHEMA_400_RE.search(msg):
                raise LLMSchemaError(f"LLM output does not match the schema: {msg}")
            raise LLMError(f"LLM endpoint error {r.status_code}: {msg}")
        raise AssertionError("unreachable")

    def generate(
        self,
        system: str,
        messages: list[ChatMessage],
        *,
        json_schema: dict[str, Any] | None = None,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}]
            + [{"role": m.role, "content": m.content} for m in messages],
            "max_completion_tokens": max_tokens,
        }
        if self.reasoning_effort:
            body["reasoning_effort"] = self.reasoning_effort
        if json_schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "answer", "strict": self.strict, "schema": json_schema},
            }
        data = self._post(body)
        try:
            choice = data["choices"][0]
            message = choice["message"]
        except (KeyError, IndexError, TypeError):
            raise LLMError("Malformed response: no choices[0].message") from None
        usage = data.get("usage") or {}
        base = dict(
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
            model=str(data.get("model") or self.model),  # model id the API reports
        )
        if message.get("refusal"):
            return LLMResponse(text="", stop_reason="refusal", **base)
        finish = choice.get("finish_reason") or ""
        if finish == "length":
            raise LLMError(f"Output truncated at max_completion_tokens={max_tokens}")
        text = message.get("content") or ""
        if not text:
            raise LLMError(f"No content in response (finish_reason={finish})")
        return LLMResponse(text=text, stop_reason="end_turn", **base)
