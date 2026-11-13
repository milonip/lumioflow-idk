"""Business Brain: the founder's central knowledge store. The AI Co-Founder
reads from this collection for context."""

import re
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException

from ai import service as ai_service
from lib.auth import owned_project, require_user, utcnow
from lib.db import db
from models.brain import (
    BrainDocCreate,
    BrainDocOut,
    BrainDocUpdate,
    BrainSummaryOut,
    new_brain_doc,
)

router = APIRouter(prefix="/brain", tags=["brain"])


async def _owned_doc(user_id: str, doc_id: str) -> dict:
    doc = await db.brain_documents.find_one({"id": doc_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.get("/summary", response_model=BrainSummaryOut)
async def summary(project_id: str, user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    docs = await db.brain_documents.find({"project_id": project_id}).to_list(5000)
    counts = Counter(d.get("category", "note") for d in docs)
    recent = sorted(docs, key=lambda d: d.get("updated_at"), reverse=True)[:5]
    return BrainSummaryOut(
        total=len(docs),
        by_category=dict(counts),
        recent=[BrainDocOut(**d) for d in recent],
    )


@router.get("", response_model=list[BrainDocOut])
@router.get("/", response_model=list[BrainDocOut])
async def list_docs(
    project_id: str,
    q: str = "",
    category: str = "",
    user: dict = Depends(require_user),
):
    await owned_project(user["id"], project_id)
    query: dict = {"project_id": project_id, "user_id": user["id"]}
    if category:
        query["category"] = category
    if q.strip():
        escaped = re.escape(q.strip())
        query["$or"] = [
            {"title": {"$regex": escaped, "$options": "i"}},
            {"content": {"$regex": escaped, "$options": "i"}},
            {"tags": {"$regex": escaped, "$options": "i"}},
        ]
    docs = await db.brain_documents.find(query).sort("updated_at", -1).to_list(500)
    return [BrainDocOut(**d) for d in docs]


@router.post("", response_model=BrainDocOut, status_code=201)
@router.post("/", response_model=BrainDocOut, status_code=201)
async def create_doc(input: BrainDocCreate, user: dict = Depends(require_user)):
    await owned_project(user["id"], input.project_id)
    doc = new_brain_doc(user["id"], input.model_dump())
    await db.brain_documents.insert_one(doc)
    return BrainDocOut(**doc)


@router.patch("/{doc_id}", response_model=BrainDocOut)
async def update_doc(doc_id: str, input: BrainDocUpdate, user: dict = Depends(require_user)):
    await _owned_doc(user["id"], doc_id)
    updates = {k: v for k, v in input.model_dump(exclude_unset=True).items() if v is not None}
    if updates:
        updates["updated_at"] = utcnow()
        await db.brain_documents.update_one({"id": doc_id}, {"$set": updates})
    return BrainDocOut(**(await _owned_doc(user["id"], doc_id)))


@router.delete("/{doc_id}", response_model=dict)
async def delete_doc(doc_id: str, user: dict = Depends(require_user)):
    await _owned_doc(user["id"], doc_id)
    await db.brain_documents.delete_one({"id": doc_id})
    return {"ok": True}
