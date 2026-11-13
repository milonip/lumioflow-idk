"""Weekly Founder Digest + notification preference models."""

from datetime import datetime

from pydantic import BaseModel, Field


class NotificationPrefs(BaseModel):
    weekly_digest: bool = True
    trial_reminders: bool = True
    timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=64)


class DigestTask(BaseModel):
    title: str
    due_date: str | None = None
    priority: str = "medium"
    overdue: bool = False


class GoalProgress(BaseModel):
    horizon: str
    active: int
    done: int


class DigestOut(BaseModel):
    generated_at: datetime
    week_key: str
    project_id: str | None = None
    project_name: str | None = None
    stage: str | None = None
    progress: int = 0
    outstanding: list[DigestTask] = []
    completed: list[DigestTask] = []
    goals: list[GoalProgress] = []
    milestones: list[str] = []
    upcoming: list[DigestTask] = []
    risks: list[str] = []
    next_actions: list[str] = []
    ai_insight: str | None = None
    ai_status: str = "not_configured"  # generated | not_configured | unavailable


class DigestSendOut(BaseModel):
    status: str
    message: str
