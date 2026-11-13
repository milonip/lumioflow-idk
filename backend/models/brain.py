"""Business Brain knowledge-record models."""

from datetime import datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from lib.auth import utcnow

BrainCategory = Literal[
    "idea", "market", "validation", "strategy", "finance", "brand",
    "product", "launch", "decision", "note", "document",
]


class BrainDocCreate(BaseModel):
    project_id: str
    title: str = Field(min_length=1, max_length=160)
    category: BrainCategory = "note"
    content: str = Field(default="", max_length=20000)
    tags: list[str] = Field(default=[], max_length=20)
    source: str = Field(default="user", max_length=40)


class BrainDocUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    category: BrainCategory | None = None
    content: str | None = Field(default=None, max_length=20000)
    tags: list[str] | None = Field(default=None, max_length=20)


class BrainDocOut(BaseModel):
    id: str
    project_id: str
    title: str
    category: str
    content: str
    tags: list[str]
    source: str
    created_at: datetime
    updated_at: datetime


class BrainSearchOut(BaseModel):
    method: Literal["semantic", "keyword"]
    results: list[BrainDocOut]


class BrainSummaryOut(BaseModel):
    total: int
    by_category: dict[str, int]
    recent: list[BrainDocOut]


def new_brain_doc(user_id: str, data: dict) -> dict:
    now = utcnow()
    return {"id": str(uuid4()), "user_id": user_id, **data, "created_at": now, "updated_at": now}
