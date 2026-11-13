"""Shared helpers for tscheck backend tests: cookie-session auth against the live API."""

import random
import string

import httpx


def rand_suffix(n: int = 6) -> str:
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=n))


def register_user(client: httpx.Client, prefix: str = "tscheck") -> dict:
    """Registers a fresh user, returns dict with email, password, client is cookie-authed."""
    email = f"{prefix}-{rand_suffix()}@lumioflow.com"
    password = "password123"
    resp = client.post(
        "/auth/register",
        json={"email": email, "name": "TS Check", "password": password},
    )
    assert resp.status_code == 201, f"register failed: {resp.status_code} {resp.text}"
    return {"email": email, "password": password, "user": resp.json()["user"]}
