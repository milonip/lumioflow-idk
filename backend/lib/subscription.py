"""Subscription state machine. The backend is the only source of truth: status
is recomputed from stored timestamps on every check, never from client input.

Statuses: trialing | active | expired | payment_pending | cancelled | suspended.
Access is granted only for trialing (before trial_end) and active (before
subscription_end, or open-ended while Razorpay keeps charging)."""

from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException

from lib.auth import _aware, require_user, utcnow
from lib.db import db
from lib.plans import TRIAL_DAYS

ACCESS_STATUSES = {"trialing", "active"}
RENEWAL_GRACE = timedelta(days=3)  # Razorpay retries failed charges for a few days


def new_subscription(user_id: str, created_at: datetime) -> dict:
    start = _aware(created_at)
    return {
        "user_id": user_id,
        "plan_id": "trial",
        "subscription_status": "trialing",
        "trial_start_date": start,
        "trial_end_date": start + timedelta(days=TRIAL_DAYS),
        "subscription_start_date": None,
        "subscription_end_date": None,
        "cancel_at_period_end": False,
        "payment_status": None,
        "payment_provider": None,
        "payment_reference": None,
        "created_at": utcnow(),
        "updated_at": utcnow(),
    }


def compute_status(sub: dict, now: datetime) -> str:
    """Pure function — the lifecycle rules, unit-tested with injected `now`."""
    status = sub.get("subscription_status", "trialing")
    if status == "suspended":
        return status
    if status == "trialing":
        return "trialing" if now < _aware(sub["trial_end_date"]) else "expired"
    if status == "active":
        end = sub.get("subscription_end_date")
        if end is None or now < _aware(end) + RENEWAL_GRACE:
            return "active"
        return "cancelled" if sub.get("cancel_at_period_end") else "expired"
    return status


async def get_subscription(user: dict, now: datetime | None = None) -> dict:
    """Load (or backfill for pre-existing accounts) and persist any status transition."""
    now = now or utcnow()
    sub = await db.subscriptions.find_one({"user_id": user["id"]})
    if not sub:
        sub = new_subscription(user["id"], user["created_at"])
        await db.subscriptions.insert_one(dict(sub))
    computed = compute_status(sub, now)
    if computed != sub["subscription_status"]:
        await db.subscriptions.update_one(
            {"user_id": user["id"]}, {"$set": {"subscription_status": computed, "updated_at": now}}
        )
        await db.subscription_events.insert_one(
            {"user_id": user["id"], "from": sub["subscription_status"], "to": computed, "reason": "lifecycle", "at": now}
        )
        sub["subscription_status"] = computed
    sub.pop("_id", None)
    return sub


def days_left(sub: dict, now: datetime) -> int | None:
    end = sub.get("trial_end_date") if sub["subscription_status"] == "trialing" else sub.get("subscription_end_date")
    if not end:
        return None
    return max(0, (_aware(end) - now).days + (1 if (_aware(end) - now).seconds > 0 else 0))


async def require_subscription(user: dict = Depends(require_user)) -> dict:
    """Router-level dependency on every paid API. 402 = subscription required."""
    if user.get("is_admin"):
        return user
    sub = await get_subscription(user)
    if sub["subscription_status"] not in ACCESS_STATUSES:
        raise HTTPException(
            status_code=402,
            detail={"code": "subscription_required", "status": sub["subscription_status"],
                    "message": "Your free trial has ended. Choose a plan to continue — your data is safe."},
        )
    return user


async def set_status(user_id: str, updates: dict, reason: str) -> None:
    now = datetime.now(timezone.utc)
    prev = await db.subscriptions.find_one({"user_id": user_id})
    await db.subscriptions.update_one({"user_id": user_id}, {"$set": {**updates, "updated_at": now}})
    await db.subscription_events.insert_one(
        {"user_id": user_id, "from": (prev or {}).get("subscription_status"),
         "to": updates.get("subscription_status"), "reason": reason, "at": now}
    )
