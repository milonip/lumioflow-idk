"""Billing models (mirrored in frontend/src/types.ts)."""

from datetime import datetime

from pydantic import BaseModel, Field


class PlanOut(BaseModel):
    id: str
    name: str
    price_inr: int
    billing: str
    kind: str
    description: str
    access_days: int | None = None
    features: list[str]
    purchasable: bool


class PaymentOut(BaseModel):
    id: str
    plan_id: str
    amount_inr: int
    kind: str
    status: str
    razorpay_payment_id: str | None = None
    created_at: datetime


class BillingStatusOut(BaseModel):
    plan_id: str
    subscription_status: str
    trial_start_date: datetime
    trial_end_date: datetime
    subscription_start_date: datetime | None = None
    subscription_end_date: datetime | None = None
    cancel_at_period_end: bool = False
    payment_status: str | None = None
    has_access: bool
    days_left: int | None
    payments_configured: bool
    razorpay_key_id: str | None
    payments: list[PaymentOut]


class CheckoutIn(BaseModel):
    plan_id: str = Field(min_length=1, max_length=40)


class CheckoutOut(BaseModel):
    key_id: str
    plan_id: str
    amount_paise: int
    order_id: str | None = None
    subscription_id: str | None = None
    name: str
    email: str


class VerifyIn(BaseModel):
    razorpay_payment_id: str = Field(min_length=1, max_length=80)
    razorpay_signature: str = Field(min_length=1, max_length=200)
    razorpay_order_id: str | None = Field(default=None, max_length=80)
    razorpay_subscription_id: str | None = Field(default=None, max_length=80)


class FailedIn(BaseModel):
    razorpay_order_id: str | None = Field(default=None, max_length=80)
    razorpay_subscription_id: str | None = Field(default=None, max_length=80)
    reason: str = Field(default="", max_length=300)


class IntegrationCheck(BaseModel):
    key: str
    label: str
    ok: bool
    detail: str


class IntegrationsOut(BaseModel):
    checks: list[IntegrationCheck]


class AdminActionOut(BaseModel):
    status: str
    message: str


class PlanUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=60)
    price_inr: int | None = Field(default=None, ge=0)
    description: str | None = Field(default=None, max_length=400)
    access_days: int | None = Field(default=None, ge=1, le=3650)
    active: bool | None = None
