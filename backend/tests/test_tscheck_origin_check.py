"""Origin-allowlist CSRF defence: cookie-authenticated state-changing requests from a
foreign Origin (even when spoofing X-Forwarded-Host) are rejected with 403, while the
real flow (register -> onboarding -> add task) still works from a trusted origin."""

import os

import httpx

from .helpers import register_user


def test_foreign_origin_post_blocked_even_with_forwarded_host(client: httpx.Client):
    register_user(client, "tscheck-origin")
    r = client.post(
        "/onboarding/complete",
        json={"stage": "building_startup", "project_name": "tscheck-origin-blocked",
              "answers": [{"question_id": "idea", "question": "Q", "answer": "A"}]},
        headers={"Origin": "https://evil.example", "X-Forwarded-Host": "evil.example"},
    )
    assert r.status_code == 403, r.text
    assert "Cross-origin" in r.json()["detail"]


def test_trusted_origin_flow_registers_onboards_and_adds_task(client: httpx.Client, backend_url: str):
    app_origin = os.environ.get("APP_PUBLIC_URL") or os.environ.get("APP_URL") or backend_url
    app_origin = app_origin.strip().strip('"').rstrip("/")
    register_user(client, "tscheck-origin-ok")

    r = client.post(
        "/onboarding/complete",
        json={"stage": "building_startup", "project_name": "tscheck-origin-ok-project",
              "answers": [{"question_id": "idea", "question": "Q", "answer": "A"}]},
        headers={"Origin": app_origin},
    )
    assert r.status_code == 201, r.text
    project_id = r.json()["id"]

    r = client.post(
        "/tasks",
        json={"project_id": project_id, "title": "tscheck-origin-ok-task"},
        headers={"Origin": app_origin},
    )
    assert r.status_code == 201, r.text
    assert r.json()["title"] == "tscheck-origin-ok-task"
