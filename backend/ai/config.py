"""Environment-based AI configuration. All values come from backend/.env via os.environ.

Required to enable a real provider:
  AI_PROVIDER=openai_compatible
  AI_BASE_URL=https://your-vllm-or-gateway-host/v1   (OpenAI-compatible base, no trailing slash needed)
  AI_API_KEY=...                                      (Bearer token; "none" is accepted for open servers)
  AI_MODEL_CHAT=qwen2.5-72b-instruct                  (general co-founder conversation)
  AI_MODEL_ANALYSIS=deepseek-r1                       (reasoning / structured business analysis)
  AI_MODEL_EMBEDDINGS=bge-m3                          (optional; semantic retrieval)

Optional:
  AI_TIMEOUT=120        (seconds)
  AI_TEMPERATURE=0.6
"""

import os

TASK_CHAT = "chat"
TASK_ANALYSIS = "analysis"
TASK_EMBEDDINGS = "embeddings"

_KNOWN_TASKS = (TASK_CHAT, TASK_ANALYSIS)


def _get(key: str, default: str | None = None) -> str | None:
    value = os.environ.get(key, default)
    if value is None or value.strip() == "" or value.strip().lower() in {"none", "unset"}:
        return None
    return value.strip()


PROVIDER = (_get("AI_PROVIDER") or "demo").lower()
BASE_URL = _get("AI_BASE_URL")
API_KEY = _get("AI_API_KEY")
TIMEOUT = float(_get("AI_TIMEOUT", "120") or 120)
TEMPERATURE = float(_get("AI_TEMPERATURE", "0.6") or 0.6)

# Task → model routing. Chat falls back to the analysis model if unset (and vice versa).
ROUTES: dict[str, str | None] = {
    TASK_CHAT: _get("AI_MODEL_CHAT"),
    TASK_ANALYSIS: _get("AI_MODEL_ANALYSIS"),
    TASK_EMBEDDINGS: _get("AI_MODEL_EMBEDDINGS"),
}

SETUP_INSTRUCTIONS = (
    "LumioFlow is running in demo mode: AI outputs are template-based from your own inputs, "
    "not model-generated. To connect your own hosted models, set these environment variables "
    "on the backend and restart it: AI_PROVIDER=openai_compatible, AI_BASE_URL (your OpenAI-compatible "
    "endpoint, e.g. a vLLM server at https://your-host/v1), AI_API_KEY, AI_MODEL_CHAT (e.g. a Qwen "
    "instruct model), AI_MODEL_ANALYSIS (e.g. a DeepSeek reasoning model) and optionally "
    "AI_MODEL_EMBEDDINGS (e.g. bge-m3) for semantic retrieval. No application code changes are needed."
)


def is_configured() -> bool:
    """True when a real OpenAI-compatible provider can be reached."""
    if PROVIDER != "openai_compatible" or not BASE_URL or not API_KEY:
        return False
    return bool(ROUTES[TASK_CHAT] or ROUTES[TASK_ANALYSIS])


def resolved_route(task: str) -> str | None:
    """Resolve a task to a concrete model name, falling back across chat/analysis."""
    if ROUTES.get(task):
        return ROUTES[task]
    return ROUTES[TASK_CHAT] or ROUTES[TASK_ANALYSIS]


def status() -> dict:
    configured = is_configured()
    return {
        "provider": "openai_compatible" if configured else "demo",
        "mode": "connected" if configured else "demo",
        "base_url": BASE_URL if configured else None,
        "models": {
            "chat": resolved_route(TASK_CHAT) if configured else None,
            "analysis": resolved_route(TASK_ANALYSIS) if configured else None,
            "embeddings": ROUTES[TASK_EMBEDDINGS] if configured else None,
        },
        "setup_instructions": "" if configured else SETUP_INSTRUCTIONS,
    }
