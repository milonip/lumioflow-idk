"""Business Brain retrieval, always scoped to one project of one user.

semantic: cosine similarity over stored embeddings (only when AI_MODEL_EMBEDDINGS
is configured AND the docs have been embedded). Otherwise keyword overlap.
Callers receive which method was used so the UI never over-claims."""

import math
import re

from ai import service as ai_service
from lib.auth import utcnow
from lib.db import db


def _doc_text(doc: dict) -> str:
    return f"{doc.get('title', '')}\n{doc.get('content', '')}"[:8000]


async def embed_doc(doc_id: str) -> None:
    """Best-effort: store an embedding for one record. No-op when embeddings are off."""
    doc = await db.brain_documents.find_one({"id": doc_id})
    if not doc:
        return
    vectors = await ai_service.embed([_doc_text(doc)])
    if vectors:
        await db.brain_documents.update_one(
            {"id": doc_id},
            {"$set": {"embedding": vectors[0], "embedding_model": ai_service.config.ROUTES["embeddings"], "embedded_at": utcnow()}},
        )


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def keyword_rank(docs: list[dict], query: str, limit: int) -> list[dict]:
    words = {w for w in re.findall(r"[a-z0-9]+", query.lower()) if len(w) > 3}
    scored = [(len(words & set(re.findall(r"[a-z0-9]+", _doc_text(d).lower()))), d) for d in docs]
    scored.sort(key=lambda p: (p[0], p[1].get("updated_at")), reverse=True)
    return [d for _, d in scored[:limit]]


async def retrieve(user_id: str, project_id: str, query: str, limit: int = 6) -> tuple[list[dict], str]:
    docs = await db.brain_documents.find({"project_id": project_id, "user_id": user_id}).to_list(1000)
    embedded = [d for d in docs if d.get("embedding")]
    if embedded and ai_service.embeddings_enabled():
        qv = await ai_service.embed([query])
        if qv:
            ranked = sorted(embedded, key=lambda d: _cosine(qv[0], d["embedding"]), reverse=True)
            return ranked[:limit], "semantic"
    return keyword_rank(docs, query, limit), "keyword"
