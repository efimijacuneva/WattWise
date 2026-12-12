"""LLM provider: the VEZILKA LiteLLM gateway (OpenAI-compatible Chat Completions API).

The assistant depends only on the ``LLMProvider`` protocol. Without a configured provider it
answers deterministically. The API key is read from the environment, sent only in the
Authorization header and never logged or returned.
"""

import re
import threading
import time
from typing import Protocol

import httpx

from app.core.config import Settings


class LLMProviderError(Exception):
    """The provider could not produce an answer (network, auth, format, empty output)."""


class LLMProvider(Protocol):
    name: str
    model: str

    def complete(self, system: str, user: str) -> str: ...


# Reasoning models (e.g. Qwen3) may prefix the answer with their chain of thought.
_THINK_BLOCK = re.compile(r"<think>.*?</think>", flags=re.DOTALL | re.IGNORECASE)


def clean_completion(text: str) -> str:
    text = _THINK_BLOCK.sub("", text)
    if "</think>" in text:  # opening tag cut off by the gateway
        text = text.split("</think>", 1)[1]
    return text.strip()


# The VEZILKA gateway serves each model one request at a time and answers a concurrent request
# with HTTP 429 at once (infrastructure rule: keep one request in flight, back off on errors).
# Calls from this process therefore wait for each other, and a 429 is retried after a short
# backoff before the assistant falls back to its deterministic answer.
_GATEWAY_LOCK = threading.Lock()
QUEUE_WAIT_SECONDS = 30.0
RETRY_DELAYS_SECONDS = (2.0, 5.0)


class _RateLimitedError(Exception):
    """HTTP 429 from the gateway: the model is busy."""


class OpenAICompatibleProvider:
    """``POST {base_url}/chat/completions`` with a bearer token, one request at a time."""

    name = "VEZILKA LiteLLM"

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str,
        timeout_seconds: float = 45.0,
        transport: httpx.BaseTransport | None = None,
        queue_wait_seconds: float = QUEUE_WAIT_SECONDS,
        retry_delays: tuple[float, ...] = RETRY_DELAYS_SECONDS,
    ) -> None:
        self._url = f"{base_url.rstrip('/')}/chat/completions"
        self.model = model
        self._api_key = api_key
        self._timeout = timeout_seconds
        self._transport = transport
        self._queue_wait = queue_wait_seconds
        self._retry_delays = retry_delays

    def complete(self, system: str, user: str) -> str:
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self._api_key}"}
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "max_tokens": 900,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if not _GATEWAY_LOCK.acquire(timeout=self._queue_wait):
            raise LLMProviderError("the model was busy with another request")
        try:
            attempts = len(self._retry_delays) + 1
            for attempt in range(attempts):
                try:
                    return self._request(payload, headers)
                except _RateLimitedError:
                    if attempt == attempts - 1:
                        raise LLMProviderError("the model gateway returned HTTP 429") from None
                    time.sleep(self._retry_delays[attempt])
            raise AssertionError("unreachable")
        finally:
            _GATEWAY_LOCK.release()

    def _request(self, payload: dict, headers: dict[str, str]) -> str:
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                response = client.post(self._url, json=payload, headers=headers)
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 429:
                raise _RateLimitedError from exc
            raise LLMProviderError(
                f"the model gateway returned HTTP {exc.response.status_code}"
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMProviderError(
                f"the model gateway could not be reached ({exc.__class__.__name__})"
            ) from exc
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMProviderError("the model gateway returned an unexpected response") from exc
        if not isinstance(content, str):
            raise LLMProviderError("the model returned no text")
        text = clean_completion(content)
        if not text:
            raise LLMProviderError("the model returned an empty answer")
        return text


def build_provider(settings: Settings) -> LLMProvider | None:
    if not settings.llm_configured or settings.litellm_api_key is None:
        return None
    return OpenAICompatibleProvider(
        base_url=settings.litellm_base_url,
        model=(settings.qwen_model or "").strip(),
        api_key=settings.litellm_api_key.get_secret_value().strip(),
        timeout_seconds=settings.llm_timeout_seconds,
    )
