"""Password hashing + cookie sessions. Sessions live in Mongo (30-day expiry),
delivered as an httpOnly cookie — tokens never appear in JSON bodies."""

import secrets
import uuid
from datetime import datetime, timedelta, timezone

from passlib.context import CryptContext
from fastapi import HTTPException, Request, Response

from lib.db import db

pwd_ctx = CryptContext(schemes=["pbkdf2_sha256"], pbkdf2_sha256__rounds=29_000)

SESSION_COOKIE = "lumio_session"
SESSION_TTL = timedelta(days=30)
RESET_TTL = timedelta(minutes=30)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(password: str) -> str:
    return pwd_ctx.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return pwd_ctx.verify(password, hashed)
    except Exception:
        return False


def _aware(dt: datetime) -> datetime:
    """Motor returns naive datetimes for UTC-stored values — normalise on read."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


async def create_session(user_id: str) -> str:
    token = str(uuid.uuid4())
    now = utcnow()
    await db.sessions.insert_one(
        {
            "id": token,
            "user_id": user_id,
            "created_at": now,
            "expires_at": now + SESSION_TTL,
        }
    )
    return token


async def delete_session(token: str) -> None:
    await db.sessions.delete_one({"id": token})


def set_session_cookie(response: Response, token: str, secure: bool = True) -> None:
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        httponly=True,
        samesite="lax",
        secure=secure,  # True whenever the client connection is https (preview + production)
        max_age=int(SESSION_TTL.total_seconds()),
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE, path="/")


async def get_current_user(request: Request) -> dict | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    session = await db.sessions.find_one({"id": token})
    if not session or _aware(session["expires_at"]) < utcnow():
        return None
    return await db.users.find_one({"id": session["user_id"]})


async def require_user(request: Request) -> dict:
    user = await get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    from ai.service import current_user_id  # local import avoids a cycle
    current_user_id.set(user["id"])
    user["is_admin"] = is_admin_email(user["email"])
    return user


def is_admin_email(email: str) -> bool:
    import os
    admins = {e.strip().lower() for e in (os.environ.get("ADMIN_EMAILS") or "").split(",") if e.strip()}
    return email.lower() in admins


async def require_admin(request: Request) -> dict:
    user = await require_user(request)
    if not user["is_admin"]:
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


async def owned_project(user_id: str, project_id: str) -> dict:
    from fastapi import HTTPException as _HE

    project = await db.projects.find_one({"id": project_id, "owner_id": user_id})
    if not project:
        raise _HE(status_code=404, detail="Project not found")
    return project


def _token_hash(token: str) -> str:
    import hashlib
    return hashlib.sha256(token.encode()).hexdigest()


async def create_reset_token(user_id: str) -> str:
    """Only the SHA-256 of the token is stored; the raw token exists only in the email link."""
    token = secrets.token_urlsafe(32)
    await db.password_resets.insert_one(
        {"id": _token_hash(token), "user_id": user_id, "created_at": utcnow(), "expires_at": utcnow() + RESET_TTL, "used": False}
    )
    return token


async def consume_reset_token(token: str) -> dict | None:
    hashed = _token_hash(token)
    rec = await db.password_resets.find_one_and_update({"id": hashed, "used": False}, {"$set": {"used": True}})
    if not rec or _aware(rec["expires_at"]) < utcnow():
        return None
    return rec
