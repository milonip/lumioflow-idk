"""Platform cron endpoints (.emergent/crons.yml). Bearer WEBHOOK_CRON_SECRET."""

import hmac
import logging
import os

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request

from lib.auth import _aware, utcnow
from lib.db import db
from lib.digest import run_weekly
from lib.email import send_email
from lib.subscription import get_subscription

router = APIRouter(prefix="/cron", tags=["cron"])
logger = logging.getLogger(__name__)

REMINDERS = {7: "trial_7_days", 3: "trial_3_days", 1: "trial_1_day"}


def _authorized(request: Request) -> bool:
    secret = os.environ.get("WEBHOOK_CRON_SECRET", "")
    header = request.headers.get("Authorization", "")
    token = header[7:] if header.startswith("Bearer ") else ""
    return bool(secret) and hmac.compare_digest(token, secret)


async def process_trial_reminders() -> dict:
    """Idempotent: each (user, reminder) pair has a unique email_log dedupe_key."""
    now = utcnow()
    counts = {"checked": 0, "queued": 0}
    async for sub in db.subscriptions.find({"subscription_status": {"$in": ["trialing", "expired"]}, "plan_id": "trial"}):
        user = await db.users.find_one({"id": sub["user_id"]})
        if not user:
            continue
        counts["checked"] += 1
        current = await get_subscription(user, now)  # persists trialing→expired
        if current["subscription_status"] == "expired":
            template, key = "trial_expired", f"trial_expired:{user['id']}"
        else:
            remaining = (_aware(current["trial_end_date"]) - now).total_seconds() / 86400
            due = [d for d in REMINDERS if remaining <= d]
            if not due:
                continue
            template = REMINDERS[min(due)]
            key = f"{template}:{user['id']}"
        status = await send_email(user, template, key, trial_end=_aware(current["trial_end_date"]).date().isoformat())
        if status != "duplicate":
            counts["queued"] += 1
    return counts


JOBS = {"trial-reminders": process_trial_reminders, "weekly-digest": run_weekly}


async def _run_logged(run_id: str, job: str) -> None:
    try:
        result = await JOBS[job]()
        await db.cron_runs.update_one({"id": run_id}, {"$set": {"status": "done", "result": result, "finished_at": utcnow()}})
    except Exception as exc:
        logger.exception("cron %s run failed", job)
        await db.cron_runs.update_one({"id": run_id}, {"$set": {"status": "failed", "error": type(exc).__name__}})


async def _accept(request: Request, background: BackgroundTasks, job: str) -> dict:
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    if not _authorized(request):
        raise HTTPException(status_code=401, detail="Unauthorized")
    try:
        envelope = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid body")
    run_id = f"{job}:" + (request.headers.get("X-Webhook-Id") or (envelope or {}).get("run_id") or f"manual:{utcnow().isoformat()}")
    if await db.cron_runs.find_one({"id": run_id}):
        return {"status": "duplicate"}
    await db.cron_runs.insert_one({"id": run_id, "job": job, "status": "queued", "at": utcnow()})
    background.add_task(_run_logged, run_id, job)
    return {"status": "accepted"}


@router.post("/trial-reminders")
async def trial_reminders(request: Request, background: BackgroundTasks):
    return await _accept(request, background, "trial-reminders")


@router.post("/weekly-digest")
async def weekly_digest(request: Request, background: BackgroundTasks):
    """Runs every 30 min; sends each opted-in founder's digest at Monday 9:00 in their own timezone."""
    return await _accept(request, background, "weekly-digest")
