"""Authentication: register, login, logout, me, password reset."""

import re

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from lib.email import is_configured as email_configured, prefs_of, send_email, send_in_background
from models.digest import NotificationPrefs
from models.auth import LoginActivityOut, SessionOut, SignInOut
from lib.subscription import new_subscription

from lib.auth import (
    client_meta,
    is_new_device,
    public_session_id,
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
    ActiveProjectIn,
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
        is_admin=user.get("is_admin", False),
        active_project_id=user.get("active_project_id"),
    )


def _secure(request: Request) -> bool:
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    return proto == "https"


LOGIN_WINDOW = timedelta(minutes=15)
LOGIN_MAX_FAILURES = 10


@router.post("/register", response_model=AuthOut, status_code=201)
async def register(input: RegisterIn, request: Request, response: Response):
    email = input.email.lower().strip()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    if await db.users.find_one({"email": email}):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = new_user_doc(email, input.name.strip(), hash_password(input.password))
    await db.users.insert_one(user)
    # 30-day full-access trial starts at account creation (server clock).
    sub = new_subscription(user["id"], user["created_at"])
    await db.subscriptions.insert_one(dict(sub))
    send_in_background(user, "welcome", f"welcome:{user['id']}")
    send_in_background(user, "trial_started", f"trial_started:{user['id']}", trial_end=sub["trial_end_date"].date().isoformat())
    set_session_cookie(response, await create_session(user["id"], request, "register"), _secure(request))
    return AuthOut(user=_user_out(user))


@router.post("/login", response_model=AuthOut)
async def login(input: LoginIn, request: Request, response: Response):
    email = input.email.lower().strip()
    since = utcnow() - LOGIN_WINDOW
    if await db.login_failures.count_documents({"email": email, "at": {"$gte": since}}) >= LOGIN_MAX_FAILURES:
        raise HTTPException(status_code=429, detail="Too many failed attempts. Try again in 15 minutes or reset your password.")
    user = await db.users.find_one({"email": email})
    if not user or not verify_password(input.password, user["password_hash"]):
        await db.login_failures.insert_one({"email": email, "at": utcnow()})
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    await db.login_failures.delete_many({"email": email})
    new_device = await is_new_device(user["id"], request)
    set_session_cookie(response, await create_session(user["id"], request, "login"), _secure(request))
    if new_device:
        meta = client_meta(request)
        send_in_background(user, "new_device_login", f"newdev:{user['id']}:{utcnow():%Y%m%d%H%M%S}",
                           device=_device_label(meta.get("user_agent", "")), ip=meta.get("ip") or "unknown",
                           when=utcnow().strftime("%d %b %Y %H:%M"))
    return AuthOut(user=_user_out(user))


@router.post("/logout", response_model=MessageOut)
async def logout(request: Request, response: Response):
    token = request.cookies.get("lumio_session")
    if token:
        await delete_session(token)
    clear_session_cookie(response)
    return MessageOut(message="Logged out")


@router.get("/sessions", response_model=LoginActivityOut)
async def sessions(request: Request, user: dict = Depends(require_user)):
    """Active sessions (devices) + recent sign-ins for the Settings → Login activity panel."""
    current = request.cookies.get("lumio_session") or ""
    rows = await db.sessions.find({"user_id": user["id"], "expires_at": {"$gt": utcnow()}}).sort("created_at", -1).to_list(50)
    events = await db.login_events.find({"user_id": user["id"]}).sort("at", -1).to_list(15)
    return LoginActivityOut(
        sessions=[SessionOut(id=public_session_id(r["id"]), created_at=r["created_at"], last_seen_at=r.get("last_seen_at") or r["created_at"],
                             ip=r.get("ip") or "", user_agent=r.get("user_agent") or "", current=r["id"] == current) for r in rows],
        recent_sign_ins=[SignInOut(at=e["at"], ip=e.get("ip") or "", user_agent=e.get("user_agent") or "", method=e.get("method", "login")) for e in events],
    )


@router.delete("/sessions/{session_id}", response_model=MessageOut)
async def revoke_session(session_id: str, request: Request, user: dict = Depends(require_user)):
    current = request.cookies.get("lumio_session") or ""
    for r in await db.sessions.find({"user_id": user["id"]}, {"id": 1}).to_list(200):
        if public_session_id(r["id"]) == session_id:
            if r["id"] == current:
                raise HTTPException(status_code=400, detail="That's this device — use Log out instead.")
            await db.sessions.delete_one({"id": r["id"], "user_id": user["id"]})
            return MessageOut(message="Session signed out.")
    raise HTTPException(status_code=404, detail="Session not found")


@router.post("/sessions/revoke-others", response_model=MessageOut)
async def revoke_other_sessions(request: Request, user: dict = Depends(require_user)):
    current = request.cookies.get("lumio_session") or ""
    res = await db.sessions.delete_many({"user_id": user["id"], "id": {"$ne": current}})
    return MessageOut(message=f"Signed out of {res.deleted_count} other session{'s' if res.deleted_count != 1 else ''}.")


@router.post("/logout-everywhere", response_model=MessageOut)
async def logout_everywhere(response: Response, user: dict = Depends(require_user)):
    await db.sessions.delete_many({"user_id": user["id"]})
    clear_session_cookie(response)
    return MessageOut(message="Signed out everywhere.")


@router.get("/me", response_model=UserOut)
async def me(user: dict = Depends(require_user)):
    return _user_out(user)


@router.patch("/profile", response_model=UserOut)
async def update_profile(input: ProfileUpdateIn, user: dict = Depends(require_user)):
    await db.users.update_one({"id": user["id"]}, {"$set": {"name": input.name.strip()}})
    user["name"] = input.name.strip()
    return _user_out(user)


@router.put("/active-project", response_model=UserOut)
async def set_active_project(input: ActiveProjectIn, user: dict = Depends(require_user)):
    if not await db.projects.find_one({"id": input.project_id, "owner_id": user["id"]}):
        raise HTTPException(status_code=404, detail="Project not found")
    await db.users.update_one({"id": user["id"]}, {"$set": {"active_project_id": input.project_id}})
    user["active_project_id"] = input.project_id
    return _user_out(user)


@router.post("/password", response_model=MessageOut)
async def change_password(input: PasswordChangeIn, request: Request, user: dict = Depends(require_user)):
    if not verify_password(input.current_password, user["password_hash"]):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    await db.users.update_one(
        {"id": user["id"]}, {"$set": {"password_hash": hash_password(input.new_password)}}
    )
    await db.sessions.delete_many({"user_id": user["id"], "id": {"$ne": request.cookies.get("lumio_session")}})
    return MessageOut(message="Password updated")


def _device_label(ua: str) -> str:
    import re as _re
    os_name = next((n for n, p in (("iPhone/iPad", r"iPhone|iPad"), ("Android", r"Android"), ("macOS", r"Mac OS X"),
                                   ("Windows", r"Windows"), ("Linux", r"Linux")) if _re.search(p, ua)), "an unknown OS")
    browser = next((n for n, p in (("Edge", r"Edg/"), ("Chrome", r"Chrome/"), ("Firefox", r"Firefox/"), ("Safari", r"Safari/"))
                    if _re.search(p, ua)), "a browser")
    return f"{browser} on {os_name}"


RESET_MAX_PER_EMAIL = 3   # per hour
RESET_MAX_PER_IP = 10     # per hour


async def _reset_throttled(email: str, ip: str) -> bool:
    since = utcnow() - timedelta(hours=1)
    if (await db.reset_requests.count_documents({"key": f"email:{email}", "at": {"$gte": since}}) >= RESET_MAX_PER_EMAIL
            or await db.reset_requests.count_documents({"key": f"ip:{ip}", "at": {"$gte": since}}) >= RESET_MAX_PER_IP):
        return True
    now = utcnow()
    await db.reset_requests.insert_many([{"key": f"email:{email}", "at": now}, {"key": f"ip:{ip}", "at": now}])
    return False


@router.post("/forgot", response_model=MessageOut)
async def forgot(input: ForgotIn, request: Request):
    """Always the same answer so the endpoint can't probe which emails exist.
    The reset token is ONLY ever delivered by email — never in the API response."""
    generic = "If an account exists for that email, we've sent a link to reset the password."
    if not email_configured():
        return MessageOut(message="Password reset emails aren't available yet — email delivery hasn't been configured. "
                                  "Please contact support@lumioflow.io.")
    email = input.email.lower().strip()
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()
    if await _reset_throttled(email, ip):
        raise HTTPException(status_code=429, detail="Too many reset requests. Please wait an hour and try again.")
    user = await db.users.find_one({"email": email})
    if user:
        token = await create_reset_token(user["id"])
        await send_email(user, "password_reset", f"reset:{token[:16]}", token=token)
    return MessageOut(message=generic)


@router.get("/preferences", response_model=NotificationPrefs)
async def get_preferences(user: dict = Depends(require_user)):
    return NotificationPrefs(**prefs_of(user))


@router.put("/preferences", response_model=NotificationPrefs)
async def put_preferences(input: NotificationPrefs, user: dict = Depends(require_user)):
    try:
        ZoneInfo(input.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(status_code=422, detail="Unknown timezone.")
    await db.users.update_one({"id": user["id"]}, {"$set": {"notification_prefs": input.model_dump()}})
    return input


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
