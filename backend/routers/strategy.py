"""Strategy module: editable strategy documents (canvas, GTM, pricing, roadmap, SWOT)."""

import uuid

from fastapi import APIRouter, Depends, HTTPException

from ai import service as ai_service
from ai.providers import AIError
from lib.retrieval import project_context
from lib.auth import owned_project, require_user, utcnow
from lib.db import db
from models.brain import new_brain_doc
from models.modules import StrategyDocOut, StrategyDocUpdate, StrategyGenerateIn

router = APIRouter(prefix="/strategy", tags=["strategy"])


async def _owned_doc(user_id: str, doc_id: str) -> dict:
    doc = await db.strategy_docs.find_one({"id": doc_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Strategy document not found")
    return doc


@router.post("/docs", response_model=StrategyDocOut, status_code=201)
async def generate_doc(input: StrategyGenerateIn, user: dict = Depends(require_user)):
    project = await owned_project(user["id"], input.project_id)
    try:
        content, provider = await ai_service.generate_structured(
            "strategy",
            {
                "project_name": project["name"],
                "idea": project.get("description", ""),
                "stage": project.get("stage", ""),
                "focus": input.focus,
                "_context": await project_context(user["id"], project, input.focus or "strategy"),
            },
        )
    except AIError:
        raise

    now = utcnow()
    doc = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "project_id": input.project_id,
        "title": f"Strategy: {project['name']}",
        "focus": input.focus.strip(),
        "provider": provider,
        "ai_assisted": bool(content.get("ai_assisted")),
        "content": content,
        "created_at": now,
        "updated_at": now,
    }
    await db.strategy_docs.insert_one(doc)
    await db.brain_documents.insert_one(
        new_brain_doc(
            user["id"],
            {
                "project_id": input.project_id,
                "title": f"Strategy: {project['name']}",
                "category": "strategy",
                "content": (content.get("summary") or "")[:1500],
                "tags": ["strategy"],
                "source": "strategy",
            },
        )
    )
    await db.projects.update_one({"id": input.project_id}, {"$set": {"updated_at": now}})
    return StrategyDocOut(**doc)


@router.get("/docs", response_model=list[StrategyDocOut])
async def list_docs(project_id: str, user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    docs = await db.strategy_docs.find({"project_id": project_id, "user_id": user["id"]}).sort("updated_at", -1).to_list(200)
    return [StrategyDocOut(**d) for d in docs]


@router.patch("/docs/{doc_id}", response_model=StrategyDocOut)
async def update_doc(doc_id: str, input: StrategyDocUpdate, user: dict = Depends(require_user)):
    await _owned_doc(user["id"], doc_id)
    updates = {k: v for k, v in input.model_dump(exclude_unset=True).items() if v is not None}
    if updates:
        updates["updated_at"] = utcnow()
        await db.strategy_docs.update_one({"id": doc_id}, {"$set": updates})
    return StrategyDocOut(**(await _owned_doc(user["id"], doc_id)))


@router.delete("/docs/{doc_id}", response_model=dict)
async def delete_doc(doc_id: str, user: dict = Depends(require_user)):
    await _owned_doc(user["id"], doc_id)
    await db.strategy_docs.delete_one({"id": doc_id})
    return {"ok": True}
