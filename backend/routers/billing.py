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
from lib import invoices as inv_lib, tax
from lib.plans import FEATURES, get_plan, list_plans, razorpay_plan_id
from fastapi.responses import Response
from lib.subscription import ACCESS_STATUSES, days_left, get_subscription, set_status
from models.billing import (
    BillingProfile, BillingStatusOut, CheckoutIn, CheckoutOut, FailedIn, InvoiceOut, PaymentOut, PlanOut, VerifyIn,
)

router = APIRouter(prefix="/billing", tags=["billing"])
logger = logging.getLogger(__name__)


def _plan_out(plan: dict) -> PlanOut:
    return PlanOut(**plan, features=FEATURES, purchasable=payments.is_configured())


@router.get("/plans", response_model=list[PlanOut])
async def plans():
    return [_plan_out(p) for p in await list_plans()]


@router.get("/status", response_model=BillingStatusOut)
async def status(user: dict = Depends(require_user)):
    now = utcnow()
    sub = await get_subscription(user, now)
    history = await db.payments.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1).to_list(50)
    plan = await db.plans.find_one({"id": sub["plan_id"]}) or {}
    st = sub["subscription_status"]
    recurring_paid = await db.payments.find_one({"user_id": user["id"], "kind": "recurring", "status": "paid"}, sort=[("created_at", -1)])
    cfg = await tax.get_config()
    if st == "trialing":
        renewal, access_until, next_date, next_amt = "manual", sub["trial_end_date"], None, None
    elif st == "active" and plan.get("kind") == "recurring" and recurring_paid and not sub.get("cancel_at_period_end"):
        renewal, access_until, next_date = "auto_renew", sub.get("subscription_end_date"), sub.get("subscription_end_date")
        next_amt = recurring_paid.get("total_paise") or plan.get("price_inr", 0) * 100
    elif st == "active":
        renewal = "cancelled" if sub.get("cancel_at_period_end") and plan.get("kind") == "recurring" else "none"
        access_until, next_date, next_amt = sub.get("subscription_end_date"), None, None
    else:
        renewal, access_until, next_date, next_amt = "none", None, None, None
    gst_on = tax.gst_applies(cfg, inv_lib.mode() == "test")
    profile = user.get("billing_profile")
    trial_cancelled = bool(sub.get("trial_cancelled"))
    sub = {k: v for k, v in sub.items() if k not in ("trial_cancelled", "cancelled_at")}
    return BillingStatusOut(
        **sub,
        plan_name=plan.get("name"), renewal=renewal, next_billing_date=next_date, next_payment_paise=next_amt,
        access_until=access_until, trial_cancelled=trial_cancelled,
        billing_profile=BillingProfile(**profile) if profile else None,
        gst_note=(f"GST @ {cfg['gst_rate']:g}% is added to the listed prices." if gst_on else
                  "GST invoicing is not active yet — payments receive a payment receipt."),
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
    profile = user.get("billing_profile")
    if not profile:
        raise HTTPException(status_code=400, detail="Add your billing details (name, address and state) before paying.")
    amt = tax.amounts(plan["price_inr"], await tax.get_config(), inv_lib.mode() == "test")
    total = amt["total_paise"]
    notes = {"user_id": user["id"], "plan_id": plan["id"]}
    try:
        if plan["kind"] == "recurring":
            rp_plan = razorpay_plan_id(plan, total)
            if not rp_plan:  # Razorpay plan amounts are immutable — create one for this exact amount
                remote_plan = await payments.create_plan(f"LumioFlow {plan['name']}", total, plan["description"])
                rp_plan = remote_plan["id"]
                await db.plans.update_one({"id": plan["id"]}, {"$set": {f"razorpay_plans.{total}": rp_plan}})
            remote = await payments.create_subscription(rp_plan, notes)
            ref = {"razorpay_subscription_id": remote["id"]}
        else:
            remote = await payments.create_order(total, f"lf_{uuid.uuid4().hex[:20]}", notes)
            ref = {"razorpay_order_id": remote["id"]}
    except payments.PaymentProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    now = utcnow()
    await db.payments.insert_one({
        "id": str(uuid.uuid4()), "user_id": user["id"], "plan_id": plan["id"], "amount_inr": plan["price_inr"],
        "kind": plan["kind"], "status": "created", "provider": "razorpay", "razorpay_payment_id": None,
        **amt, "billing_profile": profile, "mode": inv_lib.mode(),
        **ref, "created_at": now, "updated_at": now,
    })
    sub = await get_subscription(user)
    if sub["subscription_status"] not in ACCESS_STATUSES:
        await set_status(user["id"], {"subscription_status": "payment_pending", "payment_status": "pending"}, "checkout")
    return CheckoutOut(key_id=payments.key_id() or "", plan_id=plan["id"], amount_paise=total,
                       taxable_paise=amt["taxable_paise"], gst_paise=amt["gst_paise"],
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
    record = await db.payments.find_one(match) or {}
    if user:
        doc, attach = None, None
        try:  # activation is already committed; an invoice/PDF problem must never undo or 500 it
            doc = await inv_lib.issue_for_payment(user, plan, record, payment_id)
            attach = [(f"{doc['number'].replace('/', '-')}.pdf", inv_lib.render_pdf(doc), "application/pdf")] if doc else None
        except Exception:
            logger.exception("Invoice generation failed for payment %s", payment_id)
        await send_email(user, "payment_success", f"pay_ok:{payment_id}", attachments=attach, plan=plan["name"], reference=payment_id,
                         amount=f"{(doc or record).get('total_paise', plan['price_inr'] * 100) / 100:,.2f}",
                         document={"invoice": "Your GST tax invoice", "receipt": "Your payment receipt"}.get(doc["type"], "Your invoice") if doc else "Your receipt",
                         number=doc["number"] if doc else "—")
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
    cancelled = input.reason == "cancelled_by_user"
    record = await db.payments.find_one_and_update(
        {"user_id": user["id"], "status": "created", **ref},
        {"$set": {"status": "cancelled" if cancelled else "failed", "failure_reason": input.reason[:200], "updated_at": utcnow()}})
    if record and not cancelled:
        plan = await db.plans.find_one({"id": record["plan_id"]}) or {}
        await send_email(user, "payment_failed", f"pay_fail_client:{record['id']}", plan=plan.get("name", record["plan_id"]))
    return await status(user)


@router.post("/cancel", response_model=BillingStatusOut)
async def cancel(user: dict = Depends(require_user)):
    """Idempotent cancellation. Never deletes the account or data.
    - Trial: marks the trial as not converting (nothing is ever auto-charged after a trial anyway).
    - Paid monthly plan: cancels the Razorpay subscription (verified by re-fetching it) so no further
      deductions can happen; access stays until the end of the paid period.
    - One-time package: nothing renews, so there is nothing to cancel."""
    sub = await get_subscription(user)
    st, plan = sub["subscription_status"], await db.plans.find_one({"id": sub["plan_id"]}) or {}
    if st == "trialing":
        if not sub.get("trial_cancelled"):
            await set_status(user["id"], {"trial_cancelled": True}, "user_cancel_trial")
            await send_email(user, "trial_cancelled", f"trial_cancel:{user['id']}", access_until=sub["trial_end_date"].strftime("%d %b %Y"))
        await _cancel_open_subscriptions(user["id"])
        return await status(user)
    rec = await db.payments.find_one({"user_id": user["id"], "kind": "recurring", "status": "paid"}, sort=[("created_at", -1)])
    if st != "active" or plan.get("kind") != "recurring" or not rec:
        raise HTTPException(status_code=400, detail="There's no renewing subscription to cancel." +
                            (" One-time packages never renew." if plan.get("kind") == "one_time" else ""))
    if not sub.get("cancel_at_period_end"):
        try:
            await payments.cancel_subscription_now(rec["razorpay_subscription_id"])
            remote = await payments.fetch_subscription(rec["razorpay_subscription_id"])
        except (payments.PaymentProviderError, payments.PaymentsNotConfigured) as exc:
            raise HTTPException(status_code=502, detail=str(exc) or "Payments are not configured")
        if remote.get("status") not in ("cancelled", "completed", "expired"):
            raise HTTPException(status_code=502, detail="Razorpay did not confirm the cancellation. Please try again.")
        await set_status(user["id"], {"cancel_at_period_end": True, "cancelled_at": utcnow()}, "user_cancel")
        await db.payments.update_one({"id": rec["id"]}, {"$set": {"razorpay_subscription_status": remote.get("status"), "updated_at": utcnow()}})
        await send_email(user, "subscription_cancelled", f"sub_cancel:{rec['razorpay_subscription_id']}", plan=plan.get("name", ""),
                         access_until=(sub.get("subscription_end_date") or utcnow()).strftime("%d %b %Y"))
    await _cancel_open_subscriptions(user["id"])
    return await status(user)


async def _cancel_open_subscriptions(user_id: str) -> None:
    """Checkout-created subscriptions the customer never authorised: cancel them so they can't start later."""
    async for rec in db.payments.find({"user_id": user_id, "kind": "recurring", "status": {"$in": ["created", "cancelled", "failed"]},
                                       "razorpay_subscription_id": {"$ne": None}, "razorpay_closed": {"$ne": True}}):
        try:
            await payments.cancel_subscription_now(rec["razorpay_subscription_id"])
        except (payments.PaymentProviderError, payments.PaymentsNotConfigured):
            continue  # already cancelled/expired at Razorpay
        await db.payments.update_one({"id": rec["id"]}, {"$set": {"razorpay_closed": True}})


@router.get("/profile", response_model=BillingProfile | None)
async def get_profile(user: dict = Depends(require_user)):
    return BillingProfile(**user["billing_profile"]) if user.get("billing_profile") else None


@router.put("/profile", response_model=BillingProfile)
async def put_profile(input: BillingProfile, user: dict = Depends(require_user)):
    data = input.model_dump()
    data["gstin"] = data["gstin"].strip().upper()
    if data["gstin"]:
        err = tax.validate_gstin(data["gstin"])
        if err:
            raise HTTPException(status_code=422, detail=err)
        if data["gstin"][:2] != data["state_code"]:
            raise HTTPException(status_code=422, detail="The GSTIN's state code doesn't match the billing state.")
    if data["state_code"] not in tax.STATES:
        raise HTTPException(status_code=422, detail="Unknown state.")
    await db.users.update_one({"id": user["id"]}, {"$set": {"billing_profile": data}})
    return BillingProfile(**data)


@router.get("/invoices", response_model=list[InvoiceOut])
async def list_invoices(user: dict = Depends(require_user)):
    rows = await db.invoices.find({"user_id": user["id"]}, {"_id": 0}).sort("issued_at", -1).to_list(200)
    return [InvoiceOut(**r) for r in rows]


@router.get("/invoices/{invoice_id}/pdf")
async def invoice_pdf(invoice_id: str, user: dict = Depends(require_user)):
    doc = await db.invoices.find_one({"id": invoice_id, "user_id": user["id"]})
    if not doc:
        raise HTTPException(status_code=404, detail="Invoice not found")
    filename = doc["number"].replace("/", "-") + ".pdf"
    return Response(inv_lib.render_pdf(doc), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"})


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
    if name in ("refund.processed", "refund.created"):
        refund = (payload.get("refund") or {}).get("entity") or {}
        original = await db.invoices.find_one({"razorpay_payment_id": refund.get("payment_id"), "type": "invoice"})
        if original and refund.get("id") and name == "refund.processed":
            await inv_lib.issue_credit_note(original, refund["id"], int(refund.get("amount") or 0))
        return
    user_id, plan_id = notes.get("user_id"), notes.get("plan_id")
    if not user_id or not plan_id:
        logger.warning("Webhook %s without LumioFlow notes", name)
        return
    if name in ("subscription.activated", "subscription.charged", "order.paid") and pay.get("id"):
        # Defense in depth: only act on payments LumioFlow itself created for this user and plan,
        # and (for one-time orders) only when Razorpay's amount matches what we charged.
        ref = {"razorpay_subscription_id": sub.get("id")} if name != "order.paid" else {"razorpay_order_id": pay.get("order_id")}
        record = await db.payments.find_one({"user_id": user_id, "plan_id": plan_id, **ref}) if any(ref.values()) else None
        expected = record.get("total_paise") or record.get("amount_inr", 0) * 100 if record else None
        if not record or (name == "order.paid" and pay.get("amount") != expected):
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
