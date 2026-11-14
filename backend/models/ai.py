"""AI Co-Founder models."""

from datetime import datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from lib.auth import utcnow


class ChatIn(BaseModel):
    project_id: str
    conversation_id: str | None = None
    message: str = Field(min_length=1, max_length=8000)


class MessageOut(BaseModel):
    id: str
    conversation_id: str
    role: Literal["user", "assistant"]
    content: str
    provider: str
    created_at: datetime


class ConversationOut(BaseModel):
    id: str
    project_id: str
    title: str
    created_at: datetime
    updated_at: datetime


class ChatOut(BaseModel):
    conversation: ConversationOut
    user_message: MessageOut
    assistant_message: MessageOut


class AiStatusOut(BaseModel):
    provider: str
    mode: Literal["connected", "configured_unverified", "not_configured", "error", "demo"]
    last_test_at: datetime | None = None
    last_test_results: dict | None = None
    base_url: str | None
    models: dict
    setup_instructions: str


class AiUsageRow(BaseModel):
    key: str
    calls: int
    tokens: int
    est_cost_usd: float
    errors: int


class AiUsageOut(BaseModel):
    days: int
    by_feature: list[AiUsageRow]
    by_model: list[AiUsageRow]
    by_user: list[AiUsageRow] = []
    month_tokens: int
    user_monthly_token_limit: int
    daily_budget_usd: float
    today_cost_usd: float


def new_conversation(user_id: str, project_id: str, title: str) -> dict:
    now = utcnow()
    return {"id": str(uuid4()), "user_id": user_id, "project_id": project_id, "title": title, "created_at": now, "updated_at": now}


def new_message(conversation_id: str, project_id: str, user_id: str, role: str, content: str, provider: str) -> dict:
    return {
        "id": str(uuid4()),
        "conversation_id": conversation_id,
        "project_id": project_id,
        "user_id": user_id,
        "role": role,
        "content": content,
        "provider": provider,
        "created_at": utcnow(),
    }
