"""Financials: real formulas on user inputs, INR default, currency switchable."""

import httpx
from tests.helpers import make_test_password

from .helpers import rand_suffix


def _setup_project(client: httpx.Client) -> str:
    email = f"tscheck-fin-{rand_suffix()}@lumioflow.com"
    r = client.post("/auth/register", json={"email": email, "name": "Fin Check", "password": make_test_password()})
    assert r.status_code == 201, r.text

    r = client.post("/projects", json={"name": f"tscheck-fin-proj-{rand_suffix()}"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_default_currency_is_inr(client: httpx.Client):
    project_id = _setup_project(client)
    r = client.get(f"/financials/{project_id}/assumptions")
    assert r.status_code == 200, r.text
    assert r.json()["currency"] == "INR"


def test_m1_revenue_and_expenses_formula(client: httpx.Client):
    project_id = _setup_project(client)

    payload = {
        "currency": "INR",
        "revenue": {
            "model": "subscription",
            "price": 999,
            "active_customers": 0,
            "new_customers_per_month": 10,
            "churn_pct": 0,
        },
        "monthly_expenses": [{"name": "Fixed", "amount": 20000, "month": 0}],
    }
    r = client.put(f"/financials/{project_id}/assumptions", json=payload)
    assert r.status_code == 200, r.text
    assert r.json()["currency"] == "INR"

    r = client.get(f"/financials/{project_id}/projections")
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["currency"] == "INR"
    m1 = data["months"][0]
    assert m1["month"] == 1
    assert m1["revenue"] == 9990, f"expected M1 revenue 9990, got {m1['revenue']}"
    assert m1["expenses"] == 20000, f"expected M1 expenses 20000, got {m1['expenses']}"


def test_currency_switch_to_usd_persists(client: httpx.Client):
    project_id = _setup_project(client)

    r = client.put(f"/financials/{project_id}/assumptions", json={"currency": "USD"})
    assert r.status_code == 200, r.text
    assert r.json()["currency"] == "USD"

    r = client.get(f"/financials/{project_id}/assumptions")
    assert r.status_code == 200, r.text
    assert r.json()["currency"] == "USD"

    r = client.get(f"/financials/{project_id}/projections")
    assert r.status_code == 200, r.text
    assert r.json()["currency"] == "USD"
