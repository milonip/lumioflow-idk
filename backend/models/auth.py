"""Auth models."""

from datetime import datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, EmailStr, Field

from lib.auth import utcnow


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    onboarding_completed: bool = False
    created_at: datetime
    is_admin: bool = False
    active_project_id: str | None = None


class RegisterIn(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str
    password: str = Field(min_length=8, max_length=128)


class PasswordChangeIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class ProfileUpdateIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class MessageOut(BaseModel):
    message: str


class AuthOut(BaseModel):
    user: UserOut


def new_user_doc(email: str, name: str, password_hash: str) -> dict:
    return {
        "id": str(uuid4()),
        "email": email.lower(),
        "name": name,
        "password_hash": password_hash,
        "onboarding_completed": False,
        "created_at": utcnow(),
    }


class ActiveProjectIn(BaseModel):
    project_id: str = Field(min_length=1, max_length=64)


class SessionOut(BaseModel):
    id: str
    created_at: datetime
    last_seen_at: datetime
    ip: str
    user_agent: str
    current: bool


class SignInOut(BaseModel):
    at: datetime
    ip: str
    user_agent: str
    method: str


class LoginActivityOut(BaseModel):
    sessions: list[SessionOut]
    recent_sign_ins: list[SignInOut]
