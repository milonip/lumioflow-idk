"""Dashboard aggregate: counts, progress, milestones and recent activity —
all derived from real user data, never invented."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from lib.auth import owned_project, require_user
from lib.dates import today_iso
from lib.db import db
from models.modules import DashboardSummaryOut
from models.projects import ProjectOut

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

MODULE_HASHERS = {
    "discover": ("research_reports",),
    "validate": ("validation_reports",),
    "strategy": ("strategy_docs",),
    "financials": ("financial_assumptions",),
    "brand": ("brand_profiles",),
    "launch": ("launch_plans",),
}


@router.get("/summary", response_model=DashboardSummaryOut)
async def summary(project_id: str, user: dict = Depends(require_user)):
    project = await owned_project(user["id"], project_id)

    tasks = await db.tasks.find({"project_id": project_id}).to_list(2000)
    goals = await db.goals.find({"project_id": project_id}).to_list(2000)
    today = today_iso()
    open_tasks = [t for t in tasks if not t.get("completed")]
    overdue = [t for t in open_tasks if t.get("due_date") and t["due_date"] < today]
    completed = len(tasks) - len(open_tasks)

    modules = {}
    for name, (collection,) in MODULE_HASHERS.items():
        count = await db[collection].count_documents({"project_id": project_id})
        modules[name] = count > 0
    brain_docs = await db.brain_documents.count_documents({"project_id": project_id})

    milestones = [
        {"label": "Workspace created", "done": True},
        {"label": "First market research", "done": modules["discover"]},
        {"label": "Validation started", "done": modules["validate"]},
        {"label": "Strategy defined", "done": modules["strategy"]},
        {"label": "Financial model built", "done": modules["financials"]},
        {"label": "Brand defined", "done": modules["brand"]},
        {"label": "Launch plan ready", "done": modules["launch"]},
    ]
    task_score = (completed / len(tasks)) if tasks else 0.0
    module_score = sum(1 for v in modules.values() if v) / len(modules)
    progress = round(100 * (0.4 * task_score + 0.6 * module_score))

    recent_activity: list[dict] = []
    for collection, label, title_key in (
        ("research_reports", "Research report", "topic"),
        ("validation_reports", "Validation report", "topic"),
        ("strategy_docs", "Strategy document", "title"),
        ("launch_plans", "Launch plan", "goal"),
    ):
        docs = await db[collection].find({"project_id": project_id}).sort("updated_at", -1).to_list(3)
        for d in docs:
            recent_activity.append(
                {
                    "kind": label,
                    "title": (d.get(title_key) or "")[:80] or label,
                    "at": d.get("updated_at"),
                }
            )
    recent_activity.sort(key=lambda r: r["at"] if isinstance(r["at"], datetime) else datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    recent_activity = recent_activity[:5]

    return DashboardSummaryOut(
        project=ProjectOut(**project).model_dump(mode="json"),
        tasks={
            "total": len(tasks),
            "open": len(open_tasks),
            "overdue": len(overdue),
            "completed": completed,
        },
        goals={"total": len(goals), "done": sum(1 for g in goals if g.get("status") == "done")},
        brain_docs=brain_docs,
        modules=modules,
        progress=progress,
        milestones=milestones,
        recent_activity=recent_activity,
    )
