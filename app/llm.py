from __future__ import annotations

import os
import threading
import time
from collections.abc import Iterator
from typing import Any

import httpx
from openai import OpenAI

from .config import settings

_client: OpenAI | None = None

# Fallback chain used when the primary model is rate-limited or unavailable.
FALLBACK_MODELS = [
    "qwen2.5",
    "nvidia/nemotron-mini-4b-instruct",
    "nvidia/nemotron-nano-12b-v2-vl",
]

# Statuses that mean "transient gateway problem, retry with backoff".
_GATEWAY_ERRORS = {429, 500, 502, 503, 504, 529}
# Statuses that mean "this model is not usable, try the next one".
_MODEL_UNAVAILABLE = {404, 410}

# Global pacing so bursts stay under the gateway's requests-per-minute cap.
_pace_lock = threading.Lock()
_last_call_at = 0.0


def _pace() -> None:
    """Sleep so consecutive LLM calls are at least LLM_MIN_INTERVAL apart."""
    global _last_call_at
    interval = settings.llm_min_interval
    with _pace_lock:
        now = time.monotonic()
        wait = _last_call_at + interval - now
        if wait > 0:
            time.sleep(wait)
        _last_call_at = time.monotonic()


def get_client() -> OpenAI:
    """Return a lazily-created OpenAI-compatible client pointing at the
    configured gateway."""
    global _client
    if _client is None:
        if not settings.api_key or settings.api_key == "your-api-key-here":
            raise RuntimeError(
                "LLM_API_KEY is not set. Copy .env.example to .env and fill it in."
            )
        _client = OpenAI(base_url=settings.base_url, api_key=settings.api_key)
    return _client


def _status_of(exc: BaseException) -> int | None:
    status = getattr(exc, "status_code", None)
    if status is None and isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
    return status


def _retry_after_seconds(exc: BaseException) -> float:
    headers = getattr(exc, "headers", None)
    if headers:
        val = headers.get("retry-after")
        if val:
            try:
                return float(val)
            except (TypeError, ValueError):
                pass
    return 0.0


def _create_with_fallback(model: str, create_kwargs: dict[str, Any]) -> Any:
    """Call the chat completion endpoint, retrying with backoff and falling
    back across models when the gateway throttles or a model is unavailable."""
    chain = [model] + [m for m in FALLBACK_MODELS if m != model]
    last_exc: BaseException | None = None

    for m in chain:
        attempts = 0
        while True:
            attempts += 1
            try:
                _pace()
                client = get_client()
                return client.chat.completions.create(model=m, **create_kwargs)
            except Exception as e:  # noqa: BLE001
                last_exc = e
                status = _status_of(e)
                if status in _MODEL_UNAVAILABLE:
                    break  # model EOL / not provisioned -> try next model
                if status in _GATEWAY_ERRORS or status is None:
                    wait = _retry_after_seconds(e)
                    if not wait:
                        wait = min(2**attempts * 3, 45)
                    time.sleep(wait)
                    if attempts >= 6:
                        break  # throttled hard -> try next model
                    continue
                raise  # hard error (400, 401, 403, ...)
    raise last_exc if last_exc else RuntimeError("LLM call failed")


def _model(override: str | None) -> str:
    return override or settings.model


def chat(
    messages: list[dict[str, str]], *, temperature: float = 0.3, model: str | None = None
) -> str:
    resp = _create_with_fallback(
        _model(model), {"messages": messages, "temperature": temperature}
    )
    return resp.choices[0].message.content or ""


def embed_api(texts: list[str]) -> list[list[float]]:
    """Embed via the gateway's /embeddings endpoint (paced + retried)."""
    client = get_client()
    last_exc: BaseException | None = None
    for attempt in range(1, 6):
        try:
            _pace()
            resp = client.embeddings.create(
                model=settings.embeddings_model, input=texts
            )
            ordered = sorted(resp.data, key=lambda d: d.index)
            return [d.embedding for d in ordered]
        except Exception as e:  # noqa: BLE001
            last_exc = e
            status = _status_of(e)
            if status in _GATEWAY_ERRORS or status is None:
                time.sleep(min(2**attempt * 3, 45))
                continue
            raise
    raise last_exc if last_exc else RuntimeError("Embedding call failed")


def complete(**kwargs: Any) -> Any:
    """Chat completion with auto-retry and model fallback."""
    model = _model(kwargs.pop("model", None))
    return _create_with_fallback(model, {**{"temperature": 0.2}, **kwargs})


def complete_stream(
    messages: list[dict[str, str]],
    *,
    model: str | None = None,
    **kwargs: Any,
) -> Iterator[str]:
    """Stream chat completion text deltas (paced; retried only before any token is
    yielded so the client never receives duplicate text)."""
    m = _model(model)
    attempts = 0
    while True:
        attempts += 1
        started = False
        try:
            _pace()
            client = get_client()
            stream = client.chat.completions.create(
                model=m,
                messages=messages,
                temperature=0.2,
                stream=True,
                **kwargs,
            )
            for chunk in stream:
                started = True
                choices = chunk.choices or []
                if choices:
                    delta = choices[0].delta.content
                    if delta:
                        yield delta
            return
        except Exception as e:  # noqa: BLE001
            status = _status_of(e)
            if started or status in {400, 401, 403, 404, 410}:
                raise  # mid-stream failure or hard error -> do not resend partial text
            if status in _GATEWAY_ERRORS or status is None:
                wait = _retry_after_seconds(e) or min(2**attempts * 3, 45)
                time.sleep(wait)
                if attempts >= 5:
                    raise
                continue
            raise


def json_mode(
    messages: list[dict[str, str]], *, max_tokens: int = 4096, model: str | None = None
) -> str:
    """Ask for valid JSON via response_format, falling back to plain mode if
    the chosen model does not support it."""
    kwargs: dict[str, Any] = {"messages": messages, "temperature": 0}
    try:
        kwargs["response_format"] = {"type": "json_object"}
        resp = _create_with_fallback(_model(model), dict(kwargs))
    except Exception:
        kwargs.pop("response_format", None)
        resp = _create_with_fallback(_model(model), dict(kwargs))
    return resp.choices[0].message.content or ""
