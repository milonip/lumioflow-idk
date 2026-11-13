# LumioFlow — Living Spec

AI Co-Founder & Founder Operating System. Founders register, complete a stage-branching onboarding
that creates their first project, then work across connected modules that all share one project context.

## Stack
FastAPI + motor (Mongo) backend under `/api`; Vite + React 19 + Tailwind v4 + shadcn (base-ui) frontend.
Fonts: Plus Jakarta Sans + JetBrains Mono. Palette: off-white #FAF8F5, ink #121214, lime #E5FF00, purple #6B4CFF.
Mascot images in `frontend/public/lumio/`.

## Auth
- Email + password (pbkdf2), httpOnly cookie `lumio_session` (30 days, sessions in Mongo, TTL index).
- `/api/auth/register|login|logout|me|profile|password|forgot|reset`.
- Password reset: email delivery NOT configured → `/auth/forgot` returns the reset token in JSON and the UI shows it
  labelled as dev-mode delivery. Token is single-use, 30-min expiry; reset clears all sessions.
- Data isolation: every project doc has `owner_id`; every child record has `user_id` + `project_id`; all routes check
  ownership → other users' ids return 404.
- No seeded accounts (user chose a clean start).

## Routes (frontend)
`/` landing · `/login` · `/register` · `/forgot-password` · `/reset-password?token=` · `/onboarding`
(`?project=<id>` edit answers, `?new=1` another project) · `/dashboard` + children: `cofounder`, `discover`, `validate`,
`strategy`, `financials`, `brand`, `launch`, `business-brain`, `settings`.
Guards: unauthenticated → /login; authenticated but not onboarded → /onboarding.

## Onboarding
Stage picker A–D, each with its own 4 questions (verbatim from brief), then project name step. Back/forward; draft kept
in sessionStorage. `POST /api/onboarding/complete` creates the project, saves answers (`onboarding_responses`), seeds
Business Brain "idea" records, sets `user.onboarding_completed=true`. Not repeated afterwards.

## Collections
users, sessions, password_resets, projects, onboarding_responses, tasks, goals, brain_documents, research_reports,
validation_reports, validation_experiments, strategy_docs, financial_assumptions (1/project), brand_profiles (1/project),
product_docs, launch_plans (1/project), conversations, messages. Deleting a project cascades.

## SaaS layer (added in phase 2)
- Public routes: `/`, `/features`, `/how-it-works`, `/pricing` (pages/Public.tsx). "Try Now" → /register.
- Trial: `subscriptions` doc created at registration (trial_start = account created_at, trial_end = +30d, UTC).
  Pre-existing accounts are backfilled lazily on first check with the same rule. Status computed server-side by
  `lib/subscription.compute_status` (trialing/active/expired/payment_pending/cancelled/suspended).
- Enforcement: every paid router is included in server.py with `Depends(require_subscription)` → HTTP 402
  `{code:"subscription_required"}`. Open without subscription: /auth, /billing, /admin (admin-only), /cron, /ai/status.
  Frontend RequireAuth redirects to /billing when `has_access` is false (UI convenience only).
- Plans: Mongo `plans` (seeded once from lib/plans.py, editable via PATCH /api/admin/plans/{id}). Starter ₹1,999/mo,
  Pro ₹3,999/mo, Founder+ ₹29,999/mo (Razorpay Subscriptions, plan ids from env RAZORPAY_PLAN_STARTER/PRO/FOUNDER_PLUS),
  Startup Foundation ₹19,999 one-time (Razorpay Order; grants `access_days`, default 365 — ASSUMPTION, admin-editable).
- Payments (routers/billing.py, lib/payments.py): checkout → our `payments` record → Razorpay; /billing/verify checks
  HMAC + our record + fetches payment from Razorpay; /billing/webhook HMAC-verified, deduped by X-Razorpay-Event-Id;
  activation idempotent via unique `processed_payments.razorpay_payment_id`. Without RAZORPAY_KEY_ID/SECRET checkout
  returns 503 and the UI shows "Payments coming soon".
- Email (lib/email.py): SMTP_HOST/PORT/USERNAME/PASSWORD + EMAIL_FROM. Unique `email_log.dedupe_key`; status
  sent|not_configured|failed. Trial reminders: `.emergent/crons.yml` → POST /api/cron/trial-reminders (Bearer WEBHOOK_CRON_SECRET).
- Admin: ADMIN_EMAILS env (notifications@lumioflow.io); /admin page + /api/admin/* (overview, users, payments, plans, ai/test, brain/reindex).
- Security: cookie Secure on https, SameSite=Lax, Origin check on state-changing cookie requests, login throttle
  (10 failures/15 min), password change revokes other sessions, active project stored on user (no localStorage).

## AI architecture (backend/ai/)
- `config.py`: env-driven. `AI_PROVIDER=openai_compatible`, `AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL_CHAT` (e.g. Qwen),
  `AI_MODEL_ANALYSIS` (e.g. DeepSeek), `AI_MODEL_EMBEDDINGS` (e.g. bge-m3, optional), `AI_TIMEOUT`, `AI_TEMPERATURE`.
- `providers.py`: OpenAI-compatible `/chat/completions` + `/embeddings` transport. Task → model routing.
- `service.py`: facade; structured docs (discover/validate/strategy/brand/launch) + chat with Business Brain context.
- **Currently NOT CONNECTED**: no silent fallback — AI endpoints return 503 `{code:"ai_not_connected"}` naming the
  missing env vars. Template output only with explicit AI_PROVIDER=demo (dev). Retries (AI_MAX_RETRIES), per-user rate
  limit (AI_RATE_LIMIT_PER_MIN), `ai_usage` logging with tokens/latency. Status shows "connected" only after
  POST /api/admin/ai/test succeeds against the current models (`ai_health`).
- Business Brain: embeddings stored per record when AI_MODEL_EMBEDDINGS is set; `lib/retrieval.retrieve` uses cosine
  similarity (semantic) else keyword overlap and reports which was used. Upload PDF/DOCX/TXT via POST /api/brain/upload.
- Chat context = project name/stage/description + top-6 Business Brain records by keyword overlap + recent messages.

## Modules
- Dashboard: greeting, metrics (progress = 40% task completion + 60% modules started), AI panel, overview + milestones,
  task list (add/edit/complete/delete, priority, due date), goals (daily/monthly/quarterly), toolkit, recent activity.
- Discover: research brief → saved report + Brain summary. Validate: report + experiment tracker (status, results).
- Strategy: editable doc (canvas, SWOT, roadmap editable; save PATCH). Financials: user assumptions → real formulas
  (`backend/lib/finance.py`), scenarios ±30%, INR default, charts, P&L table, unit economics.
- Brand & Product: editable brand kit; product docs from templates (MVP/PRD/roadmap/features/user stories).
- Launch: plan + checklist (persisted toggles) + push unchecked items to tasks.
- Business Brain: search, categories, recent, create/edit/delete, file upload (TXT/MD/PDF/DOCX text extraction).
- Settings: profile, password, project edit/delete, edit onboarding, AI provider status + setup instructions.
