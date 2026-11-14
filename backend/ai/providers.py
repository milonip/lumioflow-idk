"""OpenAI-compatible transport (vLLM / TGI / gateway serving Qwen, DeepSeek, BGE-M3).
Retries transient failures (timeouts, 429, 5xx) with backoff; returns usage."""

import asyncio
import json
import logging
import uuid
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


class EmergentClaudeProvider:
    """Claude (Sonnet / Haiku) through the Emergent Universal LLM Key. Server-side only.
    The system prompt (Lumio persona + founder context) is sent as a cacheable block so repeated
    calls on the same project can reuse Anthropic's prompt cache where the gateway supports it."""

    name = "emergent"
    _cache_supported = True

    def _chat(self, model: str, system: str, cache: bool):
        from emergentintegrations.llm.chat import LlmChat
        sys_content: Any = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}] if cache else system
        return (LlmChat(api_key=config.EMERGENT_KEY, session_id=f"lumio-{uuid.uuid4()}", system_message=system,
                        initial_messages=[{"role": "system", "content": sys_content}])
                .with_model("anthropic", model)
                .with_params(max_tokens=config.MAX_OUTPUT_TOKENS))

    async def _run(self, model: str, system: str, user: str, cache: bool) -> tuple[str, dict]:
        from emergentintegrations.llm.chat import StreamDone, TextDelta, UserMessage
        parts: list[str] = []
        usage: dict = {}
        async for ev in self._chat(model, system, cache).stream_message(UserMessage(text=user)):
            if isinstance(ev, TextDelta):
                parts.append(ev.content)
            elif isinstance(ev, StreamDone):
                u = ev.usage
                usage = {"prompt_tokens": u.input_tokens, "completion_tokens": u.output_tokens, "total_tokens": u.total_tokens}
                if not parts and ev.content:
                    parts.append(ev.content)
                break
        return "".join(parts), usage

    async def complete(self, task: str, system: str, user: str, json_mode: bool = False) -> tuple[str, dict, str]:
        model = config.resolved_route(task)
        if not model or not config.EMERGENT_KEY:
            raise AINotConfigured(config.not_connected_message())
        if json_mode:
            user += "\n\nReturn ONLY the JSON object — no prose, no code fences."
        last_error = "unknown error"
        for attempt in range(config.MAX_RETRIES + 1):
            cache = EmergentClaudeProvider._cache_supported
            try:
                text, usage = await asyncio.wait_for(self._run(model, system, user, cache), timeout=config.TIMEOUT)
                if not text.strip():
                    raise AIError("The AI model returned an empty response.")
                usage["prompt_cache"] = cache
                return text, usage, model
            except asyncio.TimeoutError:
                last_error = "timeout"
            except AIError:
                raise
            except Exception as exc:  # gateway / provider error — never leak details or keys
                msg = str(exc).lower()
                if cache and ("cache_control" in msg or "400" in msg):
                    EmergentClaudeProvider._cache_supported = False  # gateway rejected cache blocks: plain prompts
                    continue
                if "budget" in msg or "insufficient" in msg or "credit" in msg or "402" in msg:
                    logger.error("Emergent LLM key balance problem: %s", type(exc).__name__)
                    raise AIError("The AI service is unavailable: the workspace's AI credit balance is exhausted. "
                                  "An administrator needs to top up the Universal Key balance.")
                last_error = type(exc).__name__
                logger.warning("Claude call failed (%s), attempt %s", last_error, attempt + 1)
            if attempt < config.MAX_RETRIES:
                await asyncio.sleep(1.0 * (2 ** attempt))
        raise AIError(f"The AI service is temporarily unavailable ({last_error}). Please try again.")

    async def embed(self, texts: list[str]) -> list[list[float]]:
        raise AINotConfigured("Embeddings (BGE-M3) are not deployed yet — Business Brain uses keyword search.")


_transport_override: httpx.AsyncBaseTransport | None = None


def set_test_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    global _transport_override
    _transport_override = transport


def get_provider() -> "OpenAICompatibleProvider | EmergentClaudeProvider":
    if not config.is_configured():
        raise AINotConfigured(config.not_connected_message())
    if config.PROVIDER == "emergent":
        return EmergentClaudeProvider()
    return OpenAICompatibleProvider(_transport_override)
