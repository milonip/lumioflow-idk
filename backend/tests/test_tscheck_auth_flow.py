"""Auth flow: register -> me -> logout -> login -> forgot/reset -> login with new pw."""

import httpx
from tests.helpers import make_test_password

from .helpers import rand_suffix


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
    token = r.json().get("reset_token")
    assert token, f"expected reset_token in response since email delivery is not configured: {r.text}"

    r = client.post("/auth/reset", json={"token": token, "password": new_password})
    assert r.status_code == 200, r.text

    # old password should now fail
    r = client.post("/auth/login", json={"email": email, "password": old_password})
    assert r.status_code in (400, 401), f"old password should be rejected: {r.text}"

    # new password should work
    r = client.post("/auth/login", json={"email": email, "password": new_password})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["email"] == email
