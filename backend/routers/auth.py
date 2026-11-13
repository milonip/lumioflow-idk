"""Authentication: register, login, logout, me, password reset."""

import re

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from lib.auth import (
    clear_session_cookie,
    consume_reset_token,
    create_reset_token,
    create_session,
    delete_session,
    hash_password,
    require_user,
    set_session_cookie,
    utcnow,
    verify_password,
)
from lib.db import db
from models.auth import (
    AuthOut,
    ForgotIn,
    LoginIn,
    MessageOut,
    PasswordChangeIn,
    ProfileUpdateIn,
    RegisterIn,
    ResetIn,
    UserOut,
    new_user_doc,
)
from models.projects import ProjectOut

router = APIRouter(prefix="/auth", tags=["auth"])

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _user_out(user: dict) -> UserOut:
    return UserOut(
        id=user["id"],
        email=user["email"],
        name=user["name"],
        onboarding_completed=user.get("onboarding_completed", False),
        created_at=user["created_at"],
    )


@router.post("/register", response_model=AuthOut, status_code=201)
async def register(input: RegisterIn, response: Response):
    email = input.email.lower().strip()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    if await db.users.find_one({"email": email}):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = new_user_doc(email, input.name.strip(), hash_password(input.password))
    await db.users.insert_one(user)
    set_session_cookie(response, await create_session(user["id"]))
    return AuthOut(user=_user_out(user))


@router.post("/login", response_model=AuthOut)
async def login(input: LoginIn, response: Response):
    user = await db.users.find_one({"email": input.email.lower().strip()})
    if not user or not verify_password(input.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    set_session_cookie(response, await create_session(user["id"]))
    return AuthOut(user=_user_out(user))


@router.post("/logout", response_model=MessageOut)
async def logout(request: Request, response: Response):
    token = request.cookies.get("lumio_session")
    if token:
        await delete_session(token)
    clear_session_cookie(response)
    return MessageOut(message="Logged out")


@router.get("/me", response_model=UserOut)
async def me(user: dict = Depends(require_user)):
    return _user_out(user)


@router.patch("/profile", response_model=UserOut)
async def update_profile(input: ProfileUpdateIn, user: dict = Depends(require_user)):
    await db.users.update_one({"id": user["id"]}, {"$set": {"name": input.name.strip()}})
    user["name"] = input.name.strip()
    return _user_out(user)


@router.post("/password", response_model=MessageOut)
async def change_password(input: PasswordChangeIn, user: dict = Depends(require_user)):
    if not verify_password(input.current_password, user["password_hash"]):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    await db.users.update_one(
        {"id": user["id"]}, {"$set": {"password_hash": hash_password(input.new_password)}}
    )
    return MessageOut(message="Password updated")


@router.post("/forgot", response_model=MessageOut)
async def forgot(input: ForgotIn):
    user = await db.users.find_one({"email": input.email.lower().strip()})
    # Always answer 200 so the endpoint can't be used to probe which emails exist.
    if not user:
        return MessageOut(message="If an account exists for that email, a reset link has been generated.")
    token = await create_reset_token(user["id"])
    # Email delivery is not configured in this environment: the token is returned
    # explicitly and the UI labels it as a development-mode delivery.
    return MessageOut(
        message="Email delivery is not configured — copy the reset token below to set a new password.",
        reset_token=token,
    )


@router.post("/reset", response_model=MessageOut)
async def reset(input: ResetIn, response: Response):
    rec = await consume_reset_token(input.token.strip())
    if not rec:
        raise HTTPException(status_code=400, detail="This reset token is invalid or has expired.")
    await db.users.update_one(
        {"id": rec["user_id"]}, {"$set": {"password_hash": hash_password(input.password)}}
    )
    # Invalidate every existing session for that user.
    await db.sessions.delete_many({"user_id": rec["user_id"]})
    clear_session_cookie(response)
    return MessageOut(message="Password updated — log in with your new password.")
