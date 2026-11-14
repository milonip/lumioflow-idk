"""Login activity: Settings -> Active sessions / Recent sign-ins. A second login creates a
second session; revoke-others kills it (its /auth/me -> 401) while current stays signed in;
logout-everywhere clears all sessions."""
import httpx

from tests.helpers import make_test_password, rand_suffix

BACKEND_URL = __import__("os").environ.get("BACKEND_URL", "http://localhost:8001")
API_URL = f"{BACKEND_URL}/api"


def _register(email: str, password: str) -> httpx.Client:
    c = httpx.Client(base_url=API_URL, timeout=30.0)
    r = c.post("/auth/register", json={"email": email, "name": "TS Sessions", "password": password})
    assert r.status_code == 201, r.text
    return c


def test_second_login_session_and_revoke(client: httpx.Client):
    email = f"tscheck-sess-{rand_suffix()}@example.com"
    password = make_test_password()
    first = _register(email, password)

    activity = first.get("/auth/sessions")
    assert activity.status_code == 200
    assert len(activity.json()["sessions"]) == 1
    assert activity.json()["sessions"][0]["current"] is True

    # second "browser" logs in with the same creds -> second session
    second = httpx.Client(base_url=API_URL, timeout=30.0)
    login2 = second.post("/auth/login", json={"email": email, "password": password})
    assert login2.status_code == 200, login2.text
    assert second.get("/auth/me").status_code == 200

    activity2 = first.get("/auth/sessions")
    assert len(activity2.json()["sessions"]) == 2
    assert len(activity2.json()["recent_sign_ins"]) >= 2

    # sign out other sessions from the first (current) client
    revoke = first.post("/auth/sessions/revoke-others")
    assert revoke.status_code == 200, revoke.text

    # second client is now logged out; first stays signed in
    assert second.get("/auth/me").status_code == 401
    assert first.get("/auth/me").status_code == 200
    assert len(first.get("/auth/sessions").json()["sessions"]) == 1

    # sign out everywhere clears the current session too
    out = first.post("/auth/logout-everywhere")
    assert out.status_code == 200, out.text
    assert first.get("/auth/me").status_code == 401

    first.close()
    second.close()
