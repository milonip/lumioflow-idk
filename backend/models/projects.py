"""Project + onboarding models."""

from datetime import datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from lib.auth import utcnow

Stage = Literal["exploring_idea", "building_startup", "running_business", "exploring_entrepreneurship"]

PROJECT_STATUSES = ("active", "paused", "archived")


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=2000)
    stage: Stage = "exploring_idea"


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=2000)
    stage: Stage | None = None
    status: Literal["active", "paused", "archived"] | None = None


class ProjectOut(BaseModel):
    id: str
    name: str
    description: str
    stage: str
    status: str
    owner_id: str
    created_at: datetime
    updated_at: datetime


class OnboardingAnswer(BaseModel):
    question: str = Field(min_length=1, max_length=300)
    answer: str = Field(min_length=1, max_length=4000)


class OnboardingCompleteIn(BaseModel):
    stage: Stage
    project_name: str = Field(min_length=1, max_length=80)
    answers: list[OnboardingAnswer] = Field(min_length=1)
    project_id: str | None = None  # set when editing an existing project's answers


class OnboardingOut(BaseModel):
    id: str
    project_id: str
    stage: str
    answers: list[OnboardingAnswer]
    created_at: datetime
    updated_at: datetime


def new_project_doc(owner_id: str, name: str, description: str, stage: str) -> dict:
    now = utcnow()
    return {
        "id": str(uuid4()),
        "owner_id": owner_id,
        "name": name,
        "description": description,
        "stage": stage,
        "status": "active",
        "created_at": now,
        "updated_at": now,
    }
