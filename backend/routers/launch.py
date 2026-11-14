"""Launch module: launch plans + checklist tracking + task handoff."""

import uuid

from fastapi import APIRouter, Depends, HTTPException

from ai import service as ai_service
from ai.providers import AIError
from lib.retrieval import project_context
from lib.auth import owned_project, require_user, utcnow
from lib.db import db
from models.brain import new_brain_doc
from models.modules import ChecklistToggleIn, LaunchGenerateIn, LaunchPlanOut
from models.workspace import new_task_doc

router = APIRouter(prefix="/launch", tags=["launch"])


async def _owned_plan(user_id: str, project_id: str) -> dict:
    doc = await db.launch_plans.find_one({"project_id": project_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=404, detail="No launch plan yet — generate one first")
    return doc


@router.post("/plans", response_model=LaunchPlanOut, status_code=201)
async def generate_plan(input: LaunchGenerateIn, user: dict = Depends(require_user)):
    project = await owned_project(user["id"], input.project_id)
    try:
        content, provider = await ai_service.generate_structured(
            "launch",
            {
                "project_name": project["name"],
                "stage": project.get("stage", ""),
                "goal": input.goal,
                "window_weeks": input.window_weeks,
                "_context": await project_context(user["id"], project, input.goal or "launch"),
            },
        )
    except AIError:
        raise

    now = utcnow()
    existing = await db.launch_plans.find_one({"project_id": input.project_id})
    if existing:
        await db.launch_plans.update_one(
            {"project_id": input.project_id},
            {"$set": {"goal": input.goal, "window_weeks": input.window_weeks, "provider": provider,
                      "ai_assisted": bool(content.get("ai_assisted")), "content": content, "updated_at": now}},
        )
        doc = {**existing, "goal": input.goal, "window_weeks": input.window_weeks, "provider": provider,
               "ai_assisted": bool(content.get("ai_assisted")), "content": content, "updated_at": now}
    else:
        doc = {
            "id": str(uuid.uuid4()),
            "user_id": user["id"],
            "project_id": input.project_id,
            "goal": input.goal,
            "window_weeks": input.window_weeks,
            "provider": provider,
            "ai_assisted": bool(content.get("ai_assisted")),
            "content": content,
            "created_at": now,
            "updated_at": now,
        }
        await db.launch_plans.insert_one(doc)

    await db.brain_documents.insert_one(
        new_brain_doc(
            user["id"],
            {
                "project_id": input.project_id,
                "title": f"Launch plan: {project['name']}",
                "category": "launch",
                "content": (content.get("strategy") or "")[:1500],
                "tags": ["launch"],
                "source": "launch",
            },
        )
    )
    return LaunchPlanOut(**doc)


@router.get("/plans/{project_id}", response_model=LaunchPlanOut | None)
async def get_plan(project_id: str, user: dict = Depends(require_user)):
    """Returns null (200) when no plan exists yet — absence is a normal state, not an error."""
    await owned_project(user["id"], project_id)
    doc = await db.launch_plans.find_one({"project_id": project_id, "user_id": user["id"]})
    return LaunchPlanOut(**doc) if doc else None


@router.patch("/plans/{project_id}/checklist", response_model=LaunchPlanOut)
async def toggle_checklist(project_id: str, input: ChecklistToggleIn, user: dict = Depends(require_user)):
    doc = await _owned_plan(user["id"], project_id)
    checklist = doc["content"].get("checklist", [])
    item = next((c for c in checklist if c.get("id") == input.item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Checklist item not found")
    item["done"] = input.done
    now = utcnow()
    await db.launch_plans.update_one(
        {"project_id": project_id}, {"$set": {"content.checklist": checklist, "updated_at": now}}
    )
    return LaunchPlanOut(**{**doc, "content": {**doc["content"], "checklist": checklist}, "updated_at": now})


@router.post("/plans/{project_id}/push-tasks", response_model=dict, status_code=201)
async def push_tasks(project_id: str, user: dict = Depends(require_user)):
    """Turn every unchecked checklist item into a dashboard task (idempotent by title)."""
    plan = await _owned_plan(user["id"], project_id)
    checklist = plan["content"].get("checklist", [])
    existing = await db.tasks.find({"project_id": project_id, "module": "launch"}).to_list(500)
    existing_titles = {t["title"] for t in existing}
    now = utcnow()
    created = 0
    for item in checklist:
        if item.get("done") or item["label"] in existing_titles:
            continue
        task = new_task_doc(
            user["id"],
            {
                "project_id": project_id,
                "title": item["label"][:200],
                "notes": f"From launch checklist — {item.get('group', '')}",
                "priority": "medium",
                "due_date": None,
                "module": "launch",
            },
        )
        await db.tasks.insert_one(task)
        created += 1
    return {"created": created}
