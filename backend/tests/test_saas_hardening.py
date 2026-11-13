"""SaaS hardening tests: trial lifecycle (injected clock), payment signatures,
idempotent activation/webhooks, AI routing/retries (mock transport), access control."""

import asyncio
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from tests.helpers import make_test_password, rand_suffix

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


# ---------------------------------------------------------------- lifecycle --
def test_trial_is_exactly_30_days_and_expires_on_backend_clock():
    from lib.subscription import compute_status, new_subscription
    sub = new_subscription("u1", T0)
    assert sub["trial_end_date"] - sub["trial_start_date"] == timedelta(days=30)
    assert compute_status(sub, T0 + timedelta(days=29, hours=23)) == "trialing"
    assert compute_status(sub, T0 + timedelta(days=30)) == "expired"


def test_active_subscription_grace_and_cancellation():
    from lib.subscription import RENEWAL_GRACE, compute_status
    end = T0 + timedelta(days=31)
    sub = {"subscription_status": "active", "subscription_end_date": end, "cancel_at_period_end": False}
    assert compute_status(sub, end + RENEWAL_GRACE - timedelta(seconds=1)) == "active"
    assert compute_status(sub, end + RENEWAL_GRACE) == "expired"
    assert compute_status({**sub, "cancel_at_period_end": True}, end + RENEWAL_GRACE) == "cancelled"
    assert compute_status({"subscription_status": "suspended"}, T0) == "suspended"


# --------------------------------------------------------------- signatures --
def _sig(secret: str, msg: bytes) -> str:
    return hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()


def test_signature_verification(monkeypatch):
    from lib import payments
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_dummy")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "unit-test-secret")
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", "unit-test-webhook")
    assert payments.verify_order_signature("order_1", "pay_1", _sig("unit-test-secret", b"order_1|pay_1"))
    assert not payments.verify_order_signature("order_1", "pay_1", "forged")
    assert payments.verify_subscription_signature("pay_1", "sub_1", _sig("unit-test-secret", b"pay_1|sub_1"))
    assert not payments.verify_subscription_signature("pay_1", "sub_2", _sig("unit-test-secret", b"pay_1|sub_1"))
    body = b'{"event":"order.paid"}'
    assert payments.verify_webhook_signature(body, _sig("unit-test-webhook", body))
    assert not payments.verify_webhook_signature(body + b" ", _sig("unit-test-webhook", body))


def test_unconfigured_payments_never_verify(monkeypatch):
    from lib import payments
    monkeypatch.delenv("RAZORPAY_KEY_SECRET", raising=False)
    monkeypatch.delenv("RAZORPAY_WEBHOOK_SECRET", raising=False)
    assert not payments.verify_order_signature("o", "p", _sig("", b"o|p"))
    assert not payments.verify_webhook_signature(b"{}", _sig("", b"{}"))


# ------------------------------------------- activation idempotency (real DB) --
def test_activation_and_webhooks_are_idempotent():
    async def scenario():
        from lib.auth import utcnow
        from lib.db import db
        from lib.plans import seed_plans
        from lib.subscription import new_subscription
        from routers.billing import _activate, handle_event
        await seed_plans()
        uid = f"test-{rand_suffix()}"
        await db.users.insert_one({"id": uid, "email": f"{uid}@lumioflow.com", "name": "Idem", "created_at": utcnow()})
        sub = new_subscription(uid, utcnow() - timedelta(days=40))
        sub["subscription_status"] = "expired"
        await db.subscriptions.insert_one(sub)
        order = f"order_{rand_suffix()}"
        await db.payments.insert_one({"id": order, "user_id": uid, "plan_id": "startup_foundation", "kind": "one_time",
                                      "status": "created", "razorpay_order_id": order, "amount_inr": 19999, "created_at": utcnow()})
        pay = f"pay_{rand_suffix()}"
        first = await _activate(uid, "startup_foundation", pay, {"user_id": uid, "razorpay_order_id": order}, None, "checkout")
        s1 = await db.subscriptions.find_one({"user_id": uid})
        # Same payment again via webhook: must not extend access a second time.
        await handle_event({"event": "order.paid", "payload": {"payment": {"entity": {
            "id": pay, "order_id": order, "amount": 1999900, "notes": {"user_id": uid, "plan_id": "startup_foundation"}}}}})
        second = await _activate(uid, "startup_foundation", pay, {"user_id": uid, "razorpay_order_id": order}, None, "checkout")
        s2 = await db.subscriptions.find_one({"user_id": uid})
        paid = await db.payments.find_one({"razorpay_order_id": order})
        # Recurring: subscription.charged sets the period end from Razorpay's current_end.
        end_ts = int((utcnow() + timedelta(days=30)).timestamp())
        # Unknown subscription (no LumioFlow payment record) must be ignored.
        await handle_event({"event": "subscription.charged", "payload": {
            "payment": {"entity": {"id": f"pay_{rand_suffix()}"}},
            "subscription": {"entity": {"id": "sub_unknown", "current_end": end_ts, "notes": {"user_id": uid, "plan_id": "pro"}}}}})
        s_unknown = await db.subscriptions.find_one({"user_id": uid})
        assert s_unknown["plan_id"] == "startup_foundation"
        await db.payments.insert_one({"id": "sub_x_rec", "user_id": uid, "plan_id": "pro", "kind": "recurring", "status": "created",
                                      "razorpay_subscription_id": "sub_x", "amount_inr": 3999, "created_at": utcnow()})
        await handle_event({"event": "subscription.charged", "payload": {
            "payment": {"entity": {"id": f"pay_{rand_suffix()}"}},
            "subscription": {"entity": {"id": "sub_x", "current_end": end_ts, "notes": {"user_id": uid, "plan_id": "pro"}}}}})
        s3 = await db.subscriptions.find_one({"user_id": uid})
        for c in ("users", "subscriptions", "payments", "subscription_events"):
            await db[c].delete_many({"user_id": uid} if c != "users" else {"id": uid})
        return first, second, s1, s2, paid, s3, end_ts

    first, second, s1, s2, paid, s3, end_ts = asyncio.run(scenario())
    assert first is True and second is False
    assert s1["subscription_status"] == "active" and s1["plan_id"] == "startup_foundation"
    assert s1["subscription_end_date"] == s2["subscription_end_date"]  # not extended twice
    assert (s1["subscription_end_date"] - s1["subscription_start_date"]).days == 365  # one-time access period
    assert paid["status"] == "paid"
    assert s3["plan_id"] == "pro" and int(s3["subscription_end_date"].replace(tzinfo=timezone.utc).timestamp()) == end_ts


# ----------------------------------------------------------------------- AI --
def _configure_ai(monkeypatch):
    from ai import config
    monkeypatch.setattr(config, "PROVIDER", "openai_compatible")
    monkeypatch.setattr(config, "BASE_URL", "https://ai.test.invalid/v1")
    monkeypatch.setattr(config, "API_KEY", "k")
    monkeypatch.setattr(config, "MAX_RETRIES", 2)
    monkeypatch.setattr(config, "ROUTES", {"chat": "qwen-test", "analysis": "deepseek-test", "embeddings": "bge-test"})


def test_ai_model_routing_and_retries(monkeypatch):
    from ai.providers import OpenAICompatibleProvider
    _configure_ai(monkeypatch)
    seen, calls = [], {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        body = json.loads(request.content)
        seen.append(body.get("model"))
        if calls["n"] == 1:
            return httpx.Response(503)  # transient → retried
        if request.url.path.endswith("/embeddings"):
            return httpx.Response(200, json={"data": [{"embedding": [0.1, 0.2]}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": "OK"}}], "usage": {"total_tokens": 3}})

    async def run():
        p = OpenAICompatibleProvider(httpx.MockTransport(handler))
        chat = await p.complete("chat", "s", "u")
        analysis = await p.complete("analysis", "s", "u")
        vec = await p.embed(["x"])
        return chat, analysis, vec

    monkeypatch.setattr("asyncio.sleep", lambda *_: asyncio.sleep(0) if False else _noop())
    chat, analysis, vec = asyncio.run(run())
    assert chat[2] == "qwen-test" and analysis[2] == "deepseek-test"
    assert seen == ["qwen-test", "qwen-test", "deepseek-test", "bge-test"]
    assert chat[1]["total_tokens"] == 3 and vec == [[0.1, 0.2]]


async def _noop():
    return None


def test_ai_gives_up_with_honest_error(monkeypatch):
    from ai.providers import AIError, OpenAICompatibleProvider
    _configure_ai(monkeypatch)
    monkeypatch.setattr("asyncio.sleep", lambda *_: _noop())
    p = OpenAICompatibleProvider(httpx.MockTransport(lambda r: httpx.Response(500)))
    with pytest.raises(AIError, match="temporarily unavailable"):
        asyncio.run(p.complete("chat", "s", "u"))


def test_unconfigured_ai_raises_not_configured(monkeypatch):
    from ai import config
    from ai.providers import AINotConfigured, get_provider
    monkeypatch.setattr(config, "PROVIDER", "")
    with pytest.raises(AINotConfigured, match="AI_PROVIDER"):
        get_provider()


def test_demo_chat_reply_all_branches():
    from ai.demo_generators import chat_reply
    for msg in ("pricing?", "launch plan", "validate idea", "raise funds", "something else entirely"):
        out = chat_reply("P", "exploring_idea", ["t"], msg)
        assert out and "Demo" in out


def test_json_extraction_handles_reasoning_block():
    from ai.providers import extract_json
    assert extract_json('<think>hmm {"x":0}</think>\n```json\n{"a": 1}\n```') == {"a": 1}


# --------------------------------------------- live server: access control --
def test_trial_user_access_and_tamper_resistance(client: httpx.Client):
    email = f"saas-{rand_suffix()}@lumioflow.com"
    r = client.post("/auth/register", json={"email": email, "name": "Saas", "password": make_test_password()})
    assert r.status_code == 201
    st = client.get("/billing/status").json()
    assert st["subscription_status"] == "trialing" and st["has_access"] and st["days_left"] == 30
    assert client.get("/projects").status_code == 200
    # No endpoint accepts client-supplied status; a forged verify is rejected.
    assert client.post("/billing/verify", json={"razorpay_payment_id": "pay_x", "razorpay_order_id": "order_x",
                                               "razorpay_signature": "forged"}).status_code == 400
    assert client.patch("/auth/profile", json={"name": "x", "subscription_status": "active"}).status_code == 200
    assert client.get("/billing/status").json()["subscription_status"] == "trialing"
    assert client.get("/admin/overview").status_code == 403
    assert client.post("/billing/webhook", content=b"{}", headers={"X-Razorpay-Signature": "bad"}).status_code == 400


def test_unauthenticated_requests_rejected(client: httpx.Client):
    for path in ("/projects", "/billing/status", "/admin/overview", "/tasks?project_id=x"):
        assert client.get(path).status_code == 401, path
    assert client.post("/cron/trial-reminders", json={}).status_code == 401
