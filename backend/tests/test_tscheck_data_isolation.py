"""Data isolation between users: User B cannot see/access User A's project."""

import httpx
from tests.helpers import make_test_password

from .helpers import rand_suffix


def test_user_b_cannot_access_user_a_project(client: httpx.Client, aclient=None):
    # User A, in one cookie-jar client
    with httpx.Client(base_url=client.base_url, timeout=30.0) as client_a:
        email_a = f"tscheck-iso-a-{rand_suffix()}@lumioflow.com"
        r = client_a.post("/auth/register", json={"email": email_a, "name": "Iso A", "password": make_test_password()})
        assert r.status_code == 201, r.text

        proj_name = f"tscheck-iso-proj-{rand_suffix()}"
        r = client_a.post("/projects", json={"name": proj_name})
        assert r.status_code == 201, r.text
        project_id = r.json()["id"]

        with httpx.Client(base_url=client.base_url, timeout=30.0) as client_b:
            email_b = f"tscheck-iso-b-{rand_suffix()}@lumioflow.com"
            r = client_b.post("/auth/register", json={"email": email_b, "name": "Iso B", "password": make_test_password()})
            assert r.status_code == 201, r.text

            # B's project list must not contain A's project
            r = client_b.get("/projects")
            assert r.status_code == 200, r.text
            b_project_ids = [p["id"] for p in r.json()]
            assert project_id not in b_project_ids, "User B can see User A's project in their list"

            # B fetching A's project directly by id must 404
            r = client_b.get(f"/projects/{project_id}")
            assert r.status_code == 404, f"expected 404 isolating A's project from B, got {r.status_code}: {r.text}"

        # sanity: A can still access own project
        r = client_a.get(f"/projects/{project_id}")
        assert r.status_code == 200, r.text
