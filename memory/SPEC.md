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

## AI architecture (backend/ai/)
- `config.py`: env-driven. `AI_PROVIDER=openai_compatible`, `AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL_CHAT` (e.g. Qwen),
  `AI_MODEL_ANALYSIS` (e.g. DeepSeek), `AI_MODEL_EMBEDDINGS` (e.g. bge-m3, optional), `AI_TIMEOUT`, `AI_TEMPERATURE`.
- `providers.py`: OpenAI-compatible `/chat/completions` + `/embeddings` transport. Task → model routing.
- `service.py`: facade; structured docs (discover/validate/strategy/brand/launch) + chat with Business Brain context.
- **Currently DEMO MODE** (no provider configured): `demo_generators.py` builds template outputs from user inputs only,
  never invents statistics; every output is tagged `provider="demo"` and the UI shows "Demo mode" badges/notes.
- Chat context = project name/stage/description + top-6 Business Brain records by keyword overlap + recent messages.

## Modules
- Dashboard: greeting, metrics (progress = 40% task completion + 60% modules started), AI panel, overview + milestones,
  task list (add/edit/complete/delete, priority, due date), goals (daily/monthly/quarterly), toolkit, recent activity.
- Discover: research brief → saved report + Brain summary. Validate: report + experiment tracker (status, results).
- Strategy: editable doc (canvas, SWOT, roadmap editable; save PATCH). Financials: user assumptions → real formulas
  (`backend/lib/finance.py`), scenarios ±30%, INR default, charts, P&L table, unit economics.
- Brand & Product: editable brand kit; product docs from templates (MVP/PRD/roadmap/features/user stories).
- Launch: plan + checklist (persisted toggles) + push unchecked items to tasks.
- Business Brain: search, categories, recent, create/edit/delete, text-file upload (PDF/DOCX = coming soon).
- Settings: profile, password, project edit/delete, edit onboarding, AI provider status + setup instructions.
