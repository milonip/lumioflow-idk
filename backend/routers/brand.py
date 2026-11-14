"""Brand & Product module: brand profile + product documents."""

import uuid

from fastapi import APIRouter, Depends, HTTPException

from ai import service as ai_service
from ai.providers import AIError
from lib.retrieval import project_context
from lib.auth import owned_project, require_user, utcnow
from lib.db import db
from models.brain import new_brain_doc
from models.modules import (
    BrandDataUpdate,
    BrandGenerateIn,
    BrandProfileOut,
    ProductDocCreate,
    ProductDocOut,
    ProductDocUpdate,
)

router = APIRouter(prefix="/brand", tags=["brand"])


@router.get("/{project_id}/profile", response_model=BrandProfileOut | None)
async def get_profile(project_id: str, user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    doc = await db.brand_profiles.find_one({"project_id": project_id})
    return BrandProfileOut(**doc) if doc else None


@router.put("/{project_id}/profile", response_model=BrandProfileOut)
async def put_profile(project_id: str, input: BrandDataUpdate, user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    now = utcnow()
    doc = await db.brand_profiles.find_one({"project_id": project_id})
    if doc:
        await db.brand_profiles.update_one({"project_id": project_id}, {"$set": {"data": input.data, "updated_at": now}})
    else:
        doc = {
            "id": str(uuid.uuid4()),
            "user_id": user["id"],
            "project_id": project_id,
            "data": input.data,
            "provider": "manual",
            "created_at": now,
            "updated_at": now,
        }
        await db.brand_profiles.insert_one(doc)
    return BrandProfileOut(**{**doc, "data": input.data, "updated_at": now})


@router.post("/generate", response_model=BrandProfileOut, status_code=201)
async def generate(input: BrandGenerateIn, user: dict = Depends(require_user)):
    project = await owned_project(user["id"], input.project_id)
    try:
        data, provider = await ai_service.generate_structured(
            "brand", {"project_name": project["name"], "notes": input.notes, "_context": await project_context(user["id"], project, input.notes)}
        )
    except AIError:
        raise

    now = utcnow()
    doc = await db.brand_profiles.find_one({"project_id": input.project_id})
    if doc:
        await db.brand_profiles.update_one(
            {"project_id": input.project_id}, {"$set": {"data": data, "provider": provider, "updated_at": now}}
        )
        doc = {**doc, "data": data, "provider": provider, "updated_at": now}
    else:
        doc = {
            "id": str(uuid.uuid4()),
            "user_id": user["id"],
            "project_id": input.project_id,
            "data": data,
            "provider": provider,
            "created_at": now,
            "updated_at": now,
        }
        await db.brand_profiles.insert_one(doc)

    await db.brain_documents.insert_one(
        new_brain_doc(
            user["id"],
            {
                "project_id": input.project_id,
                "title": f"Brand kit: {project['name']}",
                "category": "brand",
                "content": (data.get("positioning") or "")[:1500],
                "tags": ["brand"],
                "source": "brand",
            },
        )
    )
    return BrandProfileOut(**doc)


# ----------------------------------------------------------- product docs --
async def _owned_product_doc(user_id: str, doc_id: str) -> dict:
    doc = await db.product_docs.find_one({"id": doc_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Product document not found")
    return doc


@router.get("/{project_id}/product-docs", response_model=list[ProductDocOut])
async def list_product_docs(project_id: str, user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    docs = await db.product_docs.find({"project_id": project_id, "user_id": user["id"]}).sort("updated_at", -1).to_list(200)
    return [ProductDocOut(**d) for d in docs]


@router.post("/{project_id}/product-docs", response_model=ProductDocOut, status_code=201)
async def create_product_doc(project_id: str, input: ProductDocCreate, user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    now = utcnow()
    doc = {"id": str(uuid.uuid4()), "user_id": user["id"], "project_id": project_id, **input.model_dump(), "created_at": now, "updated_at": now}
    await db.product_docs.insert_one(doc)
    return ProductDocOut(**doc)


@router.patch("/product-docs/{doc_id}", response_model=ProductDocOut)
async def update_product_doc(doc_id: str, input: ProductDocUpdate, user: dict = Depends(require_user)):
    await _owned_product_doc(user["id"], doc_id)
    updates = {k: v for k, v in input.model_dump(exclude_unset=True).items() if v is not None}
    if updates:
        updates["updated_at"] = utcnow()
        await db.product_docs.update_one({"id": doc_id}, {"$set": updates})
    return ProductDocOut(**(await _owned_product_doc(user["id"], doc_id)))


@router.delete("/product-docs/{doc_id}", response_model=dict)
async def delete_product_doc(doc_id: str, user: dict = Depends(require_user)):
    await _owned_product_doc(user["id"], doc_id)
    await db.product_docs.delete_one({"id": doc_id})
    return {"ok": True}
