"""Business Brain: the founder's central knowledge store. The AI Co-Founder
reads from this collection for context."""

import re

import io

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile

from lib.auth import owned_project, require_user, utcnow
from lib.retrieval import embed_doc, retrieve
from lib.db import db
from models.brain import (
    BrainDocCreate,
    BrainDocOut,
    BrainDocUpdate,
    BrainSummaryOut,
    BrainSearchOut,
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
    pipeline = [{"$match": {"project_id": project_id, "user_id": user["id"]}}, {"$group": {"_id": "$category", "n": {"$sum": 1}}}]
    counts = {r["_id"] or "note": r["n"] async for r in db.brain_documents.aggregate(pipeline)}
    recent = await db.brain_documents.find({"project_id": project_id, "user_id": user["id"]}, {"embedding": 0}).sort("updated_at", -1).to_list(5)
    return BrainSummaryOut(
        total=sum(counts.values()),
        by_category=counts,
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
    docs = await db.brain_documents.find(query, {"embedding": 0}).sort("updated_at", -1).to_list(500)
    return [BrainDocOut(**d) for d in docs]


@router.post("", response_model=BrainDocOut, status_code=201)
@router.post("/", response_model=BrainDocOut, status_code=201)
async def create_doc(input: BrainDocCreate, background: BackgroundTasks, user: dict = Depends(require_user)):
    await owned_project(user["id"], input.project_id)
    doc = new_brain_doc(user["id"], input.model_dump())
    await db.brain_documents.insert_one(doc)
    background.add_task(embed_doc, doc["id"])
    return BrainDocOut(**doc)


MAX_UPLOAD_BYTES = 5 * 1024 * 1024


def _extract_text(filename: str, data: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((page.extract_text() or "") for page in reader.pages[:200])
    if name.endswith(".docx"):
        from docx import Document
        return "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)
    if name.endswith((".txt", ".md", ".csv", ".json")):
        return data.decode("utf-8", errors="replace")
    raise HTTPException(status_code=415, detail="Supported files: PDF, DOCX, TXT, MD, CSV, JSON.")


@router.post("/upload", response_model=BrainDocOut, status_code=201)
async def upload_doc(
    background: BackgroundTasks,
    project_id: str = Form(...),
    file: UploadFile = File(...),
    user: dict = Depends(require_user),
):
    await owned_project(user["id"], project_id)
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 5 MB).")
    try:
        text = _extract_text(file.filename or "", data).strip()
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=422, detail="Could not read this file. Is it a valid, non-encrypted document?")
    if not text:
        raise HTTPException(status_code=422, detail="No readable text found (scanned PDFs need OCR, which isn't supported yet).")
    doc = new_brain_doc(user["id"], {
        "project_id": project_id, "title": (file.filename or "Uploaded document")[:160], "category": "document",
        "content": text[:20000], "tags": ["upload"], "source": "upload",
    })
    doc.update({"file_name": file.filename, "file_size": len(data), "truncated": len(text) > 20000})
    await db.brain_documents.insert_one(doc)
    background.add_task(embed_doc, doc["id"])
    return BrainDocOut(**doc)


@router.get("/search", response_model=BrainSearchOut)
async def semantic_search(project_id: str, q: str, user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    docs, method = await retrieve(user["id"], project_id, q, limit=10)
    return BrainSearchOut(method=method, results=[BrainDocOut(**d) for d in docs])


@router.patch("/{doc_id}", response_model=BrainDocOut)
async def update_doc(doc_id: str, input: BrainDocUpdate, background: BackgroundTasks, user: dict = Depends(require_user)):
    await _owned_doc(user["id"], doc_id)
    updates = {k: v for k, v in input.model_dump(exclude_unset=True).items() if v is not None}
    if updates:
        updates["updated_at"] = utcnow()
        await db.brain_documents.update_one({"id": doc_id}, {"$set": updates, "$unset": {"embedding": ""}})
        background.add_task(embed_doc, doc_id)
    return BrainDocOut(**(await _owned_doc(user["id"], doc_id)))


@router.delete("/{doc_id}", response_model=dict)
async def delete_doc(doc_id: str, user: dict = Depends(require_user)):
    await _owned_doc(user["id"], doc_id)
    await db.brain_documents.delete_one({"id": doc_id})
    return {"ok": True}
