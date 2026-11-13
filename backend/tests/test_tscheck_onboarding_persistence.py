"""Onboarding: stage-branching answers saved to DB, project created, fetchable after."""

import httpx
from tests.helpers import make_test_password

from .helpers import rand_suffix


def test_onboarding_complete_persists_stage_and_answers(client: httpx.Client):
    email = f"tscheck-onb-{rand_suffix()}@lumioflow.com"
    r = client.post("/auth/register", json={"email": email, "name": "Onb Check", "password": make_test_password()})
    assert r.status_code == 201, r.text

    project_name = f"tscheck-onb-proj-{rand_suffix()}"
    payload = {
        "stage": "building_startup",
        "project_name": project_name,
        "answers": [
            {"question": "What is your startup idea?", "answer": "tscheck answer idea"},
            {"question": "Who is your target customer?", "answer": "tscheck answer customer"},
        ],
    }
    r = client.post("/onboarding/complete", json=payload)
    assert r.status_code == 201, r.text
    project = r.json()
    assert project["name"] == project_name
    assert project["stage"] == "building_startup"
    project_id = project["id"]

    # me should now show onboarding_completed true
    r = client.get("/auth/me")
    assert r.status_code == 200, r.text
    assert r.json()["onboarding_completed"] is True

    # onboarding answers fetchable by project id
    r = client.get(f"/onboarding/{project_id}")
    assert r.status_code == 200, r.text
    data = r.json()
    answers = data.get("answers", data)
    assert "tscheck answer idea" in str(answers), f"answers not persisted: {data}"
