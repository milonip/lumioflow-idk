"""Tasks and goals models."""

from datetime import datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from lib.auth import utcnow

Priority = Literal["low", "medium", "high"]
Horizon = Literal["daily", "monthly", "quarterly"]

DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"


class TaskCreate(BaseModel):
    project_id: str
    title: str = Field(min_length=1, max_length=200)
    notes: str = Field(default="", max_length=2000)
    priority: Priority = "medium"
    due_date: str | None = Field(default=None, pattern=DATE_PATTERN)
    module: str = Field(default="dashboard", max_length=40)


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)
    priority: Priority | None = None
    due_date: str | None = Field(default=None, pattern=DATE_PATTERN)
    completed: bool | None = None


class TaskOut(BaseModel):
    id: str
    project_id: str
    title: str
    notes: str
    priority: str
    due_date: str | None = None
    completed: bool
    module: str
    created_at: datetime
    updated_at: datetime


class GoalCreate(BaseModel):
    project_id: str
    horizon: Horizon = "daily"
    title: str = Field(min_length=1, max_length=200)
    target_date: str | None = Field(default=None, pattern=DATE_PATTERN)


class GoalUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    horizon: Horizon | None = None
    target_date: str | None = Field(default=None, pattern=DATE_PATTERN)
    status: Literal["active", "done"] | None = None


class GoalOut(BaseModel):
    id: str
    project_id: str
    horizon: str
    title: str
    target_date: str | None
    status: str
    created_at: datetime
    updated_at: datetime


def new_task_doc(user_id: str, data: dict) -> dict:
    now = utcnow()
    return {
        "id": str(uuid4()),
        "user_id": user_id,
        **data,
        "completed": False,
        "created_at": now,
        "updated_at": now,
    }


def new_goal_doc(user_id: str, data: dict) -> dict:
    now = utcnow()
    return {"id": str(uuid4()), "user_id": user_id, **data, "status": "active", "created_at": now, "updated_at": now}
