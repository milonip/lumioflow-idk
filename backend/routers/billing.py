"""Billing: plans, status, checkout, server-side verification, webhooks.

Activation happens ONLY in `_activate()`, reached from (a) a verified checkout
signature + provider-confirmed payment, or (b) an HMAC-verified webhook. It is
idempotent on razorpay_payment_id (unique index), so duplicate callbacks or
webhooks can never extend access twice."""

import logging
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pymongo.errors import DuplicateKeyError

from lib import payments
from lib.auth import require_user, utcnow
from lib.db import db
from lib.email import send_email
from lib.plans import FEATURES, get_plan, list_plans, razorpay_plan_id
from lib.subscription import ACCESS_STATUSES, days_left, get_subscription, set_status
from models.billing import (
    BillingStatusOut, CheckoutIn, CheckoutOut, FailedIn, PaymentOut, PlanOut, VerifyIn,
)

router = APIRouter(prefix="/billing", tags=["billing"])
logger = logging.getLogger(__name__)


def _plan_out(plan: dict) -> PlanOut:
    return PlanOut(**plan, features=FEATURES, purchasable=payments.is_configured() and (
        plan["kind"] == "one_time" or bool(razorpay_plan_id(plan))))


@router.get("/plans", response_model=list[PlanOut])
async def plans():
    return [_plan_out(p) for p in await list_plans()]


@router.get("/status", response_model=BillingStatusOut)
async def status(user: dict = Depends(require_user)):
    now = utcnow()
    sub = await get_subscription(user, now)
    history = await db.payments.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1).to_list(50)
    return BillingStatusOut(
        **sub,
        has_access=user.get("is_admin", False) or sub["subscription_status"] in ACCESS_STATUSES,
        days_left=days_left(sub, now),
        payments_configured=payments.is_configured(),
        razorpay_key_id=payments.key_id(),
        payments=[PaymentOut(**p) for p in history],
    )


@router.post("/checkout", response_model=CheckoutOut)
async def checkout(input: CheckoutIn, user: dict = Depends(require_user)):
    plan = await get_plan(input.plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Unknown plan")
    if not payments.is_configured():
        raise HTTPException(status_code=503, detail="Payments are not configured yet. Please contact support.")
    notes = {"user_id": user["id"], "plan_id": plan["id"]}
    try:
        if plan["kind"] == "recurring":
            rp_plan = razorpay_plan_id(plan)
            if not rp_plan:
                raise HTTPException(status_code=503, detail=f"{plan['name']} is not yet linked to a Razorpay plan.")
            remote = await payments.create_subscription(rp_plan, notes)
            ref = {"razorpay_subscription_id": remote["id"]}
        else:
            remote = await payments.create_order(plan["price_inr"] * 100, f"lf_{uuid.uuid4().hex[:20]}", notes)
            ref = {"razorpay_order_id": remote["id"]}
    except payments.PaymentProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    now = utcnow()
    await db.payments.insert_one({
        "id": str(uuid.uuid4()), "user_id": user["id"], "plan_id": plan["id"], "amount_inr": plan["price_inr"],
        "kind": plan["kind"], "status": "created", "provider": "razorpay", "razorpay_payment_id": None,
        **ref, "created_at": now, "updated_at": now,
    })
    sub = await get_subscription(user)
    if sub["subscription_status"] not in ACCESS_STATUSES:
        await set_status(user["id"], {"subscription_status": "payment_pending", "payment_status": "pending"}, "checkout")
    return CheckoutOut(key_id=payments.key_id() or "", plan_id=plan["id"], amount_paise=plan["price_inr"] * 100,
                       order_id=ref.get("razorpay_order_id"), subscription_id=ref.get("razorpay_subscription_id"),
                       name=user["name"], email=user["email"])


async def _activate(user_id: str, plan_id: str, payment_id: str, match: dict, period_end: datetime | None, source: str) -> bool:
    """Idempotent activation. Returns False if this payment was already processed."""
    plan = await db.plans.find_one({"id": plan_id})
    if not plan:
        return False
    now = utcnow()
    try:
        await db.processed_payments.insert_one({"razorpay_payment_id": payment_id, "user_id": user_id, "at": now, "source": source})
    except DuplicateKeyError:
        return False
    await db.payments.update_one(match, {"$set": {"status": "paid", "razorpay_payment_id": payment_id, "updated_at": now}})
    if plan["kind"] == "one_time":
        sub = await db.subscriptions.find_one({"user_id": user_id}) or {}
        base = max(now, (sub.get("subscription_end_date") or now).replace(tzinfo=timezone.utc)) if sub.get("subscription_status") == "active" else now
        period_end = base + timedelta(days=int(plan.get("access_days") or 365))
    await set_status(user_id, {
        "subscription_status": "active", "plan_id": plan_id, "subscription_start_date": now,
        "subscription_end_date": period_end, "payment_status": "paid", "payment_provider": "razorpay",
        "payment_reference": payment_id, "cancel_at_period_end": False,
    }, f"payment:{source}")
    user = await db.users.find_one({"id": user_id})
    if user:
        await send_email(user, "payment_success", f"pay_ok:{payment_id}", plan=plan["name"], reference=payment_id)
        await send_email(user, "subscription_activated", f"sub_act:{payment_id}", plan=plan["name"])
    return True


@router.post("/verify", response_model=BillingStatusOut)
async def verify(input: VerifyIn, user: dict = Depends(require_user)):
    """Checkout callback. The browser's word is never trusted: we check the HMAC,
    match our own pending record for THIS user, then confirm with Razorpay."""
    if input.razorpay_subscription_id:
        match = {"user_id": user["id"], "razorpay_subscription_id": input.razorpay_subscription_id}
        ok = payments.verify_subscription_signature(input.razorpay_payment_id, input.razorpay_subscription_id, input.razorpay_signature)
    elif input.razorpay_order_id:
        match = {"user_id": user["id"], "razorpay_order_id": input.razorpay_order_id}
        ok = payments.verify_order_signature(input.razorpay_order_id, input.razorpay_payment_id, input.razorpay_signature)
    else:
        raise HTTPException(status_code=400, detail="Missing order or subscription reference")
    record = await db.payments.find_one(match)
    if not ok or not record:
        raise HTTPException(status_code=400, detail="Payment verification failed")
    try:
        remote = await payments.fetch_payment(input.razorpay_payment_id)
    except (payments.PaymentProviderError, payments.PaymentsNotConfigured):
        raise HTTPException(status_code=502, detail="Could not confirm payment with the provider. Access will activate once confirmed.")
    if remote.get("status") not in ("captured", "authorized"):
        await db.payments.update_one(match, {"$set": {"status": "failed", "updated_at": utcnow()}})
        raise HTTPException(status_code=402, detail="Payment was not completed")
    period_end = utcnow() + timedelta(days=31) if record["kind"] == "recurring" else None
    await _activate(user["id"], record["plan_id"], input.razorpay_payment_id, match, period_end, "checkout")
    return await status(user)


@router.post("/failed", response_model=BillingStatusOut)
async def report_failed(input: FailedIn, user: dict = Depends(require_user)):
    """Checkout modal reported payment.failed. Only marks THIS user's own still-open record as
    failed (never grants anything); the HMAC-verified webhook remains the source of truth."""
    ref = {"razorpay_order_id": input.razorpay_order_id} if input.razorpay_order_id else {"razorpay_subscription_id": input.razorpay_subscription_id}
    if not any(ref.values()):
        raise HTTPException(status_code=400, detail="Missing order or subscription reference")
    record = await db.payments.find_one_and_update(
        {"user_id": user["id"], "status": "created", **ref},
        {"$set": {"status": "failed", "failure_reason": input.reason[:200], "updated_at": utcnow()}})
    if record:
        plan = await db.plans.find_one({"id": record["plan_id"]}) or {}
        await send_email(user, "payment_failed", f"pay_fail_client:{record['id']}", plan=plan.get("name", record["plan_id"]))
    return await status(user)


@router.post("/cancel", response_model=BillingStatusOut)
async def cancel(user: dict = Depends(require_user)):
    sub = await get_subscription(user)
    rec = await db.payments.find_one({"user_id": user["id"], "kind": "recurring", "status": "paid"}, sort=[("created_at", -1)])
    if sub["subscription_status"] != "active" or not rec:
        raise HTTPException(status_code=400, detail="No active recurring subscription to cancel")
    try:
        await payments.cancel_subscription(rec["razorpay_subscription_id"])
    except (payments.PaymentProviderError, payments.PaymentsNotConfigured) as exc:
        raise HTTPException(status_code=502, detail=str(exc) or "Payments are not configured")
    await set_status(user["id"], {"subscription_status": "active", "cancel_at_period_end": True}, "user_cancel")
    return await status(user)


@router.post("/webhook")
async def webhook(request: Request):
    """Razorpay webhook. Unauthenticated by session; authenticated by HMAC.
    Deduped by X-Razorpay-Event-Id (unique index)."""
    body = await request.body()
    if not payments.verify_webhook_signature(body, request.headers.get("X-Razorpay-Signature", "")):
        raise HTTPException(status_code=400, detail="Invalid signature")
    event = await request.json()
    event_id = request.headers.get("X-Razorpay-Event-Id") or f"{event.get('event')}:{event.get('created_at')}"
    try:
        await db.webhook_events.insert_one({"id": event_id, "event": event.get("event"), "received_at": utcnow()})
    except DuplicateKeyError:
        return {"status": "duplicate"}
    await handle_event(event)
    return {"status": "ok"}


async def handle_event(event: dict) -> None:
    name = event.get("event", "")
    payload = event.get("payload", {})
    pay = (payload.get("payment") or {}).get("entity") or {}
    sub = (payload.get("subscription") or {}).get("entity") or {}
    order = (payload.get("order") or {}).get("entity") or {}
    notes = sub.get("notes") or order.get("notes") or pay.get("notes") or {}
    user_id, plan_id = notes.get("user_id"), notes.get("plan_id")
    if not user_id or not plan_id:
        logger.warning("Webhook %s without LumioFlow notes", name)
        return
    if name in ("subscription.activated", "subscription.charged", "order.paid") and pay.get("id"):
        # Defense in depth: only act on payments LumioFlow itself created for this user and plan,
        # and (for one-time orders) only when Razorpay's amount matches what we charged.
        ref = {"razorpay_subscription_id": sub.get("id")} if name != "order.paid" else {"razorpay_order_id": pay.get("order_id")}
        record = await db.payments.find_one({"user_id": user_id, "plan_id": plan_id, **ref}) if any(ref.values()) else None
        if not record or (name == "order.paid" and pay.get("amount") != record["amount_inr"] * 100):
            logger.warning("Webhook %s ignored: no matching LumioFlow payment record", name)
            return
    if name in ("subscription.activated", "subscription.charged") and pay.get("id"):
        end = datetime.fromtimestamp(sub["current_end"], tz=timezone.utc) if sub.get("current_end") else utcnow() + timedelta(days=31)
        fresh = await _activate(user_id, plan_id, pay["id"], {"user_id": user_id, "razorpay_subscription_id": sub.get("id")}, end, "webhook")
        if not fresh:  # already activated via checkout — still extend the period on renewal
            await db.subscriptions.update_one({"user_id": user_id}, {"$set": {"subscription_end_date": end, "updated_at": utcnow()}})
        if name == "subscription.charged" and fresh:
            user = await db.users.find_one({"id": user_id})
            if user:
                await send_email(user, "subscription_renewed", f"renew:{pay['id']}", plan=plan_id, period_end=end.date().isoformat())
    elif name == "order.paid" and pay.get("id"):
        await _activate(user_id, plan_id, pay["id"], {"user_id": user_id, "razorpay_order_id": pay.get("order_id")}, None, "webhook")
    elif name == "payment.failed":
        await db.payments.update_one(
            {"user_id": user_id, "$or": [{"razorpay_order_id": pay.get("order_id")}, {"razorpay_subscription_id": sub.get("id")}]},
            {"$set": {"status": "failed", "updated_at": utcnow()}},
        )
        user = await db.users.find_one({"id": user_id})
        if user:
            await send_email(user, "payment_failed", f"pay_fail:{pay.get('id')}", plan=plan_id)
    elif name in ("subscription.halted", "subscription.cancelled", "subscription.completed"):
        await set_status(user_id, {"cancel_at_period_end": True, "payment_status": name.split(".")[1]}, f"webhook:{name}")
