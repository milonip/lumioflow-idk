"""OpenAI-compatible transport (vLLM / TGI / gateway serving Qwen, DeepSeek, BGE-M3).
Retries transient failures (timeouts, 429, 5xx) with backoff; returns usage."""

import asyncio
import json
import logging
from typing import Any

import httpx

from ai import config

logger = logging.getLogger(__name__)


class AIError(Exception):
    """Provider failed or returned unusable output."""


class AINotConfigured(AIError):
    pass


class AIRateLimited(AIError):
    pass


def extract_json(text: str) -> dict[str, Any]:
    """Best-effort JSON extraction from a completion (handles code fences / reasoning preamble)."""
    text = text.strip()
    if "</think>" in text:  # DeepSeek-R1 style reasoning block
        text = text.split("</think>", 1)[1].strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        try:
            data = json.loads(text[start : end + 1])
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
    raise AIError("The AI model returned output that could not be parsed.")


class OpenAICompatibleProvider:
    name = "openai_compatible"

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        self._transport = transport  # injectable for tests

    async def _post(self, path: str, payload: dict, task: str) -> dict:
        base_url, api_key = config.endpoint(task)
        url = f"{(base_url or '').rstrip('/')}{path}"
        headers = {"Authorization": f"Bearer {api_key}"}
        last_error = "unknown error"
        for attempt in range(config.MAX_RETRIES + 1):
            try:
                async with httpx.AsyncClient(timeout=config.TIMEOUT, transport=self._transport) as client:
                    res = await client.post(url, json=payload, headers=headers)
                if res.status_code == 429 or res.status_code >= 500:
                    last_error = f"HTTP {res.status_code}"
                elif res.status_code >= 400:
                    raise AIError(f"AI service rejected the request (HTTP {res.status_code}).")
                else:
                    return res.json()
            except httpx.TimeoutException:
                last_error = "timeout"
            except httpx.HTTPError:
                last_error = "unreachable"
            if attempt < config.MAX_RETRIES:
                await asyncio.sleep(0.5 * (2 ** attempt))
        logger.error("AI request to %s failed after retries: %s", path, last_error)
        raise AIError(f"The AI service is temporarily unavailable ({last_error}). Please try again.")

    async def complete(self, task: str, system: str, user: str, json_mode: bool = False) -> tuple[str, dict, str]:
        """Returns (text, usage, model)."""
        model = config.resolved_route(task)
        if not model:
            raise AINotConfigured(config.not_connected_message())
        payload: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": config.TEMPERATURE,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        data = await self._post("/chat/completions", payload, task)
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIError("The AI service returned an unexpected response.") from exc
        return text or "", data.get("usage") or {}, model

    async def embed(self, texts: list[str]) -> list[list[float]]:
        model = config.ROUTES[config.TASK_EMBEDDINGS]
        if not model:
            raise AINotConfigured("Embedding model not configured (AI_MODEL_EMBEDDINGS).")
        data = await self._post("/embeddings", {"model": model, "input": texts}, config.TASK_EMBEDDINGS)
        try:
            return [item["embedding"] for item in data["data"]]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIError("Embedding service returned an unexpected response.") from exc


_transport_override: httpx.AsyncBaseTransport | None = None


def set_test_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    global _transport_override
    _transport_override = transport


def get_provider() -> OpenAICompatibleProvider:
    if not config.is_configured():
        raise AINotConfigured(config.not_connected_message())
    return OpenAICompatibleProvider(_transport_override)
