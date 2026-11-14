"""Weekly Founder Digest — built only from the founder's real project data.

Next actions are rule-based from that data. The optional "Lumio's take" paragraph
comes from the connected analysis model (DeepSeek); when AI isn't connected the
digest says so instead of inventing an insight."""

import html
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ai import config as ai_config
from ai import service as ai_service
from ai.providers import AIError
from lib.auth import utcnow, _aware
from lib.db import db
from lib.subscription import ACCESS_STATUSES, get_subscription
from lib.email import deliver, paragraphs_html, prefs_of, render_layout, app_url, BRAND_LINE
from models.digest import DigestOut, DigestTask, GoalProgress

logger = logging.getLogger(__name__)

SEND_HOURS = (9, 10, 11)  # 9:00 local; the later hours only catch a missed cron run (dedupe prevents repeats)
STAGE_NAMES = {"exploring_idea": "Exploring an idea", "building_startup": "Building a startup",
               "running_business": "Running a business", "exploring_entrepreneurship": "Exploring entrepreneurship"}


def zone(user: dict) -> ZoneInfo:
    try:
        return ZoneInfo(prefs_of(user)["timezone"])
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("Asia/Kolkata")


def week_key(local: datetime) -> str:
    year, week, _ = local.isocalendar()
    return f"{year}-W{week:02d}"


def is_due(user: dict, now: datetime) -> bool:
    local = now.astimezone(zone(user))
    return prefs_of(user)["weekly_digest"] and local.weekday() == 0 and local.hour in SEND_HOURS


async def _project_for(user: dict) -> dict | None:
    if user.get("active_project_id"):
        p = await db.projects.find_one({"id": user["active_project_id"], "owner_id": user["id"]})
        if p:
            return p
    return await db.projects.find_one({"owner_id": user["id"]}, sort=[("created_at", 1)])


def _task(t: dict, today: str) -> DigestTask:
    return DigestTask(title=t.get("title", "")[:140], due_date=t.get("due_date"), priority=t.get("priority", "medium"),
                      overdue=bool(not t.get("completed") and t.get("due_date") and t["due_date"] < today))


def _risk_texts(report: dict | None) -> list[str]:
    risks = ((report or {}).get("content") or {}).get("risks") or []
    out = []
    for r in risks[:3]:
        text = r if isinstance(r, str) else (r.get("risk") or r.get("title") or r.get("description") or "") if isinstance(r, dict) else ""
        if text:
            out.append(str(text)[:200])
    return out


async def build_digest(user: dict, now: datetime | None = None) -> DigestOut:
    from routers.dashboard import summary  # local import: avoid router import cycles
    now = now or utcnow()
    local = now.astimezone(zone(user))
    today = local.strftime("%Y-%m-%d")
    out = DigestOut(generated_at=now, week_key=week_key(local))
    project = await _project_for(user)
    if not project:
        out.next_actions = ["Finish onboarding to create your first project."]
        return out
    pid = project["id"]
    dash = await summary(pid, user)
    tasks = await db.tasks.find({"project_id": pid, "user_id": user["id"]}).to_list(2000)
    week_ago = now - timedelta(days=7)
    open_tasks = sorted([t for t in tasks if not t.get("completed")], key=lambda t: (t.get("due_date") or "9999", t.get("created_at")))
    done_recent = [t for t in tasks if t.get("completed") and _aware(t.get("completed_at") or t["updated_at"]) >= week_ago]
    in_week = (local + timedelta(days=7)).strftime("%Y-%m-%d")
    upcoming = [t for t in open_tasks if t.get("due_date") and today <= t["due_date"] <= in_week]
    goals = await db.goals.find({"project_id": pid, "user_id": user["id"]}).to_list(1000)
    overdue = [t for t in open_tasks if t.get("due_date") and t["due_date"] < today]
    validation = await db.validation_reports.find_one({"project_id": pid}, sort=[("created_at", -1)])
    invalidated = await db.validation_experiments.count_documents({"project_id": pid, "status": "invalidated"})

    out.project_id, out.project_name = pid, project["name"]
    out.stage, out.progress = STAGE_NAMES.get(project.get("stage", ""), project.get("stage")), dash.progress
    out.outstanding = [_task(t, today) for t in open_tasks[:6]]
    out.completed = [_task(t, today) for t in done_recent[:6]]
    out.upcoming = [_task(t, today) for t in upcoming[:5]]
    out.goals = [GoalProgress(horizon=h, active=sum(1 for g in goals if g["horizon"] == h and g["status"] != "done"),
                              done=sum(1 for g in goals if g["horizon"] == h and g["status"] == "done"))
                 for h in ("daily", "monthly", "quarterly")]
    out.milestones = [m["label"] for m in dash.milestones if not m["done"]][:3]

    risks = []
    if overdue:
        risks.append(f"{len(overdue)} task{'s are' if len(overdue) > 1 else ' is'} overdue.")
    if invalidated:
        risks.append(f"{invalidated} validation experiment{'s' if invalidated > 1 else ''} invalidated an assumption — revisit the plan.")
    if not dash.modules.get("validate"):
        risks.append("The idea hasn't been validated yet — building before validating is the most common founder risk.")
    risks += _risk_texts(validation)
    out.risks = risks[:5]

    actions = []
    if overdue:
        actions.append(f"Clear or reschedule the overdue task “{overdue[0]['title'][:80]}”.")
    for label, key, text in (("Validate", "validate", "Run a validation report to pressure-test your core assumption."),
                             ("Discover", "discover", "Create a market research brief in Discover."),
                             ("Financials", "financials", "Enter your cost and pricing assumptions in Financials."),
                             ("Strategy", "strategy", "Draft your strategy and business model in Strategy."),
                             ("Launch", "launch", "Build a launch plan with milestones in Launch.")):
        if not dash.modules.get(key):
            actions.append(text)
    if not goals:
        actions.append("Set one monthly goal so progress has a direction.")
    if open_tasks and not overdue:
        actions.append(f"Move “{open_tasks[0]['title'][:80]}” forward first.")
    out.next_actions = actions[:4] or ["Review your Business Brain and decide the next important decision."]

    token = ai_service.current_user_id.set(user["id"])  # attribute digest AI usage to the founder
    try:
        out.ai_insight, out.ai_status = await _ai_insight(out)
    finally:
        ai_service.current_user_id.reset(token)
    return out


async def _ai_insight(d: DigestOut) -> tuple[str | None, str]:
    if not ai_config.is_configured():
        return None, "not_configured"
    facts = (f"Project: {d.project_name} ({d.stage}), progress {d.progress}%.\n"
             f"Open tasks: {[t.title for t in d.outstanding]}; overdue: {sum(t.overdue for t in d.outstanding)}.\n"
             f"Completed this week: {[t.title for t in d.completed]}.\n"
             f"Goals: {[g.model_dump() for g in d.goals]}.\nNext milestones: {d.milestones}.\nRisks: {d.risks}.")
    try:
        text = await ai_service.complete(
            "digest",
            "You are Lumio, a candid AI co-founder. Write a weekly note to the founder in under 90 words: one observation "
            "about their progress and the single most important thing to focus on this week. Use only the facts given; "
            "never invent numbers, customers or market data. Plain text only — no markdown, no headings, no asterisks.",
            facts)
        return text.strip()[:900] or None, "generated"
    except AIError as exc:
        logger.warning("Digest insight unavailable: %s", exc)
        return None, "unavailable"


def _list(items: list[str]) -> str:
    if not items:
        return '<span style="color:#77766C">Nothing here this week.</span>'
    return "".join(f'<div style="padding:4px 0 4px 14px;border-left:3px solid #E5FF00;margin-bottom:6px">{html.escape(i)}</div>' for i in items)


def _task_line(t: DigestTask) -> str:
    due = f" · due {t.due_date}" if t.due_date else ""
    return f"{t.title}{due}{' · OVERDUE' if t.overdue else ''}"


def render_digest(user: dict, d: DigestOut) -> tuple[str, str, str]:
    subject = f"Your Monday Founder Digest — {d.project_name or 'LumioFlow'}"
    goals = ", ".join(f"{g.horizon}: {g.done} done / {g.active} active" for g in d.goals) or "No goals yet"
    if d.ai_insight:
        insight = f"<strong>Lumio's take</strong> <span style=\"color:#77766C\">(AI-generated)</span><br>{html.escape(d.ai_insight)}"
    else:
        insight = ('<span style="color:#77766C">AI insights will appear here once the LumioFlow AI service is connected. '
                   'Everything else in this digest comes straight from your project data.</span>')
    sections = [
        f"Hi {html.escape(user.get('name') or 'founder')} — here's where <strong>{html.escape(d.project_name or 'your project')}</strong> stands "
        f"({html.escape(d.stage or '')}, {d.progress}% progress).",
        insight,
        f"<strong>Outstanding tasks</strong>{_list([_task_line(t) for t in d.outstanding])}",
        f"<strong>Completed this week</strong>{_list([t.title for t in d.completed])}",
        f"<strong>Goals</strong><br>{html.escape(goals)}",
        f"<strong>Upcoming</strong>{_list([_task_line(t) for t in d.upcoming] + [f'Milestone: {m}' for m in d.milestones])}",
        f"<strong>Risks to watch</strong>{_list(d.risks)}",
        f"<strong>Suggested next actions</strong> <span style=\"color:#77766C\">(based on your data)</span>{_list(d.next_actions)}",
    ]
    base = app_url()
    body = render_layout("Your week, in one place.", paragraphs_html(sections), "Open your dashboard",
                         f"{base}/dashboard" if base else "", preheader=subject)
    text = "\n\n".join([
        f"Monday Founder Digest — {d.project_name} ({d.stage}, {d.progress}%)",
        f"Lumio's take (AI-generated): {d.ai_insight}" if d.ai_insight else "AI insights: not available (AI service not connected).",
        "Outstanding: " + "; ".join(_task_line(t) for t in d.outstanding), "Completed this week: " + "; ".join(t.title for t in d.completed),
        f"Goals: {goals}", "Risks: " + "; ".join(d.risks), "Next actions: " + "; ".join(d.next_actions),
        f"—\n{BRAND_LINE}\nManage email preferences: {base}/dashboard/settings",
    ])
    return subject, body, text


async def send_digest(user: dict, dedupe_key: str, now: datetime | None = None) -> str:
    d = await build_digest(user, now)
    subject, body, text = render_digest(user, d)
    return await deliver(user, "weekly_digest", dedupe_key, subject, body, text)


async def run_weekly(now: datetime | None = None) -> dict:
    """Hourly/half-hourly cron entry: sends to every founder whose local time is Monday 9–11:59
    and who opted in. One digest per user per ISO week (unique email_log dedupe key)."""
    now = now or utcnow()
    counts = {"checked": 0, "due": 0, "sent": 0, "not_configured": 0, "failed": 0, "duplicate": 0}
    async for user in db.users.find({"onboarding_completed": True}):
        counts["checked"] += 1
        if not is_due(user, now):
            continue
        sub = await get_subscription(user, now)
        if sub["subscription_status"] not in ACCESS_STATUSES and not user.get("is_admin"):
            continue  # no product access → no digest (their data is still preserved)
        counts["due"] += 1
        key = f"digest:{user['id']}:{week_key(now.astimezone(zone(user)))}"
        status = await send_digest(user, key, now)
        counts[status] = counts.get(status, 0) + 1
    return counts
