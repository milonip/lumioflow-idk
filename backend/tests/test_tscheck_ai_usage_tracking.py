"""AI token/cost tracking: a real cofounder chat call must be reflected in GET /api/ai/usage
(month_tokens > 0, cofounder_chat appears in by_feature) for the user who made the call."""
import httpx

from tests.helpers import rand_suffix, register_user


def test_chat_call_increments_usage(client: httpx.Client):
    register_user(client, prefix="tscheck-aiusage")
    proj = client.post("/projects", json={"name": f"tscheck-aiusage-proj-{rand_suffix()}", "stage": "building_startup"})
    assert proj.status_code == 201, proj.text
    project_id = proj.json()["id"]

    before = client.get("/ai/usage").json()

    chat = client.post("/ai/chat", json={"project_id": project_id, "message": "What's one next step for my startup?"})
    assert chat.status_code == 200, chat.text
    body = chat.json()
    assert body["assistant_message"]["content"]
    assert body["assistant_message"]["provider"], body

    after = client.get("/ai/usage").json()
    assert after["month_tokens"] > before["month_tokens"], (before, after)
    feature_keys = {row["key"] for row in after["by_feature"]}
    assert any("chat" in k or "cofounder" in k for k in feature_keys), feature_keys
    chat_row = next(r for r in after["by_feature"] if "chat" in r["key"] or "cofounder" in r["key"])
    assert chat_row["calls"] >= 1 and chat_row["tokens"] > 0


def test_usage_requires_auth(client: httpx.Client):
    assert client.get("/ai/usage").status_code == 401
