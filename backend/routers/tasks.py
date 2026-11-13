"""Tasks and goals CRUD."""

from fastapi import APIRouter, Depends, HTTPException

from lib.auth import owned_project, require_user, utcnow
from lib.db import db
from models.workspace import (
    GoalCreate,
    GoalOut,
    GoalUpdate,
    TaskCreate,
    TaskOut,
    TaskUpdate,
    new_goal_doc,
    new_task_doc,
)

router = APIRouter(tags=["workspace"])


async def _owned_task(user_id: str, task_id: str) -> dict:
    doc = await db.tasks.find_one({"id": task_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Task not found")
    return doc


async def _owned_goal(user_id: str, goal_id: str) -> dict:
    doc = await db.goals.find_one({"id": goal_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Goal not found")
    return doc


@router.get("/tasks", response_model=list[TaskOut])
async def list_tasks(project_id: str, user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    docs = await db.tasks.find({"project_id": project_id, "user_id": user["id"]}).sort("created_at", -1).to_list(1000)
    return [TaskOut(**d) for d in docs]


@router.post("/tasks", response_model=TaskOut, status_code=201)
async def create_task(input: TaskCreate, user: dict = Depends(require_user)):
    await owned_project(user["id"], input.project_id)
    doc = new_task_doc(user["id"], input.model_dump())
    await db.tasks.insert_one(doc)
    return TaskOut(**doc)


@router.patch("/tasks/{task_id}", response_model=TaskOut)
async def update_task(task_id: str, input: TaskUpdate, user: dict = Depends(require_user)):
    await _owned_task(user["id"], task_id)
    updates = {k: v for k, v in input.model_dump(exclude_unset=True).items() if v is not None}
    if updates:
        updates["updated_at"] = utcnow()
        if "completed" in updates:  # feeds "completed this week" in the Monday digest
            updates["completed_at"] = updates["updated_at"] if updates["completed"] else None
        await db.tasks.update_one({"id": task_id}, {"$set": updates})
    return TaskOut(**(await _owned_task(user["id"], task_id)))


@router.delete("/tasks/{task_id}", response_model=dict)
async def delete_task(task_id: str, user: dict = Depends(require_user)):
    await _owned_task(user["id"], task_id)
    await db.tasks.delete_one({"id": task_id})
    return {"ok": True}


@router.get("/goals", response_model=list[GoalOut])
async def list_goals(project_id: str, user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    docs = await db.goals.find({"project_id": project_id, "user_id": user["id"]}).sort("created_at", -1).to_list(1000)
    return [GoalOut(**d) for d in docs]


@router.post("/goals", response_model=GoalOut, status_code=201)
async def create_goal(input: GoalCreate, user: dict = Depends(require_user)):
    await owned_project(user["id"], input.project_id)
    doc = new_goal_doc(user["id"], input.model_dump())
    await db.goals.insert_one(doc)
    return GoalOut(**doc)


@router.patch("/goals/{goal_id}", response_model=GoalOut)
async def update_goal(goal_id: str, input: GoalUpdate, user: dict = Depends(require_user)):
    await _owned_goal(user["id"], goal_id)
    updates = {k: v for k, v in input.model_dump(exclude_unset=True).items() if v is not None}
    if updates:
        updates["updated_at"] = utcnow()
        await db.goals.update_one({"id": goal_id}, {"$set": updates})
    return GoalOut(**(await _owned_goal(user["id"], goal_id)))


@router.delete("/goals/{goal_id}", response_model=dict)
async def delete_goal(goal_id: str, user: dict = Depends(require_user)):
    await _owned_goal(user["id"], goal_id)
    await db.goals.delete_one({"id": goal_id})
    return {"ok": True}
