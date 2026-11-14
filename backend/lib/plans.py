"""Plan catalogue. Seeded into Mongo `plans` once (never overwriting admin edits);
the frontend reads prices only from GET /api/billing/plans.

Entitlements: every paid plan unlocks the full product as it exists today — no
invented quotas or feature tiers. `access_days` for the one-time package is an
admin-editable assumption (see SPEC.md)."""

import os

from lib.db import db

TRIAL_DAYS = 30

DEFAULT_PLANS = [
    {
        "id": "starter", "name": "Starter", "price_inr": 1999, "billing": "monthly", "kind": "recurring",
        "description": "Full access to every LumioFlow module, billed monthly.",
        "razorpay_plan_env": "RAZORPAY_PLAN_STARTER", "access_days": None, "sort": 1, "active": True,
    },
    {
        "id": "pro", "name": "Pro", "price_inr": 3999, "billing": "monthly", "kind": "recurring",
        "description": "Full access to every LumioFlow module, billed monthly.",
        "razorpay_plan_env": "RAZORPAY_PLAN_PRO", "access_days": None, "sort": 2, "active": True,
    },
    {
        "id": "founder_plus", "name": "Founder+", "price_inr": 29999, "billing": "monthly", "kind": "recurring",
        "description": "Full access to every LumioFlow module, billed monthly.",
        "razorpay_plan_env": "RAZORPAY_PLAN_FOUNDER_PLUS", "access_days": None, "sort": 3, "active": True,
    },
    {
        "id": "startup_foundation", "name": "Startup Foundation", "price_inr": 19999, "billing": "one_time",
        "kind": "one_time", "description": "One-time purchase with full access for the included access period.",
        "razorpay_plan_env": None, "access_days": 365, "sort": 4, "active": True,
    },
]

FEATURES = [
    "AI Co-Founder chat", "Discover market research", "Validate & experiment tracker", "Strategy documents",
    "Financial projections", "Brand & Product documents", "Launch planner", "Business Brain knowledge base",
    "Tasks, goals & milestones",
]


async def seed_plans() -> None:
    for plan in DEFAULT_PLANS:
        await db.plans.update_one({"id": plan["id"]}, {"$setOnInsert": plan}, upsert=True)


async def get_plan(plan_id: str) -> dict | None:
    return await db.plans.find_one({"id": plan_id, "active": True}, {"_id": 0})


async def list_plans() -> list[dict]:
    return await db.plans.find({"active": True}, {"_id": 0}).sort("sort", 1).to_list(20)


def razorpay_plan_id(plan: dict, total_paise: int | None = None) -> str | None:
    """Razorpay plan linked for this exact charge amount (Razorpay plan amounts are immutable, and the
    amount includes GST when GST applies). Stored in plans.razorpay_plans {"<paise>": "plan_..."}."""
    if plan.get("kind") != "recurring":
        return None
    amount = str(total_paise if total_paise is not None else plan["price_inr"] * 100)
    return (plan.get("razorpay_plans") or {}).get(amount)
