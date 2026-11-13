"""Real financial formulas computed from user-entered assumptions.

Nothing here is AI-generated: every output is arithmetic on the founder's own
inputs. Currency is display-only; amounts are plain floats.
"""

from typing import Any

SCENARIO_MULTIPLIER = {"pessimistic": 0.7, "base": 1.0, "optimistic": 1.3}

CURRENCIES = ("INR", "USD", "EUR", "GBP")


def _sum_items(items: list[dict]) -> float:
    return round(sum(float(i.get("amount") or 0) for i in items or []), 2)


def _ltv(margin: float, churn_rate: float) -> tuple[float | None, float | None]:
    """(lifetime_months, ltv). Lifetime = 1/churn capped at 60 months."""
    if churn_rate <= 0 or margin <= 0:
        return None, None
    lifetime = min(1.0 / churn_rate, 60.0)
    return lifetime, round(margin * lifetime, 2)


def _ratio(numerator: float | None, denominator: float, digits: int) -> float | None:
    return round(numerator / denominator, digits) if numerator is not None and denominator > 0 else None


def unit_economics(assumptions: dict) -> dict:
    revenue = assumptions.get("revenue", {})
    price = float(revenue.get("price") or 0)
    variable = float(assumptions.get("variable_cost_per_customer") or 0)
    cac = float(assumptions.get("cac") or 0)
    margin = price - variable
    lifetime, ltv = _ltv(margin, float(revenue.get("churn_pct") or 0) / 100.0)
    return {
        "price": round(price, 2),
        "variable_cost_per_customer": round(variable, 2),
        "gross_margin_per_customer": round(margin, 2),
        "gross_margin_pct": round(margin / price * 100, 1) if price > 0 else None,
        "estimated_lifetime_months": round(lifetime, 1) if lifetime else None,
        "ltv": ltv,
        "cac": round(cac, 2) if cac else None,
        "ltv_to_cac": _ratio(ltv, cac, 2),
        "cac_payback_months": round(cac / margin, 1) if cac > 0 and margin > 0 else None,
        "note": "LTV uses gross margin per customer divided by monthly churn (capped at 60 months). Enter your own CAC to complete the picture.",
    }


def _month_row(m: int, customers: float, cfg: dict, startup_costs: list[dict]) -> dict:
    revenue = round(customers * cfg["price"] + cfg["one_time_units"] * cfg["one_time_price"], 2)
    startup_spend = _sum_items([c for c in startup_costs if int(c.get("month") or 0) == m - 1])
    expenses = round(cfg["fixed"] + customers * cfg["variable"] + startup_spend, 2)
    return {"month": m, "label": f"M{m}", "customers": round(customers, 1), "revenue": revenue,
            "expenses": expenses, "profit": round(revenue - expenses, 2)}


def _insights(months: list[dict], scenario: str, horizon: int, churn_pct: float, breakeven: dict) -> list[str]:
    out: list[str] = []
    last = months[-1]
    if breakeven["profit_month"]:
        out.append(f"Monthly profit turns positive from month {breakeven['profit_month']} in the {scenario} scenario.")
    else:
        out.append(f"Monthly profit stays negative through month {horizon} in the {scenario} scenario — extend the horizon or cut costs.")
    if breakeven["cash_month"]:
        out.append(f"Cumulative cash recovers to break even by month {breakeven['cash_month']}.")
    elif last["cumulative_cash"] < 0:
        burn = round(abs(min(0.0, sum(m["profit"] for m in months) / horizon)), 2)
        if burn > 0:
            out.append(f"At an average net burn of {burn:,.0f} per month, plan fundraising or revenue actions early.")
    if last["customers"] > 0:
        out.append(f"Customer base grows from {months[0]['customers']:,.0f} to {last['customers']:,.0f} by month {horizon} (churn {churn_pct}%/mo applied).")
    out.append("All figures derive from your own inputs — they are estimates, not forecasts.")
    return out


def compute_projections(assumptions: dict, scenario: str = "base") -> dict:
    horizon = max(1, min(int(assumptions.get("horizon_months") or 12), 36))
    mult = SCENARIO_MULTIPLIER.get(scenario, 1.0)
    rev = assumptions.get("revenue", {})
    churn_pct = float(rev.get("churn_pct") or 0)
    cfg = {
        "price": float(rev.get("price") or 0),
        "one_time_units": float(rev.get("one_time_units") or 0) * mult,
        "one_time_price": float(rev.get("one_time_price") or 0),
        "fixed": _sum_items(assumptions.get("monthly_expenses", [])),
        "variable": float(assumptions.get("variable_cost_per_customer") or 0),
    }
    new_per_month = float(rev.get("new_customers_per_month") or 0) * mult
    startup_costs = assumptions.get("startup_costs", [])
    customers = float(rev.get("active_customers") or 0)
    cash = float(assumptions.get("starting_cash") or 0)
    months: list[dict[str, Any]] = []
    breakeven: dict[str, int | None] = {"profit_month": None, "cash_month": None}
    for m in range(1, horizon + 1):
        customers = max(0.0, customers * (1 - churn_pct / 100.0) + new_per_month)
        row = _month_row(m, customers, cfg, startup_costs)
        cash = round(cash + row["profit"], 2)
        row["cumulative_cash"] = cash
        if breakeven["profit_month"] is None and row["profit"] >= 0:
            breakeven["profit_month"] = m
        if breakeven["cash_month"] is None and cash >= 0:
            breakeven["cash_month"] = m
        months.append(row)
    total_revenue = round(sum(m["revenue"] for m in months), 2)
    total_expenses = round(sum(m["expenses"] for m in months), 2)
    return {
        "scenario": scenario,
        "currency": assumptions.get("currency", "INR"),
        "horizon_months": horizon,
        "months": months,
        "totals": {
            "revenue": total_revenue, "expenses": total_expenses, "profit": round(total_revenue - total_expenses, 2),
            "ending_cash": months[-1]["cumulative_cash"], "startup_costs_total": _sum_items(startup_costs),
            "fixed_monthly_expenses": cfg["fixed"],
        },
        "breakeven": breakeven,
        "unit_economics": unit_economics(assumptions),
        "planned_spend_total": round(cfg["fixed"] + _sum_items(startup_costs), 2),
        "insights": _insights(months, scenario, horizon, churn_pct, breakeven),
    }


def default_assumptions() -> dict:
    return {
        "currency": "INR",
        "horizon_months": 12,
        "starting_cash": 0,
        "cac": 0,
        "variable_cost_per_customer": 0,
        "scenario": "base",
        "startup_costs": [{"name": "", "amount": 0, "month": 0}],
        "monthly_expenses": [{"name": "", "amount": 0}],
        "revenue": {
            "model": "subscription",
            "price": 0,
            "active_customers": 0,
            "new_customers_per_month": 0,
            "churn_pct": 0,
            "one_time_units": 0,
            "one_time_price": 0,
        },
    }
