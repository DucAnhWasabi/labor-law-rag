"""Claude via the official Anthropic SDK (LLM_PROVIDER=anthropic).

The SDK is imported lazily so the rest of the app (and the tests) never need it.
"""

from __future__ import annotations

from typing import Any

from app.providers.base import ChatMessage, LLMError, LLMResponse

# Server-side refusal fallback: on a safety decline the API re-runs the request on a
# fallback model chosen by refusal category, inside the same call.
_FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AnthropicLLM:
    def __init__(self, *, api_key: str, model: str, effort: str) -> None:
        import anthropic

        if not model:
            raise ValueError("LLM_MODEL must be set when LLM_PROVIDER=anthropic")
        self._anthropic = anthropic
        self._client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        self.effort = effort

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
        try:
            response = self._client.beta.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                thinking={"type": "adaptive"},
                output_config=output_config,
                betas=[_FALLBACK_BETA],
                fallbacks="default",
            )
        except self._anthropic.APIStatusError as e:
            # Never include request headers (they carry the key); status + message only.
            raise LLMError(f"Anthropic API error {e.status_code}: {e.message}") from None
        except self._anthropic.APIConnectionError:
            raise LLMError("Cannot reach the Anthropic API") from None

        usage = response.usage
        base = dict(
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            model=response.model,
            stop_reason=response.stop_reason or "",
        )
        if response.stop_reason == "refusal":
            return LLMResponse(text="", **base)
        if response.stop_reason == "max_tokens":
            raise LLMError(f"Output truncated at max_tokens={max_tokens}")
        text = "".join(b.text for b in response.content if b.type == "text")
        if not text:
            raise LLMError(f"No text in response (stop_reason={response.stop_reason})")
        return LLMResponse(text=text, **base)
