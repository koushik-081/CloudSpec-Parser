import time
from collections.abc import Iterator
from typing import TypeVar

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

from cloud_spec_parser.config import Settings, get_settings
from cloud_spec_parser.schemas import TokenUsage

T = TypeVar("T", bound=BaseModel)

# Approximate pricing per 1M tokens for gemini-2.5-flash (observability estimate only)
_INPUT_COST_PER_1M_USD = 0.15
_OUTPUT_COST_PER_1M_USD = 0.60


class MissingAPIKeyError(RuntimeError):
    """Raised when GEMINI_API_KEY is not configured."""


class LLMCallError(RuntimeError):
    """Raised when Gemini fails after all retry attempts."""


def _estimate_cost_usd(prompt_tokens: int, output_tokens: int) -> float:
    input_cost = (prompt_tokens / 1_000_000) * _INPUT_COST_PER_1M_USD
    output_cost = (output_tokens / 1_000_000) * _OUTPUT_COST_PER_1M_USD
    return round(input_cost + output_cost, 6)


def _is_retryable(exc: Exception) -> bool:
    """Retry only transient server/rate-limit/network errors, not bad auth or invalid schemas."""
    if isinstance(exc, genai_errors.APIError):
        return exc.code in {429, 500, 502, 503, 504}
    return isinstance(exc, (TimeoutError, ConnectionError))


class NativeGeminiClient:
    """Thin wrapper around the official google-genai SDK."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        if not self.settings.gemini_api_key.strip():
            raise MissingAPIKeyError(
                "GEMINI_API_KEY is missing. Copy .env.example to .env and add your key."
            )

        self._client = genai.Client(
            api_key=self.settings.gemini_api_key,
            http_options=types.HttpOptions(
                timeout=self.settings.request_timeout_seconds * 1000
            ),
        )

    def generate_structured(
        self,
        *,
        prompt: str,
        system_instruction: str,
        response_model: type[T],
        temperature: float = 0.0,
    ) -> tuple[T, TokenUsage, float]:
        """Call Gemini with strict JSON schema output and exponential-backoff retries."""
        last_error: Exception | None = None

        for attempt in range(1, self.settings.max_retries + 1):
            start = time.perf_counter()
            try:
                response = self._client.models.generate_content(
                    model=self.settings.gemini_model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        temperature=temperature,
                        response_mime_type="application/json",
                        response_schema=response_model,
                    ),
                )
                latency_ms = round((time.perf_counter() - start) * 1000, 2)

                if not response.text:
                    raise LLMCallError("Gemini returned an empty response body.")

                parsed = response_model.model_validate_json(response.text)

                meta = response.usage_metadata
                prompt_tokens = (getattr(meta, "prompt_token_count", 0) or 0) if meta else 0
                output_tokens = (getattr(meta, "candidates_token_count", 0) or 0) if meta else 0
                total_tokens = (
                    (getattr(meta, "total_token_count", 0) or (prompt_tokens + output_tokens))
                    if meta
                    else 0
                )

                usage = TokenUsage(
                    prompt_tokens=prompt_tokens,
                    output_tokens=output_tokens,
                    total_tokens=total_tokens,
                    estimated_cost_usd=_estimate_cost_usd(prompt_tokens, output_tokens),
                )
                return parsed, usage, latency_ms

            except Exception as exc:  # noqa: BLE001
                last_error = exc
                if attempt == self.settings.max_retries or not _is_retryable(exc):
                    break
                backoff_seconds = 2 ** (attempt - 1)
                time.sleep(backoff_seconds)

        raise LLMCallError(
            f"Gemini call failed after {self.settings.max_retries} attempts: {last_error}"
        ) from last_error

    def stream_text(self, *, prompt: str, system_instruction: str) -> Iterator[str]:
        """Stream plain-text chunks from Gemini (used for live CLI/UI status summaries)."""
        stream = self._client.models.generate_content_stream(
            model=self.settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.2,
            ),
        )
        for chunk in stream:
            if chunk.text:
                yield chunk.text