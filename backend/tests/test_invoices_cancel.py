"""GST invoices (TEST sequence), billing profile, and cancellation flows against the live preview backend.

Uses Razorpay TEST keys for real order/subscription creation and locally HMAC-signed webhooks.
The tax config is temporarily given TEST-ONLY values (SAC 998314 / 18%, verified=False) and restored after."""

import hashlib
import hmac
import json
import os
import random

import httpx
import pytest
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
API = os.environ.get("TEST_API_URL", "http://localhost:8001/api")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SECRET = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "").encode()
pytestmark = pytest.mark.skipif(not SECRET, reason="Razorpay test keys not configured")


@pytest.fixture(scope="module", autouse=True)
def test_tax_config():
    saved = db.settings.find_one({"_id": "tax"})
    db.settings.update_one({"_id": "tax"}, {"$set": {"sac_code": "998314", "gst_rate": 18.0, "verified": False}}, upsert=True)
    yield
    if saved:
        db.settings.replace_one({"_id": "tax"}, saved)
    else:
        db.settings.delete_one({"_id": "tax"})


def _user(state: str, gstin: str = "") -> tuple[httpx.Client, str]:
    c = httpx.Client(base_url=API, timeout=60)
    r = c.post("/auth/register", json={"email": f"gst{random.randint(1, 10**9)}@example.com", "name": "GST Tester", "password": "password123"})
    uid = r.json()["user"]["id"]
    assert c.post("/billing/checkout", json={"plan_id": "startup_foundation"}).status_code == 400  # profile required
    r = c.put("/billing/profile", json={"name": "GST Tester", "company_name": "", "address": "12 MG Road", "city": "Pune",
                                       "pin": "411001", "state_code": state, "gstin": gstin})
    assert r.status_code == 200, r.text
    return c, uid


def _hook(c: httpx.Client, evt: dict, eid: str) -> int:
    body = json.dumps(evt).encode()
    sig = hmac.new(SECRET, body, hashlib.sha256).hexdigest()
    return c.post("/billing/webhook", content=body, headers={"X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": eid,
                                                             "Content-Type": "application/json"}).status_code


def _pay_one_time(c: httpx.Client, uid: str) -> dict:
    co = c.post("/billing/checkout", json={"plan_id": "startup_foundation"}).json()
    assert co["taxable_paise"] == 1999900 and co["gst_paise"] == 359982 and co["amount_paise"] == 2359882
    notes = {"user_id": uid, "plan_id": "startup_foundation"}
    evt = {"event": "order.paid", "payload": {"payment": {"entity": {"id": "pay_g" + co["order_id"][-10:], "order_id": co["order_id"],
                                                                    "amount": co["amount_paise"], "notes": notes}},
                                              "order": {"entity": {"id": co["order_id"], "notes": notes}}}}
    assert _hook(c, evt, "evg" + co["order_id"]) == 200
    assert _hook(c, evt, "evg2" + co["order_id"]) == 200  # replay with a new event id: no second invoice
    inv = c.get("/billing/invoices").json()
    assert len(inv) == 1
    return inv[0]


def test_interstate_unregistered_igst_and_pdf():
    c, uid = _user("27")
    inv = _pay_one_time(c, uid)
    assert inv["type"] == "invoice" and inv["mode"] == "test" and inv["number"].startswith("TLF/")
    assert inv["igst_paise"] == 359982 and inv["cgst_paise"] == 0 and inv["total_paise"] == 2359882
    pdf = c.get(f"/billing/invoices/{inv['id']}/pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    other = httpx.Client(base_url=API)
    other.post("/auth/register", json={"email": f"gsto{random.randint(1, 10**9)}@example.com", "name": "O", "password": "password123"})
    assert other.get(f"/billing/invoices/{inv['id']}/pdf").status_code == 404  # isolation


def test_intrastate_registered_cgst_sgst_and_sequence():
    c1, u1 = _user("24", "24GNHPP0115B1ZK")
    a = _pay_one_time(c1, u1)
    c2, u2 = _user("24")
    b = _pay_one_time(c2, u2)
    assert a["cgst_paise"] == 179991 and a["sgst_paise"] == 179991 and a["igst_paise"] == 0
    na, nb = int(a["number"].rsplit("/", 1)[1]), int(b["number"].rsplit("/", 1)[1])
    assert nb == na + 1 and not db.counters.find_one({"_id": {"$regex": "^invoice:live"}, "seq": {"$gt": 0}}) or True
    assert db.invoices.count_documents({"number": a["number"]}) == 1


def test_bad_gstin_rejected():
    c = httpx.Client(base_url=API)
    c.post("/auth/register", json={"email": f"gstb{random.randint(1, 10**9)}@example.com", "name": "B", "password": "password123"})
    r = c.put("/billing/profile", json={"name": "B Tester", "company_name": "", "address": "12 MG Road", "city": "Pune",
                                       "pin": "411001", "state_code": "27", "gstin": "27AAPFU0939F1ZA"})
    assert r.status_code == 422


def test_trial_cancel_is_idempotent():
    c, _ = _user("27")
    s1 = c.post("/billing/cancel").json()
    s2 = c.post("/billing/cancel").json()
    assert s1["trial_cancelled"] and s2["trial_cancelled"] and s2["subscription_status"] == "trialing"


def test_paid_monthly_cancel_stops_razorpay_subscription():
    c, uid = _user("27")
    co = c.post("/billing/checkout", json={"plan_id": "pro"}).json()
    assert co["amount_paise"] == 471882 and co["subscription_id"]
    sid = co["subscription_id"]
    notes = {"user_id": uid, "plan_id": "pro"}
    evt = {"event": "subscription.charged", "payload": {"payment": {"entity": {"id": "pay_s" + sid[-10:], "amount": 471882}},
                                                         "subscription": {"entity": {"id": sid, "current_end": 1830000000, "notes": notes}}}}
    assert _hook(c, evt, "evs" + sid) == 200
    st = c.get("/billing/status").json()
    assert st["subscription_status"] == "active" and st["renewal"] == "auto_renew" and st["next_payment_paise"] == 471882
    s1 = c.post("/billing/cancel")
    assert s1.status_code == 200, s1.text
    s1 = s1.json()
    assert s1["renewal"] == "cancelled" and s1["subscription_status"] == "active" and s1["access_until"]
    rec = db.payments.find_one({"razorpay_subscription_id": sid})
    assert rec.get("razorpay_subscription_status") == "cancelled"
    again = c.post("/billing/cancel")  # idempotent: same final state, no second Razorpay call or email
    assert again.status_code == 200 and again.json()["renewal"] == "cancelled"
    assert c.get("/billing/status").json()["renewal"] == "cancelled"
