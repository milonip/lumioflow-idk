"""Auth flow: register -> me -> logout -> login -> forgot/reset -> login with new pw."""

import httpx
from tests.helpers import make_test_password

from .helpers import rand_suffix


def mint_reset_token(email: str) -> str:
    import hashlib
    import os
    import secrets
    from datetime import datetime, timedelta, timezone

    from dotenv import load_dotenv
    from pymongo import MongoClient

    load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    user = db.users.find_one({"email": email})
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    db.password_resets.insert_one({"id": hashlib.sha256(token.encode()).hexdigest(), "user_id": user["id"],
                                   "created_at": now, "expires_at": now + timedelta(minutes=30), "used": False})
    return token


def test_register_me_logout_login(client: httpx.Client):
    email = f"tscheck-auth-{rand_suffix()}@lumioflow.com"
    password = make_test_password()

    r = client.post("/auth/register", json={"email": email, "name": "Auth Check", "password": password})
    assert r.status_code == 201, r.text
    assert r.json()["user"]["email"] == email

    r = client.get("/auth/me")
    assert r.status_code == 200, r.text
    assert r.json()["email"] == email

    r = client.post("/auth/logout")
    assert r.status_code == 200, r.text

    r = client.get("/auth/me")
    assert r.status_code == 401

    r = client.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["email"] == email

    r = client.get("/auth/me")
    assert r.status_code == 200


def test_forgot_reset_password_flow(client: httpx.Client):
    email = f"tscheck-auth-reset-{rand_suffix()}@lumioflow.com"
    old_password = make_test_password()
    new_password = make_test_password()

    r = client.post("/auth/register", json={"email": email, "name": "Reset Check", "password": old_password})
    assert r.status_code == 201, r.text
    client.post("/auth/logout")

    r = client.post("/auth/forgot", json={"email": email})
    assert r.status_code == 200, r.text
    assert "reset_token" not in r.json(), "reset tokens must only ever be delivered by email"

    # Simulate the emailed link: mint a token the same way the backend does (hash stored, raw in link).
    token = mint_reset_token(email)

    r = client.post("/auth/reset", json={"token": token, "password": new_password})
    assert r.status_code == 200, r.text

    # old password should now fail
    r = client.post("/auth/login", json={"email": email, "password": old_password})
    assert r.status_code in (400, 401), f"old password should be rejected: {r.text}"

    # new password should work
    r = client.post("/auth/login", json={"email": email, "password": new_password})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["email"] == email
