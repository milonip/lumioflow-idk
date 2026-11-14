"""Validate module: validation reports + experiment tracking."""

import uuid

from fastapi import APIRouter, Depends, HTTPException

from ai import service as ai_service
from ai.providers import AIError
from lib.retrieval import project_context
from lib.auth import owned_project, require_user, utcnow
from lib.db import db
from models.brain import new_brain_doc
from models.modules import (
    ExperimentCreate,
    ExperimentOut,
    ExperimentUpdate,
    ValidationReportOut,
    ValidationRequest,
)

router = APIRouter(prefix="/validate", tags=["validate"])


async def _owned_report(user_id: str, report_id: str) -> dict:
    doc = await db.validation_reports.find_one({"id": report_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Report not found")
    return doc


async def _owned_experiment(user_id: str, experiment_id: str) -> dict:
    doc = await db.validation_experiments.find_one({"id": experiment_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Experiment not found")
    return doc


@router.post("/reports", response_model=ValidationReportOut, status_code=201)
async def generate_report(input: ValidationRequest, user: dict = Depends(require_user)):
    project = await owned_project(user["id"], input.project_id)
    try:
        content, provider = await ai_service.generate_structured(
            "validate", {"idea": input.idea, "customer": input.customer, "solution": input.solution, "_context": await project_context(user["id"], project, input.idea)}
        )
    except AIError:
        raise

    now = utcnow()
    doc = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "project_id": input.project_id,
        "topic": input.idea.strip()[:120],
        "provider": provider,
        "ai_assisted": bool(content.get("ai_assisted")),
        "content": content,
        "created_at": now,
        "updated_at": now,
    }
    await db.validation_reports.insert_one(doc)
    await db.brain_documents.insert_one(
        new_brain_doc(
            user["id"],
            {
                "project_id": input.project_id,
                "title": f"Validation report: {input.idea.strip()[:80]}",
                "category": "validation",
                "content": (content.get("core_hypothesis") or "")[:1500],
                "tags": ["validate"],
                "source": "validate",
            },
        )
    )
    await db.projects.update_one({"id": input.project_id}, {"$set": {"updated_at": now}})
    return ValidationReportOut(**doc)


@router.get("/reports", response_model=list[ValidationReportOut])
async def list_reports(project_id: str, user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    docs = await db.validation_reports.find({"project_id": project_id, "user_id": user["id"]}).sort("created_at", -1).to_list(200)
    return [ValidationReportOut(**d) for d in docs]


@router.delete("/reports/{report_id}", response_model=dict)
async def delete_report(report_id: str, user: dict = Depends(require_user)):
    await _owned_report(user["id"], report_id)
    await db.validation_reports.delete_one({"id": report_id})
    return {"ok": True}


@router.get("/experiments", response_model=list[ExperimentOut])
async def list_experiments(project_id: str, user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    docs = (
        await db.validation_experiments.find({"project_id": project_id, "user_id": user["id"]})
        .sort("created_at", -1)
        .to_list(500)
    )
    return [ExperimentOut(**d) for d in docs]


@router.post("/experiments", response_model=ExperimentOut, status_code=201)
async def create_experiment(input: ExperimentCreate, user: dict = Depends(require_user)):
    await owned_project(user["id"], input.project_id)
    now = utcnow()
    doc = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        **input.model_dump(),
        "status": "planned",
        "result": "",
        "created_at": now,
        "updated_at": now,
    }
    await db.validation_experiments.insert_one(doc)
    return ExperimentOut(**doc)


@router.patch("/experiments/{experiment_id}", response_model=ExperimentOut)
async def update_experiment(experiment_id: str, input: ExperimentUpdate, user: dict = Depends(require_user)):
    await _owned_experiment(user["id"], experiment_id)
    updates = {k: v for k, v in input.model_dump(exclude_unset=True).items() if v is not None}
    if updates:
        updates["updated_at"] = utcnow()
        await db.validation_experiments.update_one({"id": experiment_id}, {"$set": updates})
    return ExperimentOut(**(await _owned_experiment(user["id"], experiment_id)))


@router.delete("/experiments/{experiment_id}", response_model=dict)
async def delete_experiment(experiment_id: str, user: dict = Depends(require_user)):
    await _owned_experiment(user["id"], experiment_id)
    await db.validation_experiments.delete_one({"id": experiment_id})
    return {"ok": True}
