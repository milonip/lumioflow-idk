"""Central AI model router + environment configuration (backend/.env via os.environ).

Every AI feature asks for a *feature* (e.g. "cofounder_chat", "validate"); FEATURE_TASKS maps it to a
task tier, and ROUTES maps each tier to a concrete model for the active provider. Swapping models or
providers is a config change — feature code never names a model.

Provider "emergent" (current): Claude through the Emergent Universal LLM Key.
  AI_PROVIDER=emergent  EMERGENT_LLM_KEY=...
  AI_MODEL_SMART=claude-sonnet-5-5   # strategy, validation, analysis, co-founder conversation
  AI_MODEL_FAST=claude-haiku-5-5     # summaries, extraction, categorisation, light writing

Provider "openai_compatible" (future: self-hosted Qwen / DeepSeek / BGE-M3 — not deployed yet):
  AI_PROVIDER=openai_compatible  AI_BASE_URL=https://ai.your-host/v1  AI_API_KEY=...
  AI_MODEL_CHAT=<Qwen>  AI_MODEL_ANALYSIS=<DeepSeek>  AI_MODEL_LIGHT=<optional>  AI_MODEL_EMBEDDINGS=<bge-m3>
  Optional per-model endpoints: AI_CHAT_BASE_URL / AI_CHAT_API_KEY, AI_ANALYSIS_*, AI_LIGHT_*, AI_EMBEDDINGS_*

Feature routing overrides: AI_ROUTE_<FEATURE>=chat|analysis|light  (e.g. AI_ROUTE_BRAND=analysis)
Safeguards: AI_TIMEOUT=90  AI_MAX_RETRIES=1  AI_RATE_LIMIT_PER_MIN=20
  AI_USER_MONTHLY_TOKEN_LIMIT=1500000   AI_DAILY_BUDGET_USD=25   AI_MAX_OUTPUT_TOKENS=4000
  AI_PRICES_JSON={"model": [usd_per_million_input, usd_per_million_output], ...}  (estimate overrides)
"""

import json
import os

TASK_CHAT = "chat"          # conversation (smart tier on Claude)
TASK_ANALYSIS = "analysis"  # structured reasoning documents (smart tier)
TASK_LIGHT = "light"        # summaries / extraction / categorisation (fast tier)
TASK_EMBEDDINGS = "embeddings"

# The single place that decides which tier each feature uses.
FEATURE_TASKS: dict[str, str] = {
    "cofounder_chat": TASK_CHAT,
    "validate": TASK_ANALYSIS,
    "strategy": TASK_ANALYSIS,
    "discover": TASK_ANALYSIS,
    "financials": TASK_ANALYSIS,
    "brand": TASK_LIGHT,
    "launch": TASK_LIGHT,
    "digest": TASK_LIGHT,
    "summary": TASK_LIGHT,
    "connection_test": TASK_LIGHT,
}


def _get(key: str, default: str | None = None) -> str | None:
    value = os.environ.get(key, default)
    if value is None or value.strip() == "" or value.strip().lower() in {"none", "unset"}:
        return None
    return value.strip()


PROVIDER = (_get("AI_PROVIDER") or ("emergent" if _get("EMERGENT_LLM_KEY") else "")).lower()
EMERGENT_KEY = _get("EMERGENT_LLM_KEY")
BASE_URL = _get("AI_BASE_URL")
API_KEY = _get("AI_API_KEY")
TIMEOUT = float(_get("AI_TIMEOUT", "90") or 90)
TEMPERATURE = float(_get("AI_TEMPERATURE", "0.6") or 0.6)
MAX_RETRIES = int(_get("AI_MAX_RETRIES", "1") or 1)
RATE_LIMIT_PER_MIN = int(_get("AI_RATE_LIMIT_PER_MIN", "20") or 20)
USER_MONTHLY_TOKEN_LIMIT = int(_get("AI_USER_MONTHLY_TOKEN_LIMIT", "1500000") or 1500000)
DAILY_BUDGET_USD = float(_get("AI_DAILY_BUDGET_USD", "25") or 25)
MAX_OUTPUT_TOKENS = int(_get("AI_MAX_OUTPUT_TOKENS", "4000") or 4000)

if PROVIDER == "emergent":
    _smart, _fast = _get("AI_MODEL_SMART", "claude-sonnet-5-5"), _get("AI_MODEL_FAST", "claude-haiku-5-5")
    ROUTES: dict[str, str | None] = {TASK_CHAT: _smart, TASK_ANALYSIS: _smart, TASK_LIGHT: _fast, TASK_EMBEDDINGS: None}
else:
    ROUTES = {
        TASK_CHAT: _get("AI_MODEL_CHAT"),
        TASK_ANALYSIS: _get("AI_MODEL_ANALYSIS"),
        TASK_LIGHT: _get("AI_MODEL_LIGHT") or _get("AI_MODEL_CHAT"),
        TASK_EMBEDDINGS: _get("AI_MODEL_EMBEDDINGS"),
    }

# Estimated USD per 1M tokens (input, output). Estimates only — override with AI_PRICES_JSON.
PRICES: dict[str, tuple[float, float]] = {
    "claude-sonnet-5-5": (3.0, 15.0), "claude-sonnet-5": (3.0, 15.0), "claude-sonnet-4-6": (3.0, 15.0),
    "claude-haiku-5-5": (1.0, 5.0), "claude-haiku-4-5-20251001": (1.0, 5.0),
}
try:
    PRICES.update({k: (float(v[0]), float(v[1])) for k, v in json.loads(_get("AI_PRICES_JSON") or "{}").items()})
except (ValueError, TypeError, IndexError):
    pass


def task_for(feature: str) -> str:
    override = _get(f"AI_ROUTE_{feature.upper()}")
    return override if override in (TASK_CHAT, TASK_ANALYSIS, TASK_LIGHT) else FEATURE_TASKS.get(feature, TASK_ANALYSIS)


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    pin, pout = PRICES.get(model, (0.0, 0.0))
    return round((input_tokens * pin + output_tokens * pout) / 1_000_000, 6)


def endpoint(task: str) -> tuple[str | None, str | None]:
    """(base_url, api_key) for openai_compatible: per-model override, else the shared LumioFlow AI API."""
    return (_get(f"AI_{task.upper()}_BASE_URL") or BASE_URL, _get(f"AI_{task.upper()}_API_KEY") or API_KEY)


def is_demo() -> bool:
    return False  # demo/template AI was removed from all workflows


def missing_config() -> list[str]:
    if PROVIDER == "emergent":
        return [] if EMERGENT_KEY else ["EMERGENT_LLM_KEY"]
    missing = []
    if PROVIDER != "openai_compatible":
        missing.append("AI_PROVIDER (emergent or openai_compatible)")
    for task, label in ((TASK_CHAT, "CHAT"), (TASK_ANALYSIS, "ANALYSIS")):
        url, key = endpoint(task)
        if not url:
            missing.append(f"AI_BASE_URL (or AI_{label}_BASE_URL)")
        if not key:
            missing.append(f"AI_API_KEY (or AI_{label}_API_KEY)")
        if not ROUTES[task]:
            missing.append(f"AI_MODEL_{label}")
    return list(dict.fromkeys(missing))


def is_configured() -> bool:
    return not missing_config()


def resolved_route(task: str) -> str | None:
    return ROUTES.get(task)


def not_connected_message() -> str:
    return ("AI is not connected yet. An administrator must configure the LumioFlow AI service "
            f"(missing: {', '.join(missing_config())}).")
