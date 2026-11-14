"""Transactional email via the owner's SMTP provider (SendGrid, Mailgun, SES,
Postmark, Zoho, Google Workspace…). Every attempt is logged in `email_log` with a
unique dedupe_key, so an email can never be sent twice. If SMTP isn't configured
the attempt is recorded as `not_configured` — never reported as sent.

Env: SMTP_HOST, SMTP_PORT (587), SMTP_SECURITY (starttls|ssl|none), SMTP_USERNAME,
     SMTP_PASSWORD, EMAIL_FROM (notifications@lumioflow.io), EMAIL_FROM_NAME, EMAIL_REPLY_TO (support@lumioflow.io),
     APP_PUBLIC_URL
"""

import asyncio
import html
import logging
import os
import smtplib
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

from pymongo.errors import DuplicateKeyError

from lib.auth import utcnow
from lib.db import db

logger = logging.getLogger(__name__)

BRAND_LINE = "LumioFlow — by Kuriq Technologies"
DEFAULT_PREFS = {"weekly_digest": True, "trial_reminders": True, "timezone": "Asia/Kolkata"}


def _cfg(key: str, default: str = "") -> str:
    return (os.environ.get(key) or default).strip()


def is_configured() -> bool:
    return bool(_cfg("SMTP_HOST"))


def sender_address() -> str:
    return _cfg("EMAIL_FROM", "notifications@lumioflow.io")


def app_url() -> str:
    return _cfg("APP_PUBLIC_URL").rstrip("/")


def prefs_of(user: dict) -> dict:
    return {**DEFAULT_PREFS, **(user.get("notification_prefs") or {})}


# name -> (subject, heading, paragraphs, cta label, cta path, category)
# category "trial" respects the user's trial_reminders preference; others are always sent.
TEMPLATES: dict[str, tuple[str, str, list[str], str, str, str]] = {
    "welcome": ("Welcome to LumioFlow", "Welcome aboard, {name}.",
                ["Your AI co-founder workspace is ready. Tell Lumio where you are, and it will help you work out what comes next — from the first messy idea to something you can ship.",
                 "LumioFlow is an AI-powered founder operating system by Kuriq Technologies."],
                "Open your workspace", "/dashboard", "account"),
    "trial_started": ("Your 30-day LumioFlow trial has started", "30 days. Full access.",
                      ["Every LumioFlow module is unlocked until <strong>{trial_end}</strong>. No card required.",
                       "Your projects and data stay yours — before and after the trial."],
                      "Start building", "/dashboard", "account"),
    "trial_7_days": ("7 days left in your LumioFlow trial", "7 days left.",
                     ["Your trial ends on <strong>{trial_end}</strong>. Choose a plan any time to keep going — everything you've built is kept."],
                     "See plans", "/billing", "trial"),
    "trial_3_days": ("3 days left in your LumioFlow trial", "3 days left.",
                     ["Your trial ends on <strong>{trial_end}</strong>. Your work stays safe — pick a plan to keep full access."],
                     "See plans", "/billing", "trial"),
    "trial_1_day": ("Your LumioFlow trial ends tomorrow", "Last day tomorrow.",
                    ["Your trial ends on <strong>{trial_end}</strong>. Pick a plan to keep your momentum."],
                    "Choose a plan", "/billing", "trial"),
    "trial_expired": ("Your LumioFlow trial has ended", "Your trial has ended.",
                      ["Every project, document and decision you saved is preserved. Choose a plan to continue where you left off."],
                      "Continue with a plan", "/billing", "trial"),
    "payment_success": ("Thank you for subscribing to LumioFlow {plan}", "Thank you, {name}.",
                        ["Your payment for <strong>{plan}</strong> is confirmed — <strong>INR {amount}</strong>.",
                         "{document} <strong>{number}</strong> is attached as a PDF and saved in Settings → Billing.",
                         "Payment reference: <code>{reference}</code>"],
                        "View billing & invoices", "/dashboard/settings#billing", "billing"),
    "subscription_cancelled": ("Your LumioFlow subscription has been cancelled", "Cancellation confirmed.",
                               ["Your <strong>{plan}</strong> plan is cancelled. No further automatic payments will be taken.",
                                "You keep full access until <strong>{access_until}</strong>. Your projects and data are kept — you can subscribe again any time."],
                               "View billing", "/dashboard/settings#billing", "billing"),
    "trial_cancelled": ("Your LumioFlow trial won't convert", "Got it — no subscription.",
                        ["Your free trial will not convert into a paid subscription, and nothing will be charged.",
                         "You keep full access until <strong>{access_until}</strong>. Your data stays yours."],
                        "View billing", "/dashboard/settings#billing", "billing"),
    "new_device_login": ("New sign-in to your LumioFlow account", "New device sign-in.",
                         ["Your account was just signed in from <strong>{device}</strong> (IP {ip}) at {when} UTC.",
                          "If this was you, there's nothing to do. If not, open Settings → Login activity, choose <strong>Sign out everywhere</strong> and reset your password."],
                         "Review login activity", "/dashboard/settings", "account"),
    "payment_failed": ("Your LumioFlow payment didn't go through", "Payment didn't go through.",
                       ["Your payment for <strong>{plan}</strong> could not be completed. You have not been charged for this attempt.",
                        "You can retry from the billing page."],
                       "Retry payment", "/billing", "billing"),
    "subscription_activated": ("Your LumioFlow {plan} plan is active", "You're all set.",
                               ["Your <strong>{plan}</strong> access is active. Welcome back to your workspace."],
                               "Open LumioFlow", "/dashboard", "billing"),
    "subscription_renewed": ("Your LumioFlow {plan} plan renewed", "Plan renewed.",
                             ["Your <strong>{plan}</strong> plan renewed successfully. Current period ends on {period_end}."],
                             "View billing", "/billing", "billing"),
    "password_reset": ("Reset your LumioFlow password", "Reset your password.",
                       ["Someone (hopefully you) asked to reset the password for this account. The link works once and expires in 30 minutes.",
                        "If you didn't ask for this, ignore this email — your password stays the same."],
                       "Set a new password", "/reset-password?token={token}", "account"),
    "smtp_test": ("LumioFlow email delivery test", "Email delivery works.",
                  ["This test was sent from the LumioFlow admin console to confirm your SMTP settings."],
                  "Open admin console", "/admin", "account"),
}


def render_layout(heading: str, body_html: str, cta_label: str = "", cta_url: str = "", preheader: str = "") -> str:
    """Brand shell: off-white canvas, black/lime CTA, Kuriq footer on black."""
    base = app_url()
    cta = (f'<tr><td style="padding:8px 0 4px"><a href="{html.escape(cta_url, quote=True)}" '
           'style="display:inline-block;background:#0B0B0B;color:#E5FF00;font-weight:800;text-decoration:none;'
           f'padding:14px 22px;font-family:Arial,Helvetica,sans-serif;font-size:14px;letter-spacing:.02em">{html.escape(cta_label)} &rarr;</a></td></tr>'
           ) if cta_label and cta_url else ""
    logo = f'<img src="{base}/brand/lumioflow-logo-email.png" width="56" height="56" alt="LumioFlow" style="display:block;border:0">' if base else ""
    kuriq = f'<img src="{base}/brand/kuriq-logo-on-black.png" width="150" alt="Kuriq Technologies" style="display:block;border:0;margin-top:14px">' if base else ""
    prefs = f'<a href="{base}/dashboard/settings" style="color:#B6FF00">Manage email preferences</a>' if base else ""
    return f"""<!doctype html><html><body style="margin:0;background:#F8F7EE">
<span style="display:none;max-height:0;overflow:hidden">{html.escape(preheader)}</span>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F8F7EE"><tr><td align="center" style="padding:32px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;border:1px solid #E6E4D8">
<tr><td style="padding:24px 28px;border-bottom:4px solid #E5FF00"><table role="presentation"><tr><td>{logo}</td>
<td style="padding-left:12px;font-family:'Arial Black',Arial,Helvetica,sans-serif;font-weight:900;font-size:20px;letter-spacing:-.04em;color:#0B0B0B">LUMIOFLOW<span style="color:#6B3CFF">*</span></td></tr></table></td></tr>
<tr><td style="padding:28px 28px 8px;font-family:Arial,Helvetica,sans-serif;color:#0B0B0B">
<h1 style="margin:0 0 18px;font-family:'Arial Black',Arial,Helvetica,sans-serif;font-weight:900;font-size:28px;line-height:1.05;letter-spacing:-.03em;text-transform:uppercase">{heading}</h1>
<table role="presentation" width="100%">{body_html}{cta}</table></td></tr>
<tr><td style="padding:24px 28px 28px"></td></tr>
<tr><td style="background:#0B0B0B;padding:22px 28px;font-family:Arial,Helvetica,sans-serif;font-size:12px;line-height:1.6;color:#BDBCB2">
<strong style="color:#ffffff">{BRAND_LINE}</strong><br>LumioFlow is built by Kuriq Technologies. {prefs}{kuriq}</td></tr>
</table></td></tr></table></body></html>"""


def paragraphs_html(paragraphs: list[str]) -> str:
    return "".join(f'<tr><td style="padding:0 0 14px;font-size:15px;line-height:1.6;color:#2A2A26">{p}</td></tr>' for p in paragraphs)


def _build_message(to: str, subject: str, html_body: str, text_body: str,
                   attachments: list[tuple[str, bytes, str]] | None = None) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = formataddr((_cfg("EMAIL_FROM_NAME", "LumioFlow by Kuriq Technologies"), sender_address()))
    msg["To"], msg["Subject"] = to, subject
    msg["Reply-To"] = _cfg("EMAIL_REPLY_TO", "support@lumioflow.io")
    msg["Message-ID"] = make_msgid(domain=sender_address().split("@")[-1])
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")
    for filename, data, mime in attachments or []:
        maintype, subtype = mime.split("/", 1)
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=filename)
    return msg


def _send_sync(msg: EmailMessage) -> None:
    host, port = _cfg("SMTP_HOST"), int(_cfg("SMTP_PORT", "587"))
    security = _cfg("SMTP_SECURITY", "ssl" if port == 465 else "starttls").lower()
    smtp_cls = smtplib.SMTP_SSL if security == "ssl" else smtplib.SMTP
    with smtp_cls(host, port, timeout=20) as smtp:
        if security == "starttls":
            smtp.starttls()
        if _cfg("SMTP_USERNAME"):
            smtp.login(_cfg("SMTP_USERNAME"), _cfg("SMTP_PASSWORD"))
        smtp.send_message(msg)


def _text_from(heading: str, paragraphs: list[str], cta_label: str, cta_url: str) -> str:
    import re
    strip = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s))  # noqa: E731
    lines = [strip(heading), "", *[strip(p) for p in paragraphs]]
    if cta_url:
        lines += ["", f"{cta_label}: {cta_url}"]
    return "\n\n".join(lines) + f"\n\n—\n{BRAND_LINE}\nManage email preferences: {app_url()}/dashboard/settings\n"


SUPPRESS_DEFAULT = "example.com,example.org,example.net,test,invalid,localhost,lumioflow.com"
_smtp_lock = asyncio.Semaphore(1)  # one SMTP conversation at a time: bursts triggered "421" throttling


def suppressed(address: str) -> bool:
    """Never send to reserved/test domains (RFC 2606) or a domain we don't own (lumioflow.com)."""
    domain = address.rsplit("@", 1)[-1].lower()
    blocked = [d.strip().lower() for d in _cfg("EMAIL_SUPPRESS_DOMAINS", SUPPRESS_DEFAULT).split(",") if d.strip()]
    return any(domain == d or domain.endswith("." + d) for d in blocked)


async def deliver(user: dict, template: str, dedupe_key: str, subject: str, html_body: str, text_body: str,
                  attachments: list[tuple[str, bytes, str]] | None = None) -> str:
    """Log-then-send with a unique dedupe key. Returns sent | not_configured | failed | duplicate.
    A previous *failed* attempt with the same key is retried; sent/not_configured ones are not."""
    record = {"dedupe_key": dedupe_key, "user_id": user.get("id"), "to": user["email"], "template": template,
              "status": "pending", "created_at": utcnow()}
    try:
        await db.email_log.insert_one(record)
    except DuplicateKeyError:
        claimed = await db.email_log.find_one_and_update(
            {"dedupe_key": dedupe_key, "status": "failed"}, {"$set": {"status": "pending", "retried_at": utcnow()}})
        if not claimed:
            return "duplicate"
    error = ""
    if not is_configured():
        status = "not_configured"
    elif suppressed(user["email"]):
        status = "suppressed"
    else:
        try:
            async with _smtp_lock:
                await asyncio.to_thread(_send_sync, _build_message(user["email"], subject, html_body, text_body, attachments))
            status = "sent"
        except Exception as exc:  # never log credentials — only the exception class
            code = getattr(exc, "smtp_code", None) or getattr(exc, "errno", None)
            error = f"{type(exc).__name__}{f' {code}' if code else ''}"
            logger.error("Email %s failed: %s", template, error)
            status = "failed"
    await db.email_log.update_one({"dedupe_key": dedupe_key}, {"$set": {"status": status, "error": error, "sent_at": utcnow()}})
    return status


async def send_email(user: dict, template: str, dedupe_key: str, attachments: list[tuple[str, bytes, str]] | None = None, **ctx) -> str:
    subject_t, heading_t, paras_t, cta_label, cta_path, category = TEMPLATES[template]
    if category == "trial" and not prefs_of(user)["trial_reminders"]:
        return "skipped"
    values = {"name": html.escape(user.get("name") or "founder"), **{k: html.escape(str(v)) for k, v in ctx.items()}}
    heading, paras = heading_t.format(**values), [p.format(**values) for p in paras_t]
    cta_url = f"{app_url()}{cta_path.format(**values)}" if app_url() else ""
    subject = subject_t.format(**{**values, **{k: str(v) for k, v in ctx.items()}})
    html_body = render_layout(heading, paragraphs_html(paras), cta_label, cta_url, preheader=subject)
    return await deliver(user, template, dedupe_key, subject, html_body, _text_from(heading, paras, cta_label, cta_url), attachments)


def send_in_background(user: dict, template: str, dedupe_key: str, **ctx) -> None:
    """Fire-and-forget for request paths so a slow SMTP server never blocks the user."""
    task = asyncio.create_task(send_email(user, template, dedupe_key, **ctx))
    _pending.add(task)
    task.add_done_callback(_pending.discard)


_pending: set[asyncio.Task] = set()
