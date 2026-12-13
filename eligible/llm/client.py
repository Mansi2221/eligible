"""DeepSeek client.

DeepSeek exposes an OpenAI-compatible API, so we drive it with the ``openai``
SDK pointed at DeepSeek's base URL. Two tiers are exposed:

- ``flash``, cheap, for extraction / formatting / routing.
- ``pro``  , reasoning tier; ``thinking=True`` enables chain-of-thought, which
  we capture (``reasoning_content``) for the audit trail on high-stakes calls.

Model IDs are configured via env so the code doesn't rot as names change.

Transient API failures (rate limits, network blips, server errors) are retried
with exponential back-off so a single 429 or 503 does not crash the pipeline.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from enum import Enum

from openai import APIConnectionError, APITimeoutError, OpenAI, RateLimitError

from eligible.config import Settings, get_settings

logger = logging.getLogger(__name__)

# Defaults for retry behaviour; override via constructor for testing.
DEFAULT_MAX_RETRIES = 3
DEFAULT_RETRY_BASE_DELAY = 1.0  # seconds; doubles each attempt
DEFAULT_TIMEOUT = 120.0  # per-request timeout in seconds


class Tier(str, Enum):
    FLASH = "flash"
    PRO = "pro"


@dataclass
class LLMResponse:
    content: str
    reasoning: str | None  # chain-of-thought when thinking mode is on
    model: str
    usage: dict


# Transient errors worth retrying.
_RETRYABLE = (RateLimitError, APIConnectionError, APITimeoutError)


class DeepSeekClient:
    def __init__(
        self,
        settings: Settings | None = None,
        *,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_base_delay: float = DEFAULT_RETRY_BASE_DELAY,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self._settings = settings or get_settings()
        self._max_retries = max_retries
        self._retry_base_delay = retry_base_delay
        self._client = OpenAI(
            api_key=self._settings.deepseek_api_key,
            base_url=self._settings.deepseek_base_url,
            timeout=timeout,
        )

    def _model_for(self, tier: Tier) -> str:
        return (
            self._settings.deepseek_model_pro
            if tier is Tier.PRO
            else self._settings.deepseek_model_flash
        )

    def complete(
        self,
        messages: list[dict[str, str]],
        *,
        tier: Tier = Tier.FLASH,
        thinking: bool = False,
        temperature: float = 0.0,
        max_tokens: int | None = None,
    ) -> LLMResponse:
        """Single completion with automatic retry on transient failures.

        ``thinking`` should only be enabled on the ``pro`` tier for high-stakes
        reasoning (e.g. eligibility matching), reasoning tokens bill as output,
        so leaving it on for routine extraction is wasteful.
        """
        if thinking and tier is not Tier.PRO:
            raise ValueError(
                "thinking=True requires Tier.PRO — reasoning tokens on the flash "
                "tier are wasteful and may not be supported"
            )
        extra_body = {"thinking": {"type": "enabled"}} if thinking else None

        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                resp = self._client.chat.completions.create(
                    model=self._model_for(tier),
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    extra_body=extra_body,
                )
                choice = resp.choices[0].message
                reasoning = getattr(choice, "reasoning_content", None)
                return LLMResponse(
                    content=choice.content or "",
                    reasoning=reasoning,
                    model=resp.model,
                    usage=resp.usage.model_dump() if resp.usage else {},
                )
            except _RETRYABLE as exc:
                last_exc = exc
                if attempt < self._max_retries:
                    delay = self._retry_base_delay * (2 ** attempt)
                    logger.warning(
                        "LLM request failed (attempt %d/%d): %s — retrying in %.1fs",
                        attempt + 1,
                        self._max_retries + 1,
                        exc,
                        delay,
                    )
                    time.sleep(delay)

        raise RuntimeError(
            f"LLM request failed after {self._max_retries + 1} attempts"
        ) from last_exc
