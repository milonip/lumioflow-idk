"""Discover module: market/problem research reports."""

import uuid

from fastapi import APIRouter, Depends, HTTPException

from ai import service as ai_service
from ai.providers import AIError
from lib.retrieval import project_context
from lib.auth import owned_project, require_user, utcnow
from lib.db import db
from models.brain import new_brain_doc
from models.modules import DiscoverReportOut, DiscoverRequest

router = APIRouter(prefix="/discover", tags=["discover"])


async def _owned_report(user_id: str, report_id: str) -> dict:
    doc = await db.research_reports.find_one({"id": report_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Report not found")
    return doc


@router.post("/reports", response_model=DiscoverReportOut, status_code=201)
async def generate_report(input: DiscoverRequest, user: dict = Depends(require_user)):
    project = await owned_project(user["id"], input.project_id)
    try:
        content, provider = await ai_service.generate_structured(
            "discover", {"query": input.query, "industry": input.industry, "_context": await project_context(user["id"], project, input.query)}
        )
    except AIError:
        raise

    now = utcnow()
    doc = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "project_id": input.project_id,
        "topic": input.query.strip(),
        "industry": input.industry.strip(),
        "provider": provider,
        "ai_assisted": bool(content.get("ai_assisted")),
        "content": content,
        "created_at": now,
        "updated_at": now,
    }
    await db.research_reports.insert_one(doc)

    # Every generated report lands in the Business Brain automatically.
    summary_text = (content.get("market_overview") or "")[:1500]
    await db.brain_documents.insert_one(
        new_brain_doc(
            user["id"],
            {
                "project_id": input.project_id,
                "title": f"Market research: {input.query.strip()[:80]}",
                "category": "market",
                "content": summary_text,
                "tags": ["discover", "research"],
                "source": "discover",
            },
        )
    )
    await db.projects.update_one({"id": input.project_id}, {"$set": {"updated_at": now}})
    return DiscoverReportOut(**doc)


@router.get("/reports", response_model=list[DiscoverReportOut])
async def list_reports(project_id: str, user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    docs = await db.research_reports.find({"project_id": project_id, "user_id": user["id"]}).sort("created_at", -1).to_list(200)
    return [DiscoverReportOut(**d) for d in docs]


@router.get("/reports/{report_id}", response_model=DiscoverReportOut)
async def get_report(report_id: str, user: dict = Depends(require_user)):
    return DiscoverReportOut(**(await _owned_report(user["id"], report_id)))


@router.delete("/reports/{report_id}", response_model=dict)
async def delete_report(report_id: str, user: dict = Depends(require_user)):
    await _owned_report(user["id"], report_id)
    await db.research_reports.delete_one({"id": report_id})
    return {"ok": True}
