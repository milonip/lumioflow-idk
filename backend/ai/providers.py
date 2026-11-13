"""Provider implementations. One transport: OpenAI-compatible chat completions."""

import json
import logging
from typing import Any

import httpx

from ai import config

logger = logging.getLogger(__name__)


class AIError(Exception):
    """Raised when the configured AI provider fails or returns unusable output."""


def extract_json(text: str) -> dict[str, Any]:
    """Best-effort JSON extraction from a model completion (handles code fences)."""
    text = text.strip()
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
    # Fall back to the first balanced {...} block.
    start = text.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        data = json.loads(text[start : i + 1])
                        if isinstance(data, dict):
                            return data
                    except json.JSONDecodeError:
                        break
                    break
        start = text.find("{", start + 1)
    raise AIError("Provider returned output that could not be parsed as JSON.")


class OpenAICompatibleProvider:
    """Talks to any OpenAI-compatible /chat/completions endpoint (vLLM, TGI, gateways)."""

    name = "openai_compatible"

    async def complete(self, task: str, system: str, user: str, json_mode: bool = False) -> str:
        model = config.resolved_route(task)
        if not model:
            raise AIError(f"No model configured for task '{task}'.")
        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": config.TEMPERATURE,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        url = f"{(config.BASE_URL or '').rstrip('/')}/chat/completions"
        headers = {"Authorization": f"Bearer {config.API_KEY}"}
        try:
            async with httpx.AsyncClient(timeout=config.TIMEOUT) as client:
                res = await client.post(url, json=payload, headers=headers)
                res.raise_for_status()
                data = res.json()
        except httpx.HTTPStatusError as exc:
            logger.error("AI provider HTTP %s: %s", exc.response.status_code, exc.response.text[:500])
            raise AIError(f"AI provider returned HTTP {exc.response.status_code}.") from exc
        except httpx.HTTPError as exc:
            logger.error("AI provider unreachable: %s", exc)
            raise AIError("AI provider endpoint is unreachable.") from exc
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIError("AI provider returned an unexpected response shape.") from exc

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """BGE-M3 / OpenAI-compatible embeddings endpoint."""
        url = f"{(config.BASE_URL or '').rstrip('/')}/embeddings"
        headers = {"Authorization": f"Bearer {config.API_KEY}"}
        model = config.ROUTES[config.TASK_EMBEDDINGS]
        try:
            async with httpx.AsyncClient(timeout=config.TIMEOUT) as client:
                res = await client.post(url, json={"model": model, "input": texts}, headers=headers)
                res.raise_for_status()
                data = res.json()
            return [item["embedding"] for item in data["data"]]
        except (httpx.HTTPError, KeyError, IndexError, TypeError) as exc:
            logger.error("Embedding request failed: %s", exc)
            raise AIError("Embedding endpoint failed.") from exc


def get_provider() -> OpenAICompatibleProvider | None:
    """The configured provider, or None when running in demo mode."""
    if config.is_configured():
        return OpenAICompatibleProvider()
    return None
