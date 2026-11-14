"""Checkout cancel/failure handling: POST /billing/failed marks a payment 'cancelled' when the
reason is cancelled_by_user, and 'failed' for any other reason."""
import httpx

from tests.helpers import rand_suffix, register_user


def test_failed_endpoint_marks_cancelled_vs_failed(client: httpx.Client):
    register_user(client, prefix="tscheck-failpay")

    client.put("/billing/profile", json={"name": "QA Tester", "company_name": "", "address": "12 MG Road", "city": "Pune", "pin": "411001", "state_code": "27", "gstin": ""})

    checkout1 = client.post("/billing/checkout", json={"plan_id": "startup_foundation"})
    assert checkout1.status_code == 200, checkout1.text
    order1 = checkout1.json()["order_id"]
    assert order1

    r1 = client.post("/billing/failed", json={"razorpay_order_id": order1, "reason": "cancelled_by_user"})
    assert r1.status_code == 200, r1.text
    payments1 = r1.json()["payments"]
    assert len(payments1) == 1
    assert payments1[0]["status"] == "cancelled", payments1[0]

    checkout2 = client.post("/billing/checkout", json={"plan_id": "startup_foundation"})
    assert checkout2.status_code == 200, checkout2.text
    order2 = checkout2.json()["order_id"]

    r2 = client.post("/billing/failed", json={"razorpay_order_id": order2, "reason": "card_declined"})
    assert r2.status_code == 200, r2.text
    payments2 = r2.json()["payments"]
    assert len(payments2) == 2
    newest = sorted(payments2, key=lambda p: p["created_at"])[-1]
    assert newest["status"] == "failed", newest


def test_verify_forged_signature_rejected(client: httpx.Client):
    register_user(client, prefix="tscheck-forgesig")
    client.put("/billing/profile", json={"name": "QA Tester", "company_name": "", "address": "12 MG Road", "city": "Pune", "pin": "411001", "state_code": "27", "gstin": ""})
    checkout = client.post("/billing/checkout", json={"plan_id": "startup_foundation"})
    assert checkout.status_code == 200
    order_id = checkout.json()["order_id"]
    r = client.post("/billing/verify", json={
        "razorpay_order_id": order_id,
        "razorpay_payment_id": f"pay_{rand_suffix()}",
        "razorpay_signature": "totally-forged-signature",
    })
    assert r.status_code == 400, r.text
