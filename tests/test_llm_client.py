"""Tests for DeepSeekClient: tier validation, retry behaviour, and response parsing."""

from unittest.mock import MagicMock, patch

import pytest

from eligible.config import Settings
from eligible.llm.client import DeepSeekClient, LLMResponse, Tier


def _settings() -> Settings:
    return Settings(
        deepseek_api_key="test-key",
        deepseek_base_url="https://api.example.com",
    )


def _mock_response(content: str = "hello", model: str = "test-model"):
    """Build a mock that quacks like an OpenAI ChatCompletion."""
    msg = MagicMock()
    msg.content = content
    msg.reasoning_content = None

    choice = MagicMock()
    choice.message = msg

    usage = MagicMock()
    usage.model_dump.return_value = {"prompt_tokens": 10, "completion_tokens": 5}

    resp = MagicMock()
    resp.choices = [choice]
    resp.model = model
    resp.usage = usage
    return resp


def test_thinking_on_flash_raises():
    client = DeepSeekClient(settings=_settings())
    with pytest.raises(ValueError, match="Tier.PRO"):
        client.complete([{"role": "user", "content": "hi"}], thinking=True, tier=Tier.FLASH)


def test_successful_completion():
    client = DeepSeekClient(settings=_settings())
    mock_resp = _mock_response("the answer")
    with patch.object(client._client.chat.completions, "create", return_value=mock_resp):
        result = client.complete([{"role": "user", "content": "hi"}])
    assert isinstance(result, LLMResponse)
    assert result.content == "the answer"
    assert result.model == "test-model"
    assert result.usage["prompt_tokens"] == 10


def test_retries_on_rate_limit():
    from openai import RateLimitError

    client = DeepSeekClient(settings=_settings(), max_retries=2, retry_base_delay=0.01)
    mock_resp = _mock_response("ok")

    call_count = 0

    def side_effect(**kwargs):
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise RateLimitError(
                message="rate limited",
                response=MagicMock(status_code=429, headers={}),
                body=None,
            )
        return mock_resp

    with patch.object(client._client.chat.completions, "create", side_effect=side_effect):
        result = client.complete([{"role": "user", "content": "hi"}])
    assert result.content == "ok"
    assert call_count == 3  # 2 failures + 1 success


def test_exhausted_retries_raises():
    from openai import RateLimitError

    client = DeepSeekClient(settings=_settings(), max_retries=1, retry_base_delay=0.01)

    def always_fail(**kwargs):
        raise RateLimitError(
            message="rate limited",
            response=MagicMock(status_code=429, headers={}),
            body=None,
        )

    with patch.object(client._client.chat.completions, "create", side_effect=always_fail):
        with pytest.raises(RuntimeError, match="failed after 2 attempts"):
            client.complete([{"role": "user", "content": "hi"}])


def test_model_selection_by_tier():
    client = DeepSeekClient(settings=_settings())
    assert client._model_for(Tier.FLASH) == "deepseek-v4-flash"
    assert client._model_for(Tier.PRO) == "deepseek-v4-pro"
