"""Shared Mongo handle — import `client`/`db` from here (server.py, routers, seed.py)."""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING, IndexModel

load_dotenv(Path(__file__).parent.parent / ".env")

mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

logger = logging.getLogger(__name__)

# One entry per collection: every field a route filters, sorts, or dedupes on. Applied by ensure_indexes() at startup.
INDEXES: dict[str, list[IndexModel]] = {
    "status_checks": [IndexModel([("timestamp", DESCENDING)], name="timestamp_desc")],
    "users": [IndexModel([("email", ASCENDING)], name="email_unique", unique=True)],
    "sessions": [
        IndexModel([("user_id", ASCENDING)], name="user_id"),
        IndexModel([("expires_at", ASCENDING)], name="expires_ttl", expireAfterSeconds=0),
    ],
    "password_resets": [IndexModel([("expires_at", ASCENDING)], name="expires_ttl", expireAfterSeconds=0)],
    "projects": [IndexModel([("owner_id", ASCENDING), ("updated_at", DESCENDING)], name="owner_updated")],
    "onboarding_responses": [IndexModel([("project_id", ASCENDING)], name="project_unique", unique=True)],
    "tasks": [IndexModel([("project_id", ASCENDING), ("created_at", DESCENDING)], name="project_created")],
    "goals": [IndexModel([("project_id", ASCENDING), ("created_at", DESCENDING)], name="project_created")],
    "brain_documents": [IndexModel([("project_id", ASCENDING), ("updated_at", DESCENDING)], name="project_updated")],
    "research_reports": [IndexModel([("project_id", ASCENDING), ("created_at", DESCENDING)], name="project_created")],
    "validation_reports": [IndexModel([("project_id", ASCENDING), ("created_at", DESCENDING)], name="project_created")],
    "validation_experiments": [IndexModel([("project_id", ASCENDING), ("created_at", DESCENDING)], name="project_created")],
    "strategy_docs": [IndexModel([("project_id", ASCENDING), ("updated_at", DESCENDING)], name="project_updated")],
    "financial_assumptions": [IndexModel([("project_id", ASCENDING)], name="project_unique", unique=True)],
    "brand_profiles": [IndexModel([("project_id", ASCENDING)], name="project_unique", unique=True)],
    "product_docs": [IndexModel([("project_id", ASCENDING), ("updated_at", DESCENDING)], name="project_updated")],
    "launch_plans": [IndexModel([("project_id", ASCENDING)], name="project_unique", unique=True)],
    "conversations": [IndexModel([("project_id", ASCENDING), ("updated_at", DESCENDING)], name="project_updated")],
    "subscriptions": [IndexModel([("user_id", ASCENDING)], name="user_unique", unique=True),
                      IndexModel([("subscription_status", ASCENDING), ("trial_end_date", ASCENDING)], name="status_trial_end")],
    "subscription_events": [IndexModel([("user_id", ASCENDING), ("at", DESCENDING)], name="user_at")],
    "plans": [IndexModel([("id", ASCENDING)], name="id_unique", unique=True)],
    "payments": [IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_created"),
                 IndexModel([("razorpay_order_id", ASCENDING)], name="order_id", sparse=True),
                 IndexModel([("razorpay_subscription_id", ASCENDING)], name="subscription_id", sparse=True)],
    "processed_payments": [IndexModel([("razorpay_payment_id", ASCENDING)], name="payment_unique", unique=True)],
    "webhook_events": [IndexModel([("id", ASCENDING)], name="event_unique", unique=True)],
    "email_log": [IndexModel([("dedupe_key", ASCENDING)], name="dedupe_unique", unique=True)],
    "cron_runs": [IndexModel([("id", ASCENDING)], name="run_unique", unique=True)],
    "ai_usage": [IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_created")],
    "invoices": [IndexModel([("number", ASCENDING)], unique=True, name="number_unique"),
                 IndexModel([("payment_id", ASCENDING)], unique=True, name="payment_unique"),
                 IndexModel([("user_id", ASCENDING), ("issued_at", DESCENDING)], name="user_issued")],
    "login_events": [IndexModel([("user_id", ASCENDING), ("at", DESCENDING)], name="user_at"),
                     IndexModel([("at", ASCENDING)], name="ttl", expireAfterSeconds=90 * 24 * 3600)],
    "reset_requests": [IndexModel([("key", ASCENDING), ("at", DESCENDING)], name="key_at"),
                       IndexModel([("at", ASCENDING)], name="ttl", expireAfterSeconds=3600)],
    "login_failures": [IndexModel([("email", ASCENDING), ("at", DESCENDING)], name="email_at"),
                       IndexModel([("at", ASCENDING)], name="ttl", expireAfterSeconds=3600)],
    "messages": [IndexModel([("conversation_id", ASCENDING), ("created_at", ASCENDING)], name="conversation_created")],
}


CRITICAL_INDEXES = ("invoices", "processed_payments", "webhook_events", "email_log", "cron_runs", "users")


async def ensure_indexes(only: tuple[str, ...] | None = None) -> None:
    for collection, models in INDEXES.items():
        if only is not None and collection not in only:
            continue
        for model in models:  # one at a time so a bad spec skips only itself
            try:
                await db[collection].create_indexes([model])
            except Exception as exc:  # never block boot on an index; the log line names what to fix
                logger.error("ensure_indexes(%s.%s): %s", collection, model.document["name"], exc)
