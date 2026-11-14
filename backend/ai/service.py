"""AI service facade used by routers.

- No silent fallback and no demo/template answers: when the provider isn't configured,
  calls raise AINotConfigured (→ HTTP 503 with the missing settings).
- Every inference goes through the central router (config.task_for(feature)), is
  rate-limited, checked against the per-user monthly token cap and the global daily
  budget, and logged to `ai_usage` with tokens + estimated cost per user/feature/model.
- "connected" is reported only after a successful real inference test
  (stored in `ai_health` by POST /api/admin/ai/test).
"""

import contextvars
import logging
import time
from datetime import timedelta

from ai import config, prompts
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

async def status() -> dict:
    if not config.is_configured():
        mode = "not_configured"
    else:
        health = await db.ai_health.find_one({"id": "latest"}) or {}
        same = health.get("models") == {k: config.ROUTES[k] for k in config.ROUTES}
        mode = "connected" if health.get("ok") and same else ("error" if health and same else "configured_unverified")
    health = await db.ai_health.find_one({"id": "latest"}, {"_id": 0}) or {}
    return {
        "provider": config.PROVIDER if config.is_configured() else "none",
        "mode": mode,
        "base_url": None,  # never exposed to the browser
        "models": {k: (config.ROUTES[k] if config.is_configured() else None) for k in ("chat", "analysis", "light", "embeddings")},
        "setup_instructions": "" if mode == "connected" else config.not_connected_message() if not config.is_configured()
        else "Configured but not yet verified — an administrator must run the connection test.",
        "last_test_at": health.get("tested_at"),
        "last_test_results": health.get("results"),
    }


class AIUsageLimit(AIError):
    pass


def _month_start():
    now = utcnow()
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


async def _sum(match: dict, field: str) -> float:
    rows = await db.ai_usage.aggregate([{"$match": match}, {"$group": {"_id": None, "v": {"$sum": f"${field}"}}}]).to_list(1)
    return float(rows[0]["v"]) if rows else 0.0


async def _check_limits(user_id: str | None) -> None:
    if user_id:
        since = utcnow() - timedelta(minutes=1)
        if await db.ai_usage.count_documents({"user_id": user_id, "created_at": {"$gte": since}}) >= config.RATE_LIMIT_PER_MIN:
            raise AIRateLimited("You're sending AI requests too quickly. Please wait a minute and try again.")
        if await _sum({"user_id": user_id, "created_at": {"$gte": _month_start()}}, "total_tokens") >= config.USER_MONTHLY_TOKEN_LIMIT:
            raise AIUsageLimit("You've reached this month's AI usage allowance. It resets on the 1st — contact support@lumioflow.io if you need more.")
    day = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    if await _sum({"created_at": {"$gte": day}}, "est_cost_usd") >= config.DAILY_BUDGET_USD:
        logger.error("AI daily budget reached (%.2f USD)", config.DAILY_BUDGET_USD)
        raise AIUsageLimit("LumioFlow's AI is paused for today to protect spending limits. Please try again tomorrow.")


async def _log_usage(feature: str, task: str, model: str, usage: dict, started: float, ok: bool, error: str = "") -> None:
    pin, pout = int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)
    await db.ai_usage.insert_one({
        "user_id": current_user_id.get(), "feature": feature, "task": task, "model": model, "provider": config.PROVIDER, "ok": ok,
        "error": error[:200], "prompt_tokens": pin, "completion_tokens": pout, "total_tokens": int(usage.get("total_tokens") or pin + pout),
        "est_cost_usd": config.estimate_cost(model, pin, pout), "prompt_cache": bool(usage.get("prompt_cache")),
        "latency_ms": int((time.monotonic() - started) * 1000), "created_at": utcnow(),
    })


async def complete(feature: str, system: str, user: str, json_mode: bool = False) -> str:
    """Single entry point for every AI call: route by feature → tier → model."""
    task = config.task_for(feature)
    provider = get_provider()  # raises AINotConfigured
    await _check_limits(current_user_id.get())
    started = time.monotonic()
    try:
        text, usage, model = await provider.complete(task, system, user, json_mode)
    except AIError as exc:
        await _log_usage(feature, task, config.resolved_route(task) or "", {}, started, False, str(exc))
        raise
    await _log_usage(feature, task, model, usage, started, True)
    return text


async def usage_summary(user_id: str | None = None, days: int = 30) -> dict:
    match: dict = {"created_at": {"$gte": utcnow() - timedelta(days=days)}}
    if user_id:
        match["user_id"] = user_id

    async def group(key: str) -> list[dict]:
        rows = await db.ai_usage.aggregate([{"$match": match}, {"$group": {
            "_id": f"${key}", "calls": {"$sum": 1}, "tokens": {"$sum": "$total_tokens"}, "cost": {"$sum": "$est_cost_usd"},
            "errors": {"$sum": {"$cond": ["$ok", 0, 1]}}}}, {"$sort": {"cost": -1}}, {"$limit": 25}]).to_list(25)
        return [{"key": r["_id"] or "unknown", "calls": r["calls"], "tokens": int(r["tokens"] or 0),
                 "est_cost_usd": round(r["cost"] or 0, 4), "errors": r["errors"]} for r in rows]

    month_tokens = await _sum({**({"user_id": user_id} if user_id else {}), "created_at": {"$gte": _month_start()}}, "total_tokens")
    return {"days": days, "by_feature": await group("feature"), "by_model": await group("model"),
            "by_user": [] if user_id else await group("user_id"), "month_tokens": int(month_tokens),
            "user_monthly_token_limit": config.USER_MONTHLY_TOKEN_LIMIT, "daily_budget_usd": config.DAILY_BUDGET_USD,
            "today_cost_usd": round(await _sum({"created_at": {"$gte": utcnow().replace(hour=0, minute=0, second=0, microsecond=0)}}, "est_cost_usd"), 4)}


async def generate_structured(task: str, inputs: dict) -> tuple[dict, str]:
    """`task` is the feature name (discover/validate/strategy/brand/launch). Returns (content, model)."""
    hint = SCHEMA_HINTS.get(task)
    if hint is None:
        raise AIError(f"Unknown structured task '{task}'.")
    context = inputs.pop("_context", "")
    system = prompts.TASK_PROMPTS[config.TASK_ANALYSIS] + (f"\n\nCONTEXT ABOUT THE BUSINESS:\n{context}" if context else "")
    text = await complete(task, system, f"TASK INPUTS: {inputs}\n\nProduce a JSON document with {hint}", json_mode=True)
    data = extract_json(text)
    data["ai_assisted"] = True
    return data, config.resolved_route(config.task_for(task)) or config.PROVIDER


async def chat_reply(project_name: str, stage: str, description: str, brain_docs: list[dict],
                     recent_messages: list[dict], message: str) -> tuple[str, str]:
    context = prompts.build_context(project_name, stage, description, brain_docs, recent_messages)
    system = prompts.TASK_PROMPTS[config.TASK_CHAT] + ("\n\nBUSINESS CONTEXT:\n" + context if context else "")
    text = await complete("cofounder_chat", system, message)
    if "</think>" in text:
        text = text.split("</think>", 1)[1].strip()
    return text, config.resolved_route(config.task_for("cofounder_chat")) or config.PROVIDER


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
    for task in dict.fromkeys(t for t in (config.TASK_CHAT, config.TASK_ANALYSIS, config.TASK_LIGHT) if config.ROUTES.get(t)):
        started = time.monotonic()
        try:
            text, usage, model = await provider.complete(task, "Reply with the single word OK.", "Connection test.")
            await _log_usage("connection_test", task, model, usage, started, True)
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


__all__ = ["AIError", "AINotConfigured", "AIRateLimited", "AIUsageLimit", "complete", "usage_summary", "status", "generate_structured", "chat_reply", "embed", "run_connection_test"]
