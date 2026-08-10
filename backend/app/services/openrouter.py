"""The ONE module that talks to OpenRouter.

Every AI call in this project — chat, tool-calling, vision, embeddings — goes through
here. Nothing else in the codebase should import httpx to call an AI provider.

Why: a single choke point means we can log token usage, retry, swap models and control
cost in one place. See CLAUDE.md section 7.
"""
from __future__ import annotations

import logging
import time
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.config import settings

logger = logging.getLogger(__name__)

_HEADERS = {
    "Authorization": f"Bearer {settings.openrouter_api_key}",
    "Content-Type": "application/json",
    # These two are optional; they attribute usage to your app on openrouter.ai
    "HTTP-Referer": settings.openrouter_site_url,
    "X-Title": settings.openrouter_app_name,
}

_TIMEOUT = httpx.Timeout(120.0, connect=10.0)


class OpenRouterError(RuntimeError):
    """Raised when OpenRouter returns a non-2xx response we cannot recover from."""


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=15),
    retry=retry_if_exception_type((httpx.TimeoutException, httpx.ConnectError)),
    reraise=True,
)
async def _post(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    url = f"{settings.openrouter_base_url}{path}"
    started = time.perf_counter()
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        resp = await client.post(url, headers=_HEADERS, json=payload)
    elapsed_ms = int((time.perf_counter() - started) * 1000)

    if resp.status_code >= 400:
        raise OpenRouterError(f"{resp.status_code} from {path}: {resp.text[:500]}")

    data = resp.json()
    data["_latency_ms"] = elapsed_ms
    usage = data.get("usage") or {}
    logger.info(
        "openrouter %s model=%s prompt=%s completion=%s %sms",
        path, payload.get("model"), usage.get("prompt_tokens"),
        usage.get("completion_tokens"), elapsed_ms,
    )
    return data


async def chat_completion(
    messages: list[dict[str, Any]],
    *,
    model: str | None = None,
    tools: list[dict] | None = None,
    tool_choice: str = "auto",
    temperature: float = 0.3,
    max_tokens: int = 1500,
    response_format: dict | None = None,
) -> dict[str, Any]:
    """Standard chat call. Pass `tools` to enable the router (CLAUDE.md RULE 3)."""
    payload: dict[str, Any] = {
        "model": model or settings.chat_model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = tool_choice
    if response_format:
        payload["response_format"] = response_format
    return await _post("/chat/completions", payload)


async def embed(texts: list[str], *, model: str | None = None) -> list[list[float]]:
    """Turn text into vectors using OpenRouter's /embeddings endpoint.

    OpenRouter mirrors the OpenAI embeddings schema, so one API key covers chat,
    vision AND embeddings — no second provider account needed.

    Batches of up to 96 inputs per request keep HTTP overhead (and cost) down.
    """
    if not texts:
        return []

    vectors: list[list[float]] = []
    for i in range(0, len(texts), 96):
        batch = texts[i : i + 96]
        data = await _post(
            "/embeddings",
            {"model": model or settings.embedding_model, "input": batch},
        )
        ordered = sorted(data["data"], key=lambda d: d["index"])
        vectors.extend(item["embedding"] for item in ordered)
    return vectors


def extract_text(response: dict[str, Any]) -> str:
    """Pull the assistant's text out of a chat completion response."""
    choices = response.get("choices") or []
    if not choices:
        return ""
    return (choices[0].get("message") or {}).get("content") or ""


def extract_tool_calls(response: dict[str, Any]) -> list[dict[str, Any]]:
    """Pull requested tool calls out of a chat completion response."""
    choices = response.get("choices") or []
    if not choices:
        return []
    return (choices[0].get("message") or {}).get("tool_calls") or []
