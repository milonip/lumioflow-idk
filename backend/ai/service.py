"""AI service facade used by routers.

- No silent fallback: when the provider isn't configured, calls raise
  AINotConfigured (→ HTTP 503 with the missing settings). Template output is
  only produced when AI_PROVIDER=demo is set explicitly, and is tagged "demo".
- Every inference is rate-limited per user and logged to `ai_usage`.
- "connected" is reported only after a successful real inference test
  (stored in `ai_health` by POST /api/admin/ai/test).
"""

import contextvars
import logging
import time
from datetime import timedelta

from ai import config, demo_generators, prompts
from ai.providers import AIError, AINotConfigured, AIRateLimited, extract_json, get_provider
from lib.auth import utcnow
from lib.db import db

logger = logging.getLogger(__name__)
current_user_id: contextvars.ContextVar[str | None] = contextvars.ContextVar("current_user_id", default=None)

SCHEMA_HINTS: dict[str, str] = {
    "discover": "keys: market_overview (string), customer_problems [{problem, verify_by}], opportunities [{opportunity, why}], target_customers [{persona, profile, where_to_find}], competitor_landscape {note, research_targets[], compare_on[]}, business_models [{model, consider}], risks_and_limitations [string], open_questions [string].",
    "validate": "keys: core_hypothesis, customer_problem, proposed_solution (strings), evidence_available [string], unverified_assumptions [{assumption, risk_if_wrong, test}], risks [string], suggested_experiments [{name, method, success_criteria}], validation_checklist [string].",
    "strategy": "keys: summary, canvas {key_partners, key_activities, key_resources, value_proposition, customer_relationships, channels, customer_segments, cost_structure, revenue_streams}, revenue_models [{model, when, watch_out}], pricing_strategy {principles[], next_step}, go_to_market [{phase, play}], positioning {for, who, product_name, is_a, that, unlike, we}, acquisition_channels [{channel, best_for, effort}], roadmap {now[], next[], later[]}, swot {strengths[], weaknesses[], opportunities[], threats[]}.",
    "brand": "keys: name_candidates [{name, rationale}], positioning, personality [string], voice {we_sound_like[], we_never[]}, mission, vision, tagline_options [string], messaging [{pillar, message}], target_audience.",
    "launch": "keys: strategy, phases [{phase, window, items[]}], checklist [{id, label, group}], marketing_channels [{channel, tactic}], social_content_ideas [string], email_campaigns [{campaign, angle}], landing_copy {headline, subhead, cta, sections[]}, acquisition_plan [{step, detail}].",
}

DEMO_BUILDERS = {
    "discover": lambda i: demo_generators.discover_report(i.get("query", ""), i.get("industry", "")),
    "validate": lambda i: demo_generators.validate_report(i.get("idea", ""), i.get("customer", ""), i.get("solution", "")),
    "strategy": lambda i: demo_generators.strategy_doc(i.get("project_name", ""), i.get("idea", ""), i.get("stage", ""), i.get("focus", "")),
    "brand": lambda i: demo_generators.brand_kit(i.get("project_name", ""), i.get("notes", "")),
    "launch": lambda i: demo_generators.launch_plan(i.get("project_name", ""), i.get("stage", ""), i.get("goal", ""), i.get("window_weeks", 6)),
}


async def status() -> dict:
    if config.is_demo():
        mode = "demo"
    elif not config.is_configured():
        mode = "not_configured"
    else:
        health = await db.ai_health.find_one({"id": "latest"}) or {}
        same = health.get("models") == {k: config.ROUTES[k] for k in config.ROUTES}
        mode = "connected" if health.get("ok") and same else ("error" if health and same else "configured_unverified")
    health = await db.ai_health.find_one({"id": "latest"}, {"_id": 0}) or {}
    return {
        "provider": "demo" if config.is_demo() else ("openai_compatible" if config.is_configured() else "none"),
        "mode": mode,
        "base_url": None,  # never exposed to the browser
        "models": {k: (config.ROUTES[k] if config.is_configured() else None) for k in ("chat", "analysis", "embeddings")},
        "setup_instructions": "" if mode in ("connected", "demo") else config.not_connected_message() if not config.is_configured()
        else "Configured but not yet verified — an administrator must run the connection test.",
        "last_test_at": health.get("tested_at"),
        "last_test_results": health.get("results"),
    }


async def _check_rate_limit(user_id: str | None) -> None:
    if not user_id:
        return
    since = utcnow() - timedelta(minutes=1)
    count = await db.ai_usage.count_documents({"user_id": user_id, "created_at": {"$gte": since}})
    if count >= config.RATE_LIMIT_PER_MIN:
        raise AIRateLimited("You're sending AI requests too quickly. Please wait a minute and try again.")


async def _log_usage(task: str, model: str, usage: dict, started: float, ok: bool, error: str = "") -> None:
    await db.ai_usage.insert_one({
        "user_id": current_user_id.get(), "task": task, "model": model, "ok": ok, "error": error[:200],
        "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens"),
        "total_tokens": usage.get("total_tokens"), "latency_ms": int((time.monotonic() - started) * 1000),
        "created_at": utcnow(),
    })


async def complete(task: str, system: str, user: str, json_mode: bool = False) -> str:
    provider = get_provider()  # raises AINotConfigured
    await _check_rate_limit(current_user_id.get())
    started = time.monotonic()
    try:
        text, usage, model = await provider.complete(task, system, user, json_mode)
    except AIError as exc:
        await _log_usage(task, config.resolved_route(task) or "", {}, started, False, str(exc))
        raise
    await _log_usage(task, model, usage, started, True)
    return text


async def generate_structured(task: str, inputs: dict) -> tuple[dict, str]:
    """Returns (content, provider_name). Raises AIError subclasses on failure."""
    if config.is_demo():
        return DEMO_BUILDERS[task](inputs), "demo"
    hint = SCHEMA_HINTS.get(task)
    if hint is None:
        raise AIError(f"Unknown structured task '{task}'.")
    context = inputs.pop("_context", "")
    user = f"CONTEXT ABOUT THE BUSINESS:\n{context}\n\nTASK INPUTS: {inputs}\n\nProduce a JSON document with {hint}"
    text = await complete(config.TASK_ANALYSIS, prompts.TASK_PROMPTS[config.TASK_ANALYSIS], user, json_mode=True)
    data = extract_json(text)
    data["ai_assisted"] = True
    return data, config.resolved_route(config.TASK_ANALYSIS) or "openai_compatible"


async def chat_reply(project_name: str, stage: str, description: str, brain_docs: list[dict],
                     recent_messages: list[dict], message: str) -> tuple[str, str]:
    if config.is_demo():
        titles = [d.get("title", "") for d in brain_docs if d.get("title")]
        return demo_generators.chat_reply(project_name, stage, titles, message), "demo"
    context = prompts.build_context(project_name, stage, description, brain_docs, recent_messages)
    system = prompts.TASK_PROMPTS[config.TASK_CHAT] + ("\n\nBUSINESS CONTEXT:\n" + context if context else "")
    text = await complete(config.TASK_CHAT, system, message)
    if "</think>" in text:
        text = text.split("</think>", 1)[1].strip()
    return text, config.resolved_route(config.TASK_CHAT) or "openai_compatible"


def embeddings_enabled() -> bool:
    return config.is_configured() and bool(config.ROUTES[config.TASK_EMBEDDINGS])


async def embed(texts: list[str]) -> list[list[float]] | None:
    """Embeddings or None when not configured / temporarily failing (callers fall back to keyword search, visibly)."""
    if not embeddings_enabled():
        return None
    try:
        return await get_provider().embed(texts)
    except AIError as exc:
        logger.warning("Embedding unavailable: %s", exc)
        return None


async def run_connection_test() -> dict:
    """Real inference against each configured model. Only this can mark AI as connected."""
    results: dict[str, dict] = {}
    if not config.is_configured():
        raise AINotConfigured(config.not_connected_message())
    provider = get_provider()
    for task in (config.TASK_CHAT, config.TASK_ANALYSIS):
        started = time.monotonic()
        try:
            text, usage, model = await provider.complete(task, "Reply with the single word OK.", "Connection test.")
            results[task] = {"ok": bool(text.strip()), "model": model, "latency_ms": int((time.monotonic() - started) * 1000), "sample": text.strip()[:40]}
        except AIError as exc:
            results[task] = {"ok": False, "model": config.resolved_route(task), "error": str(exc)}
    if config.ROUTES[config.TASK_EMBEDDINGS]:
        try:
            vecs = await provider.embed(["connection test"])
            results["embeddings"] = {"ok": bool(vecs and vecs[0]), "model": config.ROUTES["embeddings"], "dims": len(vecs[0]) if vecs else 0}
        except AIError as exc:
            results["embeddings"] = {"ok": False, "model": config.ROUTES["embeddings"], "error": str(exc)}
    ok = all(r["ok"] for k, r in results.items() if k != "embeddings")
    doc = {"id": "latest", "ok": ok, "results": results, "tested_at": utcnow(), "models": {k: config.ROUTES[k] for k in config.ROUTES}}
    await db.ai_health.update_one({"id": "latest"}, {"$set": doc}, upsert=True)
    return {k: v for k, v in doc.items() if k != "models"}


__all__ = ["AIError", "AINotConfigured", "AIRateLimited", "status", "generate_structured", "chat_reply", "embed", "run_connection_test"]
