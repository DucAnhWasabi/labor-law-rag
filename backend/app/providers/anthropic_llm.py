"""Claude via the official Anthropic SDK (LLM_PROVIDER=anthropic).

Request shape (checked against the Claude Sonnet 5.6 docs): adaptive thinking,
`output_config.effort`, `output_config.format` = JSON schema; no sampling parameters,
no prefill. No server-side refusal fallback: a safety refusal is returned as is.
The SDK is imported lazily so the rest of the app (and the tests) never need it.
"""

from __future__ import annotations

import logging
from typing import Any

from app.providers.base import ChatMessage, LLMError, LLMRateLimitError, LLMResponse, LLMSchemaError

log = logging.getLogger(__name__)

# Structured outputs can rarely end with this stop reason (schema mismatch); the docs
# advise discarding the response and retrying a limited number of times.
SCHEMA_FAILED = "schema_enforcement_failed"
SCHEMA_RETRIES = 2


class AnthropicLLM:
    def __init__(self, *, api_key: str, model: str, effort: str) -> None:
        import anthropic

        if not model:
            raise ValueError("LLM_MODEL must be set when LLM_PROVIDER=anthropic")
        self._anthropic = anthropic
        self._client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        self.effort = effort

    def params(self) -> dict[str, Any]:
        """Generation parameters that change the output (used as cache key material)."""
        return {"model": self.model, "effort": self.effort, "thinking": "adaptive"}

    def _create(self, **kw: Any) -> Any:
        try:
            return self._client.messages.create(**kw)
        except self._anthropic.RateLimitError as e:
            raise LLMRateLimitError(f"Anthropic rate limit: {e.message}") from None
        except self._anthropic.APIStatusError as e:
            # Never include request headers (they carry the key); status + message only.
            raise LLMError(f"Anthropic API error {e.status_code}: {e.message}") from None
        except self._anthropic.APIConnectionError:
            raise LLMError("Cannot reach the Anthropic API") from None

    def generate(
        self,
        system: str,
        messages: list[ChatMessage],
        *,
        json_schema: dict[str, Any] | None = None,
        max_tokens: int = 1024,
    ) -> LLMResponse:
        output_config: dict[str, Any] = {"effort": self.effort}
        if json_schema is not None:
            output_config["format"] = {"type": "json_schema", "schema": json_schema}
        request = dict(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": m.role, "content": m.content} for m in messages],
            thinking={"type": "adaptive"},
            output_config=output_config,
        )
        input_tokens = output_tokens = 0
        for attempt in range(SCHEMA_RETRIES + 1):
            response = self._create(**request)
            # Tokens of discarded attempts are billed too, so they are counted.
            input_tokens += response.usage.input_tokens
            output_tokens += response.usage.output_tokens
            if response.stop_reason != SCHEMA_FAILED:
                break
            log.warning("structured output %s (attempt %d)", SCHEMA_FAILED, attempt + 1)
        else:
            raise LLMSchemaError(f"{SCHEMA_FAILED} after {SCHEMA_RETRIES + 1} attempts")

        base = dict(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            model=response.model,  # the model the API reports, not the one requested
            stop_reason=response.stop_reason or "",
        )
        if response.stop_reason == "refusal":
            details = getattr(response, "stop_details", None)
            log.warning("model refusal (category=%s)", getattr(details, "category", None))
            return LLMResponse(text="", **base)
        if response.stop_reason == "max_tokens":
            raise LLMError(f"Output truncated at max_tokens={max_tokens}")
        texts = [b.text for b in response.content if b.type == "text"]
        if not texts:
            raise LLMError(f"No text in response (stop_reason={response.stop_reason})")
        # JSON is in the last text block; an earlier one can hold unfinished JSON.
        return LLMResponse(text=texts[-1], **base)
