"""Trial expiry + access restoration via a real HMAC-signed order.paid webhook.

1. Fresh user -> trialing, paid routes (tasks) work.
2. Directly push subscriptions.trial_end_date into the past (as the briefing instructs) ->
   paid route (GET /api/tasks) returns 402, but /auth/me and /billing/status still work.
3. Create a checkout (startup_foundation, amount 1999900 paise) so a payments record exists,
   then POST a correctly HMAC-signed order.paid webhook -> subscription active, paid routes work.
4. Replay the identical webhook -> must not extend subscription_end_date again.
"""
import hashlib
import hmac
import os
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from dotenv import load_dotenv
from pymongo import MongoClient

from tests.helpers import make_test_password, rand_suffix

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))


def _sig(secret: str, msg: bytes) -> str:
    return hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()


def _mongo():
    return MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


@pytest.fixture
def expired_trial_user(client: httpx.Client):
    email = f"tscheck-expiry-{rand_suffix()}@example.com"
    password = make_test_password()
    r = client.post("/auth/register", json={"email": email, "name": "Expiry Check", "password": password})
    assert r.status_code == 201, r.text
    user_id = r.json()["user"]["id"]
    proj = client.post("/projects", json={"name": f"tscheck-expiry-proj-{rand_suffix()}", "stage": "building_startup"})
    assert proj.status_code == 201, proj.text
    yield {"user_id": user_id, "email": email, "project_id": proj.json()["id"]}


def test_trial_expiry_then_webhook_restores_access(client: httpx.Client, expired_trial_user):
    uid = expired_trial_user["user_id"]
    project_id = expired_trial_user["project_id"]

    assert client.get(f"/tasks?project_id={project_id}").status_code == 200

    db = _mongo()
    past = datetime.now(timezone.utc) - timedelta(days=1)
    res = db.subscriptions.update_one({"user_id": uid}, {"$set": {"trial_end_date": past}})
    assert res.matched_count == 1

    r = client.get(f"/tasks?project_id={project_id}")
    assert r.status_code == 402, r.text
    assert client.get("/auth/me").status_code == 200
    status = client.get("/billing/status")
    assert status.status_code == 200
    assert status.json()["has_access"] is False

    client.put("/billing/profile", json={"name": "QA Tester", "company_name": "", "address": "12 MG Road", "city": "Pune", "pin": "411001", "state_code": "27", "gstin": ""})

    checkout = client.post("/billing/checkout", json={"plan_id": "startup_foundation"})
    assert checkout.status_code == 200, checkout.text
    order_id = checkout.json()["order_id"]
    amount = checkout.json()["amount_paise"]
    assert amount >= 1999900  # 19,999 (+ GST when a tax config is active)

    payment_id = f"pay_{rand_suffix()}"
    secret = os.environ["RAZORPAY_WEBHOOK_SECRET"]
    body = (
        '{"event":"order.paid","payload":{"payment":{"entity":{"id":"%s","order_id":"%s",'
        '"amount":%d,"notes":{"user_id":"%s","plan_id":"startup_foundation"}}}}}'
        % (payment_id, order_id, amount, uid)
    ).encode()
    sig = _sig(secret, body)

    wh = httpx.Client(base_url=client.base_url, timeout=30.0)
    resp1 = wh.post("/billing/webhook", content=body, headers={"X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": f"evt-{rand_suffix()}"})
    assert resp1.status_code == 200, resp1.text

    status2 = client.get("/billing/status")
    assert status2.json()["subscription_status"] == "active"
    assert status2.json()["has_access"] is True
    assert client.get(f"/tasks?project_id={project_id}").status_code == 200
    end_date_1 = status2.json()["subscription_end_date"]

    # Replay same event id + payload -> deduped by X-Razorpay-Event-Id, must not extend further.
    resp2 = wh.post("/billing/webhook", content=body, headers={"X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": resp1.request.headers["X-Razorpay-Event-Id"]})
    assert resp2.status_code == 200
    assert resp2.json().get("status") == "duplicate"
    status3 = client.get("/billing/status")
    assert status3.json()["subscription_end_date"] == end_date_1
    wh.close()


def test_webhook_bad_signature_rejected(client: httpx.Client):
    body = b'{"event":"order.paid","payload":{}}'
    r = client.post("/billing/webhook", content=body, headers={"X-Razorpay-Signature": "not-the-real-sig"})
    assert r.status_code == 400
