"""Projects + onboarding. Every project belongs to exactly one user."""

import uuid

from fastapi import APIRouter, Depends, HTTPException

from lib.auth import require_user, utcnow
from lib.db import db
from models.projects import (
    OnboardingCompleteIn,
    OnboardingOut,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
    new_project_doc,
)

router = APIRouter(tags=["projects"])

PROJECT_CASCADE = [
    "onboarding_responses", "tasks", "goals", "brain_documents",
    "research_reports", "validation_reports", "validation_experiments",
    "strategy_docs", "financial_assumptions", "brand_profiles",
    "product_docs", "launch_plans", "conversations", "messages",
]


async def _project_out(user_id: str, project_id: str) -> ProjectOut:
    doc = await db.projects.find_one({"id": project_id, "owner_id": user_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Project not found")
    return ProjectOut(**doc)


@router.get("/projects", response_model=list[ProjectOut])
async def list_projects(user: dict = Depends(require_user)):
    docs = await db.projects.find({"owner_id": user["id"], "status": {"$ne": "archived"}}).sort("updated_at", -1).to_list(100)
    return [ProjectOut(**d) for d in docs]


@router.post("/projects", response_model=ProjectOut, status_code=201)
async def create_project(input: ProjectCreate, user: dict = Depends(require_user)):
    doc = new_project_doc(user["id"], input.name.strip(), input.description.strip(), input.stage)
    await db.projects.insert_one(doc)
    await db.users.update_one({"id": user["id"]}, {"$set": {"active_project_id": doc["id"]}})
    return ProjectOut(**doc)


@router.get("/projects/{project_id}", response_model=ProjectOut)
async def get_project(project_id: str, user: dict = Depends(require_user)):
    return await _project_out(user["id"], project_id)


@router.patch("/projects/{project_id}", response_model=ProjectOut)
async def update_project(project_id: str, input: ProjectUpdate, user: dict = Depends(require_user)):
    await _project_out(user["id"], project_id)
    updates = {k: v for k, v in input.model_dump(exclude_unset=True).items() if v is not None}
    if updates:
        updates["updated_at"] = utcnow()
        await db.projects.update_one({"id": project_id}, {"$set": updates})
    return await _project_out(user["id"], project_id)


@router.delete("/projects/{project_id}", response_model=dict)
async def delete_project(project_id: str, user: dict = Depends(require_user)):
    await _project_out(user["id"], project_id)
    for collection in PROJECT_CASCADE:
        key = "project_id" if collection != "messages" else "conversation_id"
        if collection == "messages":
            conv_ids = [c["id"] for c in await db.conversations.find({"project_id": project_id}).to_list(500)]
            await db.messages.delete_many({"conversation_id": {"$in": conv_ids}})
        else:
            await db[collection].delete_many({key: project_id})
    await db.projects.delete_one({"id": project_id})
    return {"ok": True}


@router.post("/onboarding/complete", response_model=ProjectOut, status_code=201)
async def onboarding_complete(input: OnboardingCompleteIn, user: dict = Depends(require_user)):
    """Create the first project from onboarding, or update answers in edit mode."""
    now = utcnow()
    answers = [a.model_dump() for a in input.answers]
    description = answers[0]["answer"].strip()[:2000]

    if input.project_id:
        project = await db.projects.find_one({"id": input.project_id, "owner_id": user["id"]})
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        await db.projects.update_one(
            {"id": input.project_id},
            {"$set": {"name": input.project_name.strip(), "description": description, "stage": input.stage, "updated_at": now}},
        )
        project_id = input.project_id
    else:
        project = new_project_doc(user["id"], input.project_name.strip(), description, input.stage)
        await db.projects.insert_one(project)
        project_id = project["id"]

    await db.onboarding_responses.update_one(
        {"project_id": project_id},
        {
            "$set": {
                "stage": input.stage,
                "answers": answers,
                "user_id": user["id"],
                "updated_at": now,
            },
            "$setOnInsert": {"id": project_id, "created_at": now},
        },
        upsert=True,
    )

    # Seed/refresh Business Brain records from onboarding answers.
    await db.brain_documents.delete_many({"project_id": project_id, "source": "onboarding"})
    brain_docs = []
    for a in answers:
        brain_docs.append(
            {
                "id": str(uuid.uuid4()),
                "user_id": user["id"],
                "project_id": project_id,
                "title": a["question"],
                "category": "idea",
                "content": a["answer"],
                "tags": ["onboarding"],
                "source": "onboarding",
                "created_at": now,
                "updated_at": now,
            }
        )
    if brain_docs:
        await db.brain_documents.insert_many(brain_docs)

    await db.projects.update_one({"id": project_id}, {"$set": {"updated_at": now}})
    await db.users.update_one({"id": user["id"]}, {"$set": {"onboarding_completed": True, "active_project_id": project_id}})
    return await _project_out(user["id"], project_id)


@router.get("/onboarding/{project_id}", response_model=OnboardingOut)
async def get_onboarding(project_id: str, user: dict = Depends(require_user)):
    doc = await db.onboarding_responses.find_one({"project_id": project_id, "user_id": user["id"]})
    if not doc:
        raise HTTPException(status_code=404, detail="No onboarding answers saved for this project")
    return OnboardingOut(**doc)
