"""Financials module: assumptions (user-entered) + projections (pure formulas)."""

import uuid

from fastapi import APIRouter, Depends

from lib.auth import owned_project, require_user, utcnow
from lib.db import db
from lib.finance import compute_projections, default_assumptions
from models.modules import FinancialAssumptionsIn, FinancialAssumptionsOut, ProjectionsOut

router = APIRouter(prefix="/financials", tags=["financials"])


async def _get_assumptions(project_id: str) -> dict | None:
    return await db.financial_assumptions.find_one({"project_id": project_id})


@router.get("/{project_id}/assumptions", response_model=FinancialAssumptionsOut)
async def get_assumptions(project_id: str, user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    doc = await _get_assumptions(project_id)
    if not doc:
        # Return a neutral skeleton so the form starts prefilled with structure.
        defaults = default_assumptions()
        return FinancialAssumptionsOut(project_id=project_id, updated_at=utcnow(), **defaults)
    return FinancialAssumptionsOut(**doc)


@router.put("/{project_id}/assumptions", response_model=FinancialAssumptionsOut)
async def put_assumptions(project_id: str, input: FinancialAssumptionsIn, user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    now = utcnow()
    payload = input.model_dump()
    doc = await _get_assumptions(project_id)
    if doc:
        await db.financial_assumptions.update_one({"project_id": project_id}, {"$set": {**payload, "updated_at": now}})
    else:
        await db.financial_assumptions.insert_one(
            {"id": str(uuid.uuid4()), "user_id": user["id"], "project_id": project_id, **payload, "updated_at": now}
        )
    return FinancialAssumptionsOut(project_id=project_id, updated_at=now, **payload)


@router.get("/{project_id}/projections", response_model=ProjectionsOut)
async def get_projections(project_id: str, scenario: str = "base", user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    doc = await _get_assumptions(project_id)
    assumptions = doc or default_assumptions()
    return ProjectionsOut(**compute_projections(assumptions, scenario=scenario))
