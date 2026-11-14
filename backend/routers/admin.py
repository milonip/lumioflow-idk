"""Admin API — ADMIN_EMAILS only. Returns operational data with minimal PII
(name, email, dates, status); never password hashes, tokens or card data."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException

from ai import service as ai_service
from lib.auth import require_admin, utcnow
from lib.db import db
from ai import config as ai_config
from lib import email as email_lib, invoices, payments, tax
from lib.plans import list_plans, razorpay_plan_id
from models.ai import AiUsageOut
from models.billing import TaxConfig, AdminActionOut, IntegrationCheck, IntegrationsOut, PlanUpdate

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview")
async def overview(_: dict = Depends(require_admin)):
    now = utcnow()
    subs = db.subscriptions
    return {
        "users": await db.users.count_documents({}),
        "active_trials": await subs.count_documents({"subscription_status": "trialing", "trial_end_date": {"$gt": now}}),
        "expired": await subs.count_documents({"$or": [{"subscription_status": "expired"},
                                                        {"subscription_status": "trialing", "trial_end_date": {"$lte": now}}]}),
        "active_subscriptions": await subs.count_documents({"subscription_status": "active"}),
        "payment_pending": await subs.count_documents({"subscription_status": "payment_pending"}),
        "payments_paid": await db.payments.count_documents({"status": "paid"}),
        "payments_failed": await db.payments.count_documents({"status": "failed"}),
        "projects": await db.projects.count_documents({}),
        "ai_requests_7d": await db.ai_usage.count_documents({"created_at": {"$gte": now - timedelta(days=7)}}),
        "ai_failures_7d": await db.ai_usage.count_documents({"ok": False, "created_at": {"$gte": now - timedelta(days=7)}}),
        "emails_not_configured": await db.email_log.count_documents({"status": "not_configured"}),
    }


@router.get("/users")
async def users(page: int = 1, page_size: int = 50, _: dict = Depends(require_admin)):
    page_size = max(1, min(page_size, 200))
    rows = await db.users.find({}, {"_id": 0, "id": 1, "email": 1, "name": 1, "created_at": 1}).sort(
        "created_at", -1).skip((max(page, 1) - 1) * page_size).to_list(page_size)
    subs = {s["user_id"]: s async for s in db.subscriptions.find({"user_id": {"$in": [r["id"] for r in rows]}}, {"_id": 0})}
    for r in rows:
        s = subs.get(r["id"], {})
        r.update({"status": s.get("subscription_status", "unknown"), "plan_id": s.get("plan_id"),
                  "trial_end_date": s.get("trial_end_date"), "subscription_end_date": s.get("subscription_end_date")})
    return {"page": page, "total": await db.users.count_documents({}), "users": rows}


@router.get("/payments")
async def payment_records(status: str = "", _: dict = Depends(require_admin)):
    q = {"status": status} if status else {}
    return await db.payments.find(q, {"_id": 0}).sort("created_at", -1).to_list(200)


@router.get("/plans")
async def plans(_: dict = Depends(require_admin)):
    return await list_plans()


@router.patch("/plans/{plan_id}")
async def update_plan(plan_id: str, input: PlanUpdate, _: dict = Depends(require_admin)):
    updates = input.model_dump(exclude_unset=True)
    if "price_inr" in updates:
        updates["razorpay_plans"] = {}  # a Razorpay plan's amount is immutable — new plans are created at the new price
    res = await db.plans.update_one({"id": plan_id}, {"$set": updates})
    if not res.matched_count:
        raise HTTPException(status_code=404, detail="Plan not found")
    return await db.plans.find_one({"id": plan_id}, {"_id": 0})


@router.post("/ai/test")
async def ai_test(_: dict = Depends(require_admin)):
    """Runs real inference on each configured model; the only path to 'connected'."""
    return await ai_service.run_connection_test()


@router.post("/brain/reindex")
async def reindex(_: dict = Depends(require_admin)):
    from lib.retrieval import embed_doc
    if not ai_service.embeddings_enabled():
        raise HTTPException(status_code=503, detail="Embeddings not configured (AI_MODEL_EMBEDDINGS).")
    ids = [d["id"] async for d in db.brain_documents.find({"embedding": {"$exists": False}}, {"id": 1}).limit(500)]
    for doc_id in ids:
        await embed_doc(doc_id)
    return {"embedded_attempted": len(ids)}


@router.get("/integrations", response_model=IntegrationsOut)
async def integrations(_: dict = Depends(require_admin)):
    """What is configured — names only, never values."""
    import os
    plans = await list_plans()
    recurring = [p for p in plans if p["kind"] == "recurring"]
    unlinked: list[str] = []  # monthly plans are created in Razorpay on demand at the exact (GST-inclusive) amount
    ai = await ai_service.status()
    last_email = await db.email_log.find_one({"status": "sent"}, sort=[("sent_at", -1)])
    missing_ai = ai_config.missing_config()
    return IntegrationsOut(checks=[
        IntegrationCheck(key="razorpay_keys", label="Razorpay API keys", ok=payments.is_configured(),
                         detail="Configured" if payments.is_configured() else "Missing RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET"),
        IntegrationCheck(key="razorpay_webhook", label="Razorpay webhook secret", ok=payments.webhook_configured(),
                         detail="Configured" if payments.webhook_configured() else "Missing RAZORPAY_WEBHOOK_SECRET"),
        IntegrationCheck(key="razorpay_plans", label="Monthly plans linked to Razorpay", ok=not unlinked,
                         detail="All linked" if not unlinked else f"Not linked: {', '.join(unlinked)}"),
        IntegrationCheck(key="smtp", label="Email delivery (SMTP)", ok=email_lib.is_configured(),
                         detail=(f"Sending as {email_lib.sender_address()}" + (f" · last delivered {last_email['sent_at']:%Y-%m-%d %H:%M} UTC" if last_email else " · no delivery verified yet"))
                         if email_lib.is_configured() else "Missing SMTP_HOST / SMTP_USERNAME / SMTP_PASSWORD"),
        IntegrationCheck(key="ai_chat", label="Qwen (chat & writing)", ok=ai["mode"] == "connected",
                         detail=ai["models"]["chat"] or "Missing: " + ", ".join(m for m in missing_ai if "CHAT" in m or "AI_BASE_URL" in m or "AI_API_KEY" in m or "PROVIDER" in m)),
        IntegrationCheck(key="ai_analysis", label="DeepSeek (reasoning & analysis)", ok=ai["mode"] == "connected",
                         detail=ai["models"]["analysis"] or "Missing: " + ", ".join(m for m in missing_ai if "ANALYSIS" in m or "AI_BASE_URL" in m or "AI_API_KEY" in m or "PROVIDER" in m)),
        IntegrationCheck(key="ai_embeddings", label="BGE-M3 (Business Brain search)", ok=bool(ai["models"]["embeddings"]) and ai["mode"] == "connected",
                         detail=ai["models"]["embeddings"] or "Missing AI_MODEL_EMBEDDINGS — keyword search is used"),
        IntegrationCheck(key="cron", label="Scheduled jobs secret", ok=bool(os.environ.get("WEBHOOK_CRON_SECRET")),
                         detail="Trial reminders daily 9:00 IST · Monday digest 9:00 local"),
    ])


@router.post("/email/test", response_model=AdminActionOut)
async def email_test(admin: dict = Depends(require_admin)):
    """Sends a real email to the signed-in admin to verify SMTP delivery."""
    status = await email_lib.send_email(admin, "smtp_test", f"smtp_test:{admin['id']}:{utcnow():%Y%m%d%H%M%S}")
    messages = {"sent": f"Test email accepted by the SMTP server for {admin['email']} — check the inbox.",
                "not_configured": "SMTP is not configured — nothing was sent.",
                "failed": "The SMTP server rejected the message. Check host, port, username and password."}
    return AdminActionOut(status=status, message=messages.get(status, status))


@router.post("/razorpay/sync-plans", response_model=AdminActionOut)
async def razorpay_sync_plans(_: dict = Depends(require_admin)):
    """Creates a monthly Razorpay plan for each recurring LumioFlow plan that isn't linked yet."""
    if not payments.is_configured():
        raise HTTPException(status_code=503, detail="Add the Razorpay API keys first.")
    created = []
    for plan in await list_plans():
        if plan["kind"] != "recurring":
            continue
        total = tax.amounts(plan["price_inr"], await tax.get_config(), invoices.mode() == "test")["total_paise"]
        if razorpay_plan_id(plan, total):
            continue
        try:
            remote = await payments.create_plan(f"LumioFlow {plan['name']}", total, plan["description"])
        except payments.PaymentProviderError as exc:
            raise HTTPException(status_code=502, detail=f"{plan['name']}: {exc}")
        await db.plans.update_one({"id": plan["id"]}, {"$set": {f"razorpay_plans.{total}": remote["id"]}})
        created.append(f"{plan['name']} → {remote['id']}")
    return AdminActionOut(status="ok", message=("Created: " + "; ".join(created)) if created else "All monthly plans were already linked.")


@router.get("/ai/usage", response_model=AiUsageOut)
async def ai_usage(_: dict = Depends(require_admin), days: int = 30):
    """Token usage + estimated cost by feature, model and user."""
    return await ai_service.usage_summary(None, max(1, min(days, 365)))


@router.get("/tax", response_model=TaxConfig)
async def get_tax(_: dict = Depends(require_admin)):
    return TaxConfig(**await tax.get_config())


@router.put("/tax", response_model=TaxConfig)
async def put_tax(input: TaxConfig, admin: dict = Depends(require_admin)):
    """Supplier + tax configuration. Marking it verified (after CA review) enables LIVE GST Tax Invoices."""
    data = input.model_dump()
    data["supplier_gstin"] = data["supplier_gstin"].upper()
    err = tax.validate_gstin(data["supplier_gstin"])
    if err:
        raise HTTPException(status_code=422, detail=f"Supplier GSTIN: {err}")
    if data["supplier_gstin"][:2] != data["supplier_state_code"]:
        raise HTTPException(status_code=422, detail="Supplier GSTIN state code doesn't match the supplier state.")
    if data["verified"] and not (data["sac_code"] and data["gst_rate"] is not None):
        raise HTTPException(status_code=422, detail="Enter the SAC code and GST rate before marking the configuration verified.")
    data["verified_at"] = utcnow() if data["verified"] else None
    data["verified_by"] = admin["email"] if data["verified"] else ""
    await db.settings.update_one({"_id": "tax"}, {"$set": data}, upsert=True)
    return TaxConfig(**data)
