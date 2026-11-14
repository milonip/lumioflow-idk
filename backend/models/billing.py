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


class BillingProfile(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    company_name: str = Field(default="", max_length=160)
    address: str = Field(min_length=5, max_length=300)
    city: str = Field(min_length=2, max_length=80)
    pin: str = Field(pattern=r"^[1-9][0-9]{5}$")
    state_code: str = Field(pattern=r"^[0-9]{2}$")
    gstin: str = Field(default="", max_length=15)


class PaymentOut(BaseModel):
    id: str
    plan_id: str
    amount_inr: int
    kind: str
    status: str
    razorpay_payment_id: str | None = None
    total_paise: int | None = None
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
    plan_name: str | None = None
    renewal: str = "none"  # auto_renew | cancelled | manual | none
    next_billing_date: datetime | None = None
    next_payment_paise: int | None = None
    access_until: datetime | None = None
    trial_cancelled: bool = False
    billing_profile: BillingProfile | None = None
    gst_note: str = ""


class InvoiceOut(BaseModel):
    id: str
    number: str
    type: str  # invoice | receipt | credit_note
    mode: str  # test | live
    issued_at: datetime
    plan_id: str
    description: str
    taxable_paise: int
    cgst_paise: int = 0
    sgst_paise: int = 0
    igst_paise: int = 0
    total_paise: int
    razorpay_payment_id: str
    original_invoice: str | None = None


class TaxConfig(BaseModel):
    supplier_legal_name: str = Field(min_length=2, max_length=160)
    supplier_trade_name: str = Field(default="", max_length=160)
    supplier_address: str = Field(min_length=5, max_length=400)
    supplier_state_code: str = Field(pattern=r"^[0-9]{2}$")
    supplier_gstin: str = Field(min_length=15, max_length=15)
    supplier_email: str = Field(default="support@lumioflow.io", max_length=120)
    sac_code: str = Field(default="", pattern=r"^([0-9]{6})?$")
    gst_rate: float | None = Field(default=None, ge=0, le=28)
    prices_exclusive_of_gst: bool = True
    verified: bool = False
    verified_by: str = Field(default="", max_length=120)
    verified_at: datetime | None = None


class CheckoutIn(BaseModel):
    plan_id: str = Field(min_length=1, max_length=40)


class CheckoutOut(BaseModel):
    key_id: str
    plan_id: str
    amount_paise: int
    taxable_paise: int = 0
    gst_paise: int = 0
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
