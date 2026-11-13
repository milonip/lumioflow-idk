"""Admin API — ADMIN_EMAILS only. Returns operational data with minimal PII
(name, email, dates, status); never password hashes, tokens or card data."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException

from ai import service as ai_service
from lib.auth import require_admin, utcnow
from lib.db import db
from lib.plans import list_plans
from models.billing import PlanUpdate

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
