import asyncio
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI, APIRouter
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List
import uuid
from datetime import datetime


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
from lib.db import CRITICAL_INDEXES, client, db, ensure_indexes


# Startup runs before the yield, shutdown after it. Add your own setup/teardown here.
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Unique indexes that back payment idempotency / webhook + email dedupe must exist before traffic.
    await ensure_indexes(only=CRITICAL_INDEXES)
    app.state.index_task = asyncio.create_task(ensure_indexes())  # the rest in background: must not block boot
    from lib.plans import seed_plans
    await seed_plans()
    yield
    app.state.index_task.cancel()  # stop a build still running before its client closes
    with suppress(asyncio.CancelledError):
        await app.state.index_task
    client.close()


# Create the main app without a prefix
app = FastAPI(lifespan=lifespan)

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")


# Define Models
class StatusCheck(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class StatusCheckCreate(BaseModel):
    client_name: str

# Add your routes to the router instead of directly to app
@api_router.get("/")
async def root():
    return {"message": "Hello World"}

@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_dict = input.model_dump()
    status_obj = StatusCheck(**status_dict)
    _ = await db.status_checks.insert_one(status_obj.model_dump())
    return status_obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    status_checks = await db.status_checks.find().to_list(1000)
    return [StatusCheck(**status_check) for status_check in status_checks]


# ---- feature routers (all under /api) ----
from fastapi import Depends, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from ai.providers import AIError, AINotConfigured, AIRateLimited  # noqa: E402
from ai.service import AIUsageLimit  # noqa: E402
from lib.subscription import require_subscription  # noqa: E402
from routers import (  # noqa: E402
    admin, ai, auth, billing, brand, brain, cron, dashboard, digest, discover, financials, launch, projects, strategy, tasks, validate,
)

# Open to any authenticated user regardless of subscription (login, billing, status).
api_router.include_router(auth.router)
api_router.include_router(billing.router)
api_router.include_router(admin.router)
api_router.include_router(cron.router)
api_router.include_router(ai.status_router)

# Paid product APIs: every route checks the subscription server-side (402 when expired).
PAID = [Depends(require_subscription)]
for module in (projects, tasks, brain, ai, digest, discover, validate, strategy, financials, brand, launch, dashboard):
    api_router.include_router(module.router, dependencies=PAID)


@app.exception_handler(AIError)
async def ai_error_handler(_: Request, exc: AIError):
    code = 429 if isinstance(exc, (AIRateLimited, AIUsageLimit)) else 503
    return JSONResponse(status_code=code, content={"detail": str(exc), "code": "ai_not_connected" if isinstance(exc, AINotConfigured) else "ai_error"})


def _trusted_origins() -> set[str]:
    values = [os.environ.get("APP_PUBLIC_URL", ""), os.environ.get("APP_URL", ""), *os.environ.get("CORS_ORIGINS", "").split(",")]
    trusted = {v.strip().strip('"').rstrip("/") for v in values if v.strip() and v.strip() != "*"}
    # The template's own local dev server (Vite on :3000 proxies /api). A foreign site cannot serve from the
    # victim's localhost:3000, so trusting it does not reopen cross-site requests.
    return trusted | {"http://localhost:3000"}


TRUSTED_ORIGINS = _trusted_origins()

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",  # API returns JSON only
    "Cross-Origin-Resource-Policy": "same-origin",
}


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    for key, value in SECURITY_HEADERS.items():
        response.headers.setdefault(key, value)
    if request.url.path.startswith("/api/auth") or request.url.path.startswith("/api/billing"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


# CSRF defence-in-depth: cookie is SameSite=Lax; additionally reject state-changing
# cookie-authenticated requests whose Origin is foreign. Webhooks/crons carry no cookie.
@app.middleware("http")
async def origin_check(request: Request, call_next):
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.cookies.get("lumio_session"):
        origin = request.headers.get("origin")
        if origin:
            # Fixed, server-known allowlist (never the client-influenced X-Forwarded-Host).
            if origin.rstrip("/") not in TRUSTED_ORIGINS and origin.split("://", 1)[-1] != request.headers.get("host", ""):
                return JSONResponse(status_code=403, content={"detail": "Cross-origin request blocked"})
    return await call_next(request)


# Include the router in the main app — keep this the last include
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    # Never pair "*" with credentials: only explicit, server-known origins (the app itself is same-origin).
    allow_origins=sorted(TRUSTED_ORIGINS),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)
