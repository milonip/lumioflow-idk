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
- Password reset: token is ONLY delivered by email (link `/reset-password?token=`); only its SHA-256 is stored.
  Without SMTP, `/auth/forgot` says email isn't configured and sends nothing. Single-use, 30-min expiry; reset clears sessions.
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


## Phase 3 additions (website redesign, email, digest, integrations)
- Brand: "LumioFlow — by Kuriq Technologies". Kuriq logo (official asset, padding-cropped only) at
  `public/brand/kuriq-logo-on-black.png` — white wordmark, use ONLY on dark backgrounds (footer, About panel, emails).
  LumioFlow mark `public/brand/lumioflow-mark.webp`; transparent mascot cut-outs in `public/lumio/cut/*.webp`
  (originals in `public/lumio/*.png` untouched); new waving mascot `public/lumio/lumio-waving.webp`.
- Website (components/site/Site.tsx + journey.ts; pages Landing/Public/Login/Register): Archivo variable (wdth 118, 900)
  display, Instrument Sans body (also app-wide), Caveat annotations. Palette lime #E5FF00 (product), Kuriq lime #B6FF00,
  violet #6B3CFF, orange #FF7A00, paper #F8F7EE, ink #0B0B0B. Homepage: hero "FROM IDEA TO SHIP IT.", trial CTA,
  problem board, Meet Lumio, sticky 6-stage journey (Discover/Validate/Strategize/Build/Launch/Grow, each own colour),
  product grid, belief, About (Kuriq), closing. motion/react reveals honour prefers-reduced-motion.
- Email (lib/email.py): SMTP_HOST/PORT/SECURITY(starttls|ssl|none)/USERNAME/PASSWORD, EMAIL_FROM
  (default notifications@lumioflow.io), EMAIL_FROM_NAME. Branded HTML + text. Templates: welcome, trial_started,
  trial_7/3/1_days, trial_expired, payment_success, payment_failed, subscription_activated/renewed, password_reset,
  smtp_test. Failed sends are retried on the same dedupe key; sent/not_configured never re-sent.
- Preferences: users.notification_prefs {weekly_digest, trial_reminders, timezone(IANA, default Asia/Kolkata)}
  via GET/PUT /api/auth/preferences; Settings → Email notifications.
- Monday Founder Digest (lib/digest.py, routers/digest.py): GET /api/digest/preview, POST /api/digest/send-test
  (max 1/hour). Cron `weekly-digest` every 30 min → POST /api/cron/weekly-digest; sends when local time is Monday
  9:00–11:59, opted in, has access; dedupe `digest:{user}:{ISO week}`. Content from real data; next actions rule-based;
  "Lumio's take" from DeepSeek (analysis route) only when AI connected, else says AI not connected.
- AI per-model endpoints: AI_CHAT_/AI_ANALYSIS_/AI_EMBEDDINGS_ BASE_URL + API_KEY override AI_BASE_URL/AI_API_KEY.
- Razorpay additions: POST /api/billing/failed (checkout modal failure → marks own open record failed + email);
  webhook reads notes from subscription/order/payment; admin POST /api/admin/razorpay/sync-plans creates monthly plans
  in Razorpay and stores plans.razorpay_plan_id (env RAZORPAY_PLAN_* still overrides); price edit unlinks.
- Admin: GET /api/admin/integrations (config checklist, names only), POST /api/admin/email/test.
- Webhook guard: subscription.*/order.paid only act when a matching LumioFlow `payments` record exists for that
  user+plan (+ order amount must equal amount_inr*100).
- Verified 2026-11-13 (test mode): Razorpay keys valid (3 monthly plans auto-created & linked), real order and
  subscription creation, Checkout modal opens in Test Mode for ₹19,999; SMTP accepted the branded test email
  and the transactional templates. Not yet done: a completed card payment through Checkout and a webhook sent by
  Razorpay itself (the webhook URL must be added in the Razorpay Dashboard).
- Security audit (2026-11-13) fixes: Business Brain PDF/DOCX parsing runs in a sandboxed child process
  (lib/extract.py: CPU 15s, memory 768MB, 20s wall timeout, DOCX inflated-size cap 40MB, max 2 concurrent);
  security headers on all /api responses; CORS only for APP_PUBLIC_URL/APP_URL/explicit CORS_ORIGINS (never "*");
  Origin check uses that fixed allowlist + Host (not X-Forwarded-Host); payment/webhook/email unique indexes built
  before serving; /auth/forgot throttled 3/hour per email, 10/hour per IP (collection reset_requests, TTL 1h).

## Pre-launch (2026-11-13): Claude AI, sessions, upload errors
- AI provider = Emergent Universal LLM Key (AI_PROVIDER=emergent, EMERGENT_LLM_KEY in backend/.env).
  Central router ai/config.py: FEATURE_TASKS feature→tier; tiers chat/analysis → AI_MODEL_SMART (claude-sonnet-5-5),
  light → AI_MODEL_FAST (claude-haiku-5-5). Features: cofounder_chat, validate, strategy, discover, financials → Sonnet;
  brand, launch, digest, summary → Haiku. Override per feature: AI_ROUTE_<FEATURE>=chat|analysis|light.
  openai_compatible path kept for future Qwen/DeepSeek/BGE-M3 (not deployed). Demo/template AI removed entirely.
- Every call: ai_service.complete(feature, system, user) → rate limit (20/min/user), per-user monthly token cap
  (AI_USER_MONTHLY_TOKEN_LIMIT=1.5M), global daily budget (AI_DAILY_BUDGET_USD=25) → 429 with friendly message;
  ai_usage rows: user_id, feature, task, model, tokens, est_cost_usd (PRICES table, AI_PRICES_JSON override),
  prompt_cache flag (system prompt sent as Anthropic cache_control block). Timeout AI_TIMEOUT=90s, 1 retry.
  GET /api/ai/usage (own, Settings → Your AI usage), GET /api/admin/ai/usage (by feature/model/user).
- Structured modules get founder context (lib/retrieval.project_context: project, stage, onboarding answers,
  relevant Business Brain docs). Connection test run: Sonnet + Haiku OK → ai/status mode "connected".
- Sessions: token = secrets.token_urlsafe; sessions store ip, user_agent, last_seen_at; login_events (90-day TTL).
  GET /api/auth/sessions, DELETE /api/auth/sessions/{public_id}, POST /api/auth/sessions/revoke-others,
  POST /api/auth/logout-everywhere. Settings → Login activity.
- Upload errors: 413/415/422 detail = {reason, message, fix}; Business Brain shows an inline error panel.
- Checkout dismissed → POST /billing/failed reason "cancelled_by_user" → payment status "cancelled" (no email).
- Email: Hostinger smtp.hostinger.com:465 SSL, user miloni@lumioflow.io, From hello@lumioflow.io,
  Reply-To support@lumioflow.io (EMAIL_REPLY_TO). All 10 templates accepted by SMTP to miloni@lumioflow.io.
- Verified: real Razorpay Test Mode card payment (Startup Foundation) → /billing/verify signature OK → active.
  Razorpay-originated webhooks NOT yet received (webhook URL not configured in Razorpay Dashboard).

## Billing, GST invoices, cancellation, emails (2026-11-14)
- Billing profile (users.billing_profile: name, company_name, address, city, pin, state_code, gstin optional, GSTIN
  checksum + state validated) GET/PUT /api/billing/profile — required before checkout.
- Tax config: Admin → Tax & invoicing (GET/PUT /api/admin/tax, settings {_id:"tax"}). Supplier defaults = owner-supplied
  KURIQ TECHNOLOGIES, B/121 Garden City, Kosamadi, Ankleshwar, Bharuch, Gujarat 393001, GSTIN 24GNHPP0115B1ZK.
  SAC code and GST rate are BLANK until the owner enters + ticks "Verified by our CA". Prices are exclusive of GST
  (GST added on top). lib/tax.py: amounts(), split_tax() (CGST+SGST intra-state vs IGST), GSTIN checksum.
  GST applies when config complete AND (verified OR Razorpay test mode). Otherwise: Payment Receipt, no GST.
- Invoices (lib/invoices.py, fpdf2): issued once per verified payment inside _activate (verify + webhook paths),
  atomic counters {_id:"<type>:<mode>:<FY>"}; live LF/2026-27/0001, test TLF/2026-27/0001, receipts LF-R/TLF-R,
  credit notes LF-CN/TLF-CN (refund.processed webhook). Unique indexes invoices.number + invoices.payment_id.
  GET /api/billing/invoices, GET /api/billing/invoices/{id}/pdf (owner only). PDF emailed with payment_success.
- Checkout charges total (taxable + GST); recurring Razorpay plans auto-created per exact amount (plans.razorpay_plans).
- Cancel (POST /api/billing/cancel, idempotent): trial → trial_cancelled (no conversion; nothing auto-charges after a
  trial); paid monthly → Razorpay cancel immediately + re-fetch to verify status cancelled, access kept to period end;
  one-time → 400. Also cancels never-authorised checkout subscriptions. Emails: subscription_cancelled / trial_cancelled.
- Status adds plan_name, renewal (auto_renew|cancelled|manual|none), next_billing_date, next_payment_paise,
  access_until, trial_cancelled, billing_profile, gst_note. Settings shows Billing + Invoices cards (AI provider
  section removed from user Settings; AI monitoring stays in Admin).
- New-device login email: login_events.device_key (browser+OS); email only when user has prior sign-ins and none
  from this device type.
- Email: From hello@lumioflow.io, Reply-To support@lumioflow.io; one SMTP conversation at a time; never sends to
  EMAIL_SUPPRESS_DOMAINS (default example.com/org/net, test, invalid, localhost, lumioflow.com) → status "suppressed".
  Earlier SMTPSenderRefused/421 failures were bursts of test sign-ups to random @lumioflow.com addresses. Tests now
  use @example.com. Errors are logged with the SMTP code.
