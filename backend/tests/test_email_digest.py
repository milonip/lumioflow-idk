"""Email + digest: every template renders with Kuriq branding, and the SMTP transport
really delivers a multipart (text + HTML) message to an SMTP server (local sink)."""

import asyncore  # noqa: F401  (py3.11 stdlib; used by smtpd)
import os
import socket
import threading
import warnings
from datetime import datetime, timezone

warnings.filterwarnings("ignore", category=DeprecationWarning)
import smtpd  # noqa: E402

from lib import email as email_lib  # noqa: E402
from lib.digest import is_due, render_digest, week_key  # noqa: E402
from models.digest import DigestOut, DigestTask, GoalProgress  # noqa: E402


class _Sink(smtpd.SMTPServer):
    received: list = []

    def process_message(self, peer, mailfrom, rcpttos, data, **kwargs):
        _Sink.received.append((mailfrom, rcpttos, data))


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_all_templates_render_with_brand():
    os.environ["APP_PUBLIC_URL"] = "https://example.lumioflow.io"
    for name, (subject, heading, paras, label, path, _cat) in email_lib.TEMPLATES.items():
        ctx = {"name": "Asha", "trial_end": "2026-12-01", "plan": "Pro", "reference": "pay_x", "period_end": "2026-12-01", "token": "tok",
               "amount": "4,718.82", "document": "Your GST tax invoice", "number": "TLF/2026-27/0001", "access_until": "01 Dec 2026",
               "device": "Chrome on macOS", "ip": "1.2.3.4", "when": "01 Dec 2026 10:00"}
        html = email_lib.render_layout(heading.format(**ctx), email_lib.paragraphs_html([p.format(**ctx) for p in paras]), label, path.format(**ctx))
        assert "LumioFlow — by Kuriq Technologies" in html, name
        assert "kuriq-logo-on-black.png" in html
        assert subject.format(**ctx)


def test_smtp_transport_delivers_multipart():
    port = _free_port()
    server = _Sink(("127.0.0.1", port), None)
    thread = threading.Thread(target=asyncore.loop, kwargs={"timeout": 0.1, "count": 50}, daemon=True)
    thread.start()
    os.environ.update({"SMTP_HOST": "127.0.0.1", "SMTP_PORT": str(port), "SMTP_SECURITY": "none", "SMTP_USERNAME": "",
                       "EMAIL_FROM": "notifications@lumioflow.io"})
    try:
        msg = email_lib._build_message("founder@example.com", "Hello", "<p>Hi</p>", "Hi")
        email_lib._send_sync(msg)
        thread.join(6)
        assert _Sink.received, "SMTP sink received nothing"
        mailfrom, rcpts, data = _Sink.received[-1]
        raw = data.decode() if isinstance(data, bytes) else data
        assert mailfrom == "notifications@lumioflow.io" and rcpts == ["founder@example.com"]
        assert "LumioFlow by Kuriq Technologies" in raw and "text/html" in raw and "text/plain" in raw
    finally:
        server.close()
        for k in ("SMTP_HOST", "SMTP_PORT", "SMTP_SECURITY"):
            os.environ.pop(k, None)


def test_digest_schedule_and_render():
    user = {"id": "u", "name": "Asha", "email": "a@example.com", "notification_prefs": {"timezone": "Asia/Kolkata", "weekly_digest": True}}
    monday_930_ist = datetime(2026, 11, 16, 4, 0, tzinfo=timezone.utc)  # 09:30 IST, Monday
    sunday = datetime(2026, 11, 15, 4, 0, tzinfo=timezone.utc)
    assert is_due(user, monday_930_ist) and not is_due(user, sunday)
    assert not is_due({**user, "notification_prefs": {"weekly_digest": False}}, monday_930_ist)
    london = {**user, "notification_prefs": {"timezone": "Europe/London", "weekly_digest": True}}
    assert not is_due(london, monday_930_ist) and is_due(london, datetime(2026, 11, 16, 9, 0, tzinfo=timezone.utc))
    assert week_key(monday_930_ist) == "2026-W47"

    d = DigestOut(generated_at=monday_930_ist, week_key="2026-W47", project_name="Chai Co", stage="Building a startup", progress=20,
                  outstanding=[DigestTask(title="Call cafes", due_date="2026-11-01", overdue=True)],
                  goals=[GoalProgress(horizon="monthly", active=1, done=0)], risks=["1 task is overdue."], next_actions=["Validate"])
    subject, html, text = render_digest(user, d)
    assert "Chai Co" in subject and "OVERDUE" in html and "AI insights will appear" in html
    assert "AI insights: not available" in text
