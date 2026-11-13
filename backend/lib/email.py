"""Transactional email via any SMTP provider (SendGrid, Mailgun, SES, Postmark,
Zoho…). Every attempt is logged in `email_log` with a unique dedupe_key, so a
reminder can never be sent twice. If SMTP isn't configured the attempt is
recorded as `not_configured` — never reported as sent.

Env: SMTP_HOST, SMTP_PORT (587), SMTP_USERNAME, SMTP_PASSWORD, EMAIL_FROM, APP_PUBLIC_URL
"""

import asyncio
import logging
import os
import smtplib
from email.message import EmailMessage

from pymongo.errors import DuplicateKeyError

from lib.auth import utcnow
from lib.db import db

logger = logging.getLogger(__name__)


def _cfg(key: str, default: str = "") -> str:
    return (os.environ.get(key) or default).strip()


def is_configured() -> bool:
    return bool(_cfg("SMTP_HOST") and _cfg("EMAIL_FROM"))


def _app_url() -> str:
    return _cfg("APP_PUBLIC_URL", "")


TEMPLATES: dict[str, tuple[str, str]] = {
    "welcome": ("Welcome to LumioFlow", "Hi {name},\n\nWelcome to LumioFlow — your AI co-founder workspace is ready.\n\n{url}/dashboard"),
    "trial_started": ("Your 30-day LumioFlow trial has started", "Hi {name},\n\nYou have full access to every LumioFlow module until {trial_end}. No card needed."),
    "trial_7_days": ("7 days left in your LumioFlow trial", "Hi {name},\n\nYour trial ends on {trial_end}. Choose a plan any time: {url}/billing"),
    "trial_3_days": ("3 days left in your LumioFlow trial", "Hi {name},\n\nYour trial ends on {trial_end}. Your work stays safe — pick a plan: {url}/billing"),
    "trial_1_day": ("Your LumioFlow trial ends tomorrow", "Hi {name},\n\nYour trial ends on {trial_end}. Keep going: {url}/billing"),
    "trial_expired": ("Your LumioFlow trial has ended", "Hi {name},\n\nYour trial has ended. All your projects are preserved — choose a plan to continue: {url}/billing"),
    "payment_success": ("Payment received — thank you", "Hi {name},\n\nWe received your payment for {plan}. Reference: {reference}."),
    "payment_failed": ("Your LumioFlow payment failed", "Hi {name},\n\nYour payment for {plan} could not be completed. You can retry here: {url}/billing"),
    "subscription_activated": ("Your LumioFlow {plan} plan is active", "Hi {name},\n\nYour {plan} access is active. Welcome back to your workspace: {url}/dashboard"),
    "subscription_renewed": ("Your LumioFlow {plan} plan renewed", "Hi {name},\n\nYour {plan} plan renewed successfully. Next renewal: {period_end}."),
}


def _send_sync(to: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = _cfg("EMAIL_FROM"), to, subject
    msg.set_content(body)
    with smtplib.SMTP(_cfg("SMTP_HOST"), int(_cfg("SMTP_PORT", "587")), timeout=20) as smtp:
        smtp.starttls()
        if _cfg("SMTP_USERNAME"):
            smtp.login(_cfg("SMTP_USERNAME"), _cfg("SMTP_PASSWORD"))
        smtp.send_message(msg)


async def send_email(user: dict, template: str, dedupe_key: str, **ctx) -> str:
    """Returns the logged status: sent | not_configured | failed | duplicate."""
    subject_t, body_t = TEMPLATES[template]
    values = {"name": user.get("name", "founder"), "url": _app_url(), **ctx}
    record = {
        "dedupe_key": dedupe_key, "user_id": user["id"], "to": user["email"], "template": template,
        "status": "pending", "created_at": utcnow(),
    }
    try:
        await db.email_log.insert_one(record)
    except DuplicateKeyError:
        return "duplicate"
    if not is_configured():
        status = "not_configured"
    else:
        try:
            await asyncio.to_thread(_send_sync, user["email"], subject_t.format(**values), body_t.format(**values))
            status = "sent"
        except Exception as exc:  # never log credentials — only the exception class
            logger.error("Email %s failed: %s", template, type(exc).__name__)
            status = "failed"
    await db.email_log.update_one({"dedupe_key": dedupe_key}, {"$set": {"status": status, "sent_at": utcnow()}})
    return status
