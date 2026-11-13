"""Environment-based AI configuration (backend/.env via os.environ).

  AI_PROVIDER=openai_compatible     # or "demo" for explicitly-labelled local development only
  AI_BASE_URL=https://ai.your-host/v1
  AI_API_KEY=...
  AI_MODEL_CHAT=<Qwen model id>          # conversation, writing, summaries
  AI_MODEL_ANALYSIS=<DeepSeek model id>  # reasoning, strategy, structured analysis
  AI_MODEL_EMBEDDINGS=<bge-m3 id>        # optional: Business Brain semantic retrieval
  AI_TIMEOUT=120  AI_TEMPERATURE=0.6  AI_MAX_RETRIES=2  AI_RATE_LIMIT_PER_MIN=20
"""

import os

TASK_CHAT = "chat"
TASK_ANALYSIS = "analysis"
TASK_EMBEDDINGS = "embeddings"


def _get(key: str, default: str | None = None) -> str | None:
    value = os.environ.get(key, default)
    if value is None or value.strip() == "" or value.strip().lower() in {"none", "unset"}:
        return None
    return value.strip()


PROVIDER = (_get("AI_PROVIDER") or "").lower()
BASE_URL = _get("AI_BASE_URL")
API_KEY = _get("AI_API_KEY")
TIMEOUT = float(_get("AI_TIMEOUT", "120") or 120)
TEMPERATURE = float(_get("AI_TEMPERATURE", "0.6") or 0.6)
MAX_RETRIES = int(_get("AI_MAX_RETRIES", "2") or 2)
RATE_LIMIT_PER_MIN = int(_get("AI_RATE_LIMIT_PER_MIN", "20") or 20)

ROUTES: dict[str, str | None] = {
    TASK_CHAT: _get("AI_MODEL_CHAT"),
    TASK_ANALYSIS: _get("AI_MODEL_ANALYSIS"),
    TASK_EMBEDDINGS: _get("AI_MODEL_EMBEDDINGS"),
}


def is_demo() -> bool:
    return PROVIDER == "demo"


def missing_config() -> list[str]:
    missing = []
    if PROVIDER != "openai_compatible":
        missing.append("AI_PROVIDER=openai_compatible")
    if not BASE_URL:
        missing.append("AI_BASE_URL")
    if not API_KEY:
        missing.append("AI_API_KEY")
    if not ROUTES[TASK_CHAT]:
        missing.append("AI_MODEL_CHAT")
    if not ROUTES[TASK_ANALYSIS]:
        missing.append("AI_MODEL_ANALYSIS")
    return missing


def is_configured() -> bool:
    return not missing_config()


def resolved_route(task: str) -> str | None:
    return ROUTES.get(task)


def not_connected_message() -> str:
    return ("AI is not connected yet. An administrator must configure the LumioFlow AI service "
            f"(missing: {', '.join(missing_config())}).")
