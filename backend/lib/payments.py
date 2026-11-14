"""Razorpay REST client (httpx) + signature checks. Keys come only from env;
nothing here is ever sent to the browser except the public RAZORPAY_KEY_ID.

Signatures (Razorpay docs):
  order checkout:        HMAC_SHA256(order_id + "|" + payment_id, key_secret)
  subscription checkout: HMAC_SHA256(payment_id + "|" + subscription_id, key_secret)
  webhook:               HMAC_SHA256(raw_body, webhook_secret) == X-Razorpay-Signature
"""

import hashlib
import hmac
import os

import httpx

API = "https://api.razorpay.com/v1"


class PaymentsNotConfigured(Exception):
    pass


class PaymentProviderError(Exception):
    pass


def key_id() -> str | None:
    return (os.environ.get("RAZORPAY_KEY_ID") or "").strip() or None


def _secret() -> str | None:
    return (os.environ.get("RAZORPAY_KEY_SECRET") or "").strip() or None


def webhook_secret() -> str | None:
    return (os.environ.get("RAZORPAY_WEBHOOK_SECRET") or "").strip() or None


def is_configured() -> bool:
    return bool(key_id() and _secret())


def _hmac(secret: str, message: bytes) -> str:
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def verify_order_signature(order_id: str, payment_id: str, signature: str) -> bool:
    secret = _secret()
    return bool(secret) and hmac.compare_digest(_hmac(secret, f"{order_id}|{payment_id}".encode()), signature or "")


def verify_subscription_signature(payment_id: str, subscription_id: str, signature: str) -> bool:
    secret = _secret()
    return bool(secret) and hmac.compare_digest(
        _hmac(secret, f"{payment_id}|{subscription_id}".encode()), signature or ""
    )


def verify_webhook_signature(body: bytes, signature: str) -> bool:
    secret = webhook_secret()
    return bool(secret) and hmac.compare_digest(_hmac(secret, body), signature or "")


async def _request(method: str, path: str, json: dict | None = None) -> dict:
    if not is_configured():
        raise PaymentsNotConfigured()
    try:
        async with httpx.AsyncClient(timeout=20, auth=(key_id(), _secret())) as client:
            res = await client.request(method, f"{API}{path}", json=json)
    except httpx.HTTPError as exc:
        raise PaymentProviderError("Payment provider is unreachable.") from exc
    if res.status_code >= 400:
        raise PaymentProviderError(f"Payment provider error ({res.status_code}).")
    return res.json()


async def create_order(amount_paise: int, receipt: str, notes: dict) -> dict:
    return await _request("POST", "/orders", {"amount": amount_paise, "currency": "INR", "receipt": receipt[:40], "notes": notes})


async def create_subscription(plan_id: str, notes: dict) -> dict:
    # total_count is required by Razorpay; 120 monthly cycles ≈ open-ended until cancelled.
    return await _request("POST", "/subscriptions", {"plan_id": plan_id, "total_count": 120, "customer_notify": 1, "notes": notes})


async def fetch_payment(payment_id: str) -> dict:
    return await _request("GET", f"/payments/{payment_id}")


async def cancel_subscription(subscription_id: str) -> dict:
    return await _request("POST", f"/subscriptions/{subscription_id}/cancel", {"cancel_at_cycle_end": 1})


async def cancel_subscription_now(subscription_id: str) -> dict:
    """Immediate cancellation at Razorpay: no further charges can ever be attempted."""
    return await _request("POST", f"/subscriptions/{subscription_id}/cancel", {"cancel_at_cycle_end": 0})


async def fetch_subscription(subscription_id: str) -> dict:
    return await _request("GET", f"/subscriptions/{subscription_id}")


async def create_plan(name: str, amount_paise: int, description: str) -> dict:
    """Monthly Razorpay plan (used by the admin 'Create Razorpay plans' action)."""
    return await _request("POST", "/plans", {"period": "monthly", "interval": 1, "item": {
        "name": name, "amount": amount_paise, "currency": "INR", "description": description[:200]}})


def webhook_configured() -> bool:
    return bool(webhook_secret())
