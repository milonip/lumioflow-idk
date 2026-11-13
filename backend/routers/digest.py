"""Weekly Founder Digest — preview and send-to-self (the scheduled run lives in routers/cron.py)."""

from fastapi import APIRouter, Depends

from lib.auth import require_user, utcnow
from lib.digest import build_digest, send_digest
from models.digest import DigestOut, DigestSendOut

router = APIRouter(prefix="/digest", tags=["digest"])

MESSAGES = {
    "sent": "Digest sent — check your inbox.",
    "not_configured": "Email delivery isn't configured yet, so nothing was sent. The preview above is exactly what you'd receive.",
    "failed": "The email provider rejected the message. Please try again later.",
    "duplicate": "A test digest was already sent in the last hour.",
}


@router.get("/preview", response_model=DigestOut)
async def preview(user: dict = Depends(require_user)):
    return await build_digest(user)


@router.post("/send-test", response_model=DigestSendOut)
async def send_test(user: dict = Depends(require_user)):
    status = await send_digest(user, f"digest_test:{user['id']}:{utcnow().strftime('%Y%m%d%H')}")
    return DigestSendOut(status=status, message=MESSAGES.get(status, status))
