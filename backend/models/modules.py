"""Models for the domain modules: Discover, Validate, Strategy, Financials,
Brand & Product, Launch."""

from datetime import datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from lib.auth import utcnow


class ModuleReportBase(BaseModel):
    id: str
    project_id: str
    topic: str
    provider: str
    ai_assisted: bool
    created_at: datetime


# ---------------------------------------------------------------- discover --
class DiscoverRequest(BaseModel):
    project_id: str
    query: str = Field(min_length=3, max_length=400)
    industry: str = Field(default="", max_length=200)


class DiscoverReportOut(ModuleReportBase):
    content: dict


# ---------------------------------------------------------------- validate --
class ValidationRequest(BaseModel):
    project_id: str
    idea: str = Field(min_length=3, max_length=600)
    customer: str = Field(default="", max_length=300)
    solution: str = Field(default="", max_length=600)


class ValidationReportOut(ModuleReportBase):
    content: dict


class ExperimentCreate(BaseModel):
    project_id: str
    title: str = Field(min_length=1, max_length=200)
    hypothesis: str = Field(default="", max_length=2000)
    method: str = Field(default="", max_length=2000)
    success_criteria: str = Field(default="", max_length=1000)


class ExperimentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    hypothesis: str | None = Field(default=None, max_length=2000)
    method: str | None = Field(default=None, max_length=2000)
    success_criteria: str | None = Field(default=None, max_length=1000)
    result: str | None = Field(default=None, max_length=4000)
    status: Literal["planned", "running", "validated", "invalidated"] | None = None


class ExperimentOut(BaseModel):
    id: str
    project_id: str
    title: str
    hypothesis: str
    method: str
    success_criteria: str
    result: str
    status: str
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------- strategy --
class StrategyGenerateIn(BaseModel):
    project_id: str
    focus: str = Field(default="", max_length=400)


class StrategyDocUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    content: dict | None = None


class StrategyDocOut(BaseModel):
    id: str
    project_id: str
    title: str
    focus: str
    provider: str
    ai_assisted: bool
    content: dict
    created_at: datetime
    updated_at: datetime


# -------------------------------------------------------------- financials --
class LineItem(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()), max_length=64)
    name: str = Field(default="", max_length=120)
    amount: float = Field(default=0, ge=0)
    month: int = Field(default=0, ge=0, le=36)


class RevenueConfig(BaseModel):
    model: Literal["subscription", "one_time", "hybrid"] = "subscription"
    price: float = Field(default=0, ge=0)
    active_customers: float = Field(default=0, ge=0)
    new_customers_per_month: float = Field(default=0, ge=0)
    churn_pct: float = Field(default=0, ge=0, le=100)
    one_time_units: float = Field(default=0, ge=0)
    one_time_price: float = Field(default=0, ge=0)


class FinancialAssumptionsIn(BaseModel):
    currency: Literal["INR", "USD", "EUR", "GBP"] = "INR"
    horizon_months: int = Field(default=12, ge=1, le=36)
    starting_cash: float = Field(default=0, ge=0)
    cac: float = Field(default=0, ge=0)
    variable_cost_per_customer: float = Field(default=0, ge=0)
    scenario: Literal["pessimistic", "base", "optimistic"] = "base"
    startup_costs: list[LineItem] = Field(default=[], max_length=50)
    monthly_expenses: list[LineItem] = Field(default=[], max_length=50)
    revenue: RevenueConfig = RevenueConfig()


class FinancialAssumptionsOut(FinancialAssumptionsIn):
    project_id: str
    updated_at: datetime


class ProjectionsOut(BaseModel):
    scenario: str
    currency: str
    horizon_months: int
    months: list[dict[str, Any]]
    totals: dict[str, Any]
    breakeven: dict[str, int | None]
    unit_economics: dict[str, Any]
    insights: list[str]
    planned_spend_total: float


# ------------------------------------------------------------------- brand --
class BrandGenerateIn(BaseModel):
    project_id: str
    notes: str = Field(default="", max_length=2000)


class BrandProfileOut(BaseModel):
    id: str
    project_id: str
    data: dict
    provider: str
    updated_at: datetime


class BrandDataUpdate(BaseModel):
    data: dict


class ProductDocCreate(BaseModel):
    project_id: str
    doc_type: Literal["mvp_scope", "prd", "roadmap", "features", "user_stories"]
    title: str = Field(min_length=1, max_length=160)
    content: str = Field(default="", max_length=50000)


class ProductDocUpdate(BaseModel):
    doc_type: Literal["mvp_scope", "prd", "roadmap", "features", "user_stories"] | None = None
    title: str | None = Field(default=None, min_length=1, max_length=160)
    content: str | None = Field(default=None, max_length=50000)


class ProductDocOut(BaseModel):
    id: str
    project_id: str
    doc_type: str
    title: str
    content: str
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------------------ launch --
class LaunchGenerateIn(BaseModel):
    project_id: str
    goal: str = Field(default="", max_length=300)
    window_weeks: int = Field(default=6, ge=1, le=26)


class LaunchPlanOut(BaseModel):
    id: str
    project_id: str
    goal: str
    window_weeks: int
    provider: str
    ai_assisted: bool
    content: dict
    created_at: datetime
    updated_at: datetime


class ChecklistToggleIn(BaseModel):
    item_id: str
    done: bool


# ---------------------------------------------------------------- dashboard --
class DashboardSummaryOut(BaseModel):
    project: dict[str, Any]
    tasks: dict[str, int]
    goals: dict[str, int]
    brain_docs: int
    modules: dict[str, bool]
    progress: int
    milestones: list[dict[str, Any]]
    recent_activity: list[dict[str, Any]]


def now() -> datetime:
    return utcnow()


def new_id() -> str:
    return str(uuid4())
