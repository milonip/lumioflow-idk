"""Real financial formulas computed from user-entered assumptions.

Nothing here is AI-generated: every output is arithmetic on the founder's own
inputs. Currency is display-only; amounts are plain floats.
"""

from typing import Any

SCENARIO_MULTIPLIER = {"pessimistic": 0.7, "base": 1.0, "optimistic": 1.3}

CURRENCIES = ("INR", "USD", "EUR", "GBP")


def _sum_items(items: list[dict]) -> float:
    return round(sum(float(i.get("amount") or 0) for i in items or []), 2)


def unit_economics(assumptions: dict) -> dict:
    revenue = assumptions.get("revenue", {})
    price = float(revenue.get("price") or 0)
    variable = float(assumptions.get("variable_cost_per_customer") or 0)
    gross_margin_per_customer = price - variable
    churn_pct = float(revenue.get("churn_pct") or 0)
    cac = float(assumptions.get("cac") or 0)
    churn_rate = churn_pct / 100.0

    if churn_rate > 0 and gross_margin_per_customer > 0:
        lifetime_months = min(1.0 / churn_rate, 60.0)
        ltv = round(gross_margin_per_customer * lifetime_months, 2)
    else:
        lifetime_months = None
        ltv = None

    ltv_cac = round(ltv / cac, 2) if ltv is not None and cac > 0 else None
    payback = round(cac / gross_margin_per_customer, 1) if cac > 0 and gross_margin_per_customer > 0 else None
    margin_pct = round(gross_margin_per_customer / price * 100, 1) if price > 0 else None
    return {
        "price": round(price, 2),
        "variable_cost_per_customer": round(variable, 2),
        "gross_margin_per_customer": round(gross_margin_per_customer, 2),
        "gross_margin_pct": margin_pct,
        "estimated_lifetime_months": round(lifetime_months, 1) if lifetime_months else None,
        "ltv": ltv,
        "cac": round(cac, 2) if cac else None,
        "ltv_to_cac": ltv_cac,
        "cac_payback_months": payback,
        "note": "LTV uses gross margin per customer divided by monthly churn (capped at 60 months). Enter your own CAC to complete the picture.",
    }


def compute_projections(assumptions: dict, scenario: str = "base") -> dict:
    horizon = int(assumptions.get("horizon_months") or 12)
    horizon = max(1, min(horizon, 36))
    mult = SCENARIO_MULTIPLIER.get(scenario, 1.0)

    revenue_cfg = assumptions.get("revenue", {})
    price = float(revenue_cfg.get("price") or 0)
    new_per_month = float(revenue_cfg.get("new_customers_per_month") or 0) * mult
    churn_pct = float(revenue_cfg.get("churn_pct") or 0)
    customers = float(revenue_cfg.get("active_customers") or 0)
    one_time_units = float(revenue_cfg.get("one_time_units") or 0) * mult
    one_time_price = float(revenue_cfg.get("one_time_price") or 0)

    fixed = _sum_items(assumptions.get("monthly_expenses", []))
    variable_cost = float(assumptions.get("variable_cost_per_customer") or 0)
    startup_costs = assumptions.get("startup_costs", [])
    cash = float(assumptions.get("starting_cash") or 0)

    months: list[dict[str, Any]] = []
    profit_breakeven: int | None = None
    cash_breakeven: int | None = None

    for m in range(1, horizon + 1):
        churned = customers * (churn_pct / 100.0)
        customers = max(0.0, customers - churned + new_per_month)
        subscription_revenue = customers * price
        one_time_revenue = one_time_units * one_time_price
        total_revenue = round(subscription_revenue + one_time_revenue, 2)
        startup_spend = _sum_items([c for c in startup_costs if int(c.get("month") or 0) == m - 1])
        expenses = round(fixed + customers * variable_cost + startup_spend, 2)
        profit = round(total_revenue - expenses, 2)
        cash = round(cash + profit, 2)
        if profit_breakeven is None and profit >= 0:
            profit_breakeven = m
        if cash_breakeven is None and cash >= 0:
            cash_breakeven = m
        months.append(
            {
                "month": m,
                "label": f"M{m}",
                "customers": round(customers, 1),
                "revenue": total_revenue,
                "expenses": expenses,
                "profit": profit,
                "cumulative_cash": cash,
            }
        )

    last = months[-1]
    total_revenue = round(sum(m["revenue"] for m in months), 2)
    total_expenses = round(sum(m["expenses"] for m in months), 2)
    burn = round(_sum_items(assumptions.get("monthly_expenses", [])) + sum(
        float(i.get("amount") or 0) for i in assumptions.get("startup_costs", [])
    ), 2)

    insights: list[str] = []
    if profit_breakeven:
        insights.append(f"Monthly profit turns positive from month {profit_breakeven} in the {scenario} scenario.")
    else:
        insights.append(f"Monthly profit stays negative through month {horizon} in the {scenario} scenario — extend the horizon or cut costs.")
    if cash_breakeven:
        insights.append(f"Cumulative cash recovers to break even by month {cash_breakeven}.")
    elif last["cumulative_cash"] < 0:
        avg_monthly_burn = round(abs(min(0.0, sum(m['profit'] for m in months) / horizon)), 2)
        if avg_monthly_burn > 0:
            insights.append(f"At an average net burn of {avg_monthly_burn:,.0f} per month, plan fundraising or revenue actions early.")
    if last["customers"] > 0:
        insights.append(f"Customer base grows from {months[0]['customers']:,.0f} to {last['customers']:,.0f} by month {horizon} (churn {churn_pct}%/mo applied).")
    insights.append("All figures derive from your own inputs — they are estimates, not forecasts.")

    return {
        "scenario": scenario,
        "currency": assumptions.get("currency", "INR"),
        "horizon_months": horizon,
        "months": months,
        "totals": {
            "revenue": total_revenue,
            "expenses": total_expenses,
            "profit": round(total_revenue - total_expenses, 2),
            "ending_cash": last["cumulative_cash"],
            "startup_costs_total": _sum_items(startup_costs),
            "fixed_monthly_expenses": _sum_items(assumptions.get("monthly_expenses", [])),
        },
        "breakeven": {"profit_month": profit_breakeven, "cash_month": cash_breakeven},
        "unit_economics": unit_economics(assumptions),
        "planned_spend_total": burn,
        "insights": insights,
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
