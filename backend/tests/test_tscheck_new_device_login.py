"""New-device login notification: logging in from a device (browser+OS family) never seen
before for this user triggers a 'new_device_login' email_log entry; repeating from the same
device does not create another one."""
import os
import time

import httpx
from dotenv import load_dotenv
from pymongo import MongoClient

from tests.helpers import rand_suffix

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

UA_CHROME_MAC = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36")
UA_FIREFOX_WIN = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:126.0) Gecko/20100101 Firefox/126.0")


def _db():
    return MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def _wait_for_log(db, dedupe_prefix: str, timeout: float = 5.0):
    """new_device_login is sent fire-and-forget; poll briefly for the email_log row to land."""
    deadline = time.time() + timeout
    row = None
    while time.time() < deadline:
        row = db.email_log.find_one({"dedupe_key": {"$regex": f"^{dedupe_prefix}"}, "template": "new_device_login"})
        if row:
            return row
        time.sleep(0.25)
    return row


def test_new_device_login_logs_once_per_device(backend_url):
    api = f"{backend_url}/api"
    db = _db()
    email = f"tscheck-newdevice-{rand_suffix()}@example.com"
    password = "password123"

    with httpx.Client(base_url=api, timeout=30.0, headers={"User-Agent": UA_CHROME_MAC}) as reg_client:
        r = reg_client.post("/auth/register", json={"email": email, "name": "TS Device", "password": password})
        assert r.status_code == 201, r.text
        user_id = r.json()["user"]["id"]

    # Login with a clearly different device (Firefox/Windows vs Chrome/macOS) -> new_device_login
    with httpx.Client(base_url=api, timeout=30.0, headers={"User-Agent": UA_FIREFOX_WIN}) as c1:
        r1 = c1.post("/auth/login", json={"email": email, "password": password})
        assert r1.status_code == 200, r1.text

    row = _wait_for_log(db, f"newdev:{user_id}:")
    assert row is not None, "expected a new_device_login email_log entry for the new device"
    assert row["status"] == "suppressed", row  # @example.com addresses are suppressed by design -> still "attempted"
    first_count = db.email_log.count_documents({"user_id": user_id, "template": "new_device_login"})
    assert first_count == 1, first_count

    # Logging in again from the SAME device should not create a second new_device_login entry.
    with httpx.Client(base_url=api, timeout=30.0, headers={"User-Agent": UA_FIREFOX_WIN}) as c2:
        r2 = c2.post("/auth/login", json={"email": email, "password": password})
        assert r2.status_code == 200, r2.text

    time.sleep(1.5)  # let any (unwanted) background email task finish before asserting the count stayed flat
    second_count = db.email_log.count_documents({"user_id": user_id, "template": "new_device_login"})
    assert second_count == 1, second_count
