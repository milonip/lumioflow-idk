"""AI Co-Founder endpoints: status, conversations, chat."""

from fastapi import APIRouter, Depends, HTTPException

from ai import service as ai_service
from lib.auth import owned_project, require_user, utcnow
from lib.db import db
from models.ai import (
    AiStatusOut,
    ChatIn,
    ChatOut,
    ConversationOut,
    MessageOut,
    new_conversation,
    new_message,
)

router = APIRouter(prefix="/ai", tags=["ai"])


async def _owned_conversation(user_id: str, conversation_id: str) -> dict:
    conv = await db.conversations.find_one({"id": conversation_id, "user_id": user_id})
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@router.get("/status", response_model=AiStatusOut)
async def ai_status():
    return AiStatusOut(**ai_service.mode())


@router.get("/conversations", response_model=list[ConversationOut])
async def list_conversations(project_id: str, user: dict = Depends(require_user)):
    await owned_project(user["id"], project_id)
    docs = await db.conversations.find({"project_id": project_id, "user_id": user["id"]}).sort("updated_at", -1).to_list(200)
    return [ConversationOut(**d) for d in docs]


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
async def list_messages(conversation_id: str, user: dict = Depends(require_user)):
    await _owned_conversation(user["id"], conversation_id)
    docs = await db.messages.find({"conversation_id": conversation_id}).sort("created_at", 1).to_list(1000)
    return [MessageOut(**d) for d in docs]


@router.delete("/conversations/{conversation_id}", response_model=dict)
async def delete_conversation(conversation_id: str, user: dict = Depends(require_user)):
    await _owned_conversation(user["id"], conversation_id)
    await db.messages.delete_many({"conversation_id": conversation_id})
    await db.conversations.delete_one({"id": conversation_id})
    return {"ok": True}


@router.post("/chat", response_model=ChatOut)
async def chat(input: ChatIn, user: dict = Depends(require_user)):
    project = await owned_project(user["id"], input.project_id)

    if input.conversation_id:
        conversation = await _owned_conversation(user["id"], input.conversation_id)
    else:
        title = input.message.strip()[:60]
        conversation = new_conversation(user["id"], input.project_id, title)
        await db.conversations.insert_one(conversation)

    user_message = new_message(
        conversation["id"], input.project_id, user["id"], "user", input.message.strip(), "user"
    )
    await db.messages.insert_one(user_message)

    # Build Business Brain context: keyword overlap with the message first, recency as tiebreak.
    all_docs = await db.brain_documents.find({"project_id": input.project_id}).to_list(200)
    words = {w.lower() for w in input.message.split() if len(w) > 3}
    scored = []
    for doc in all_docs:
        text = f"{doc.get('title', '')} {doc.get('content', '')}".lower()
        overlap = len(words & set(text.split()))
        scored.append((overlap, doc))
    scored.sort(key=lambda pair: (pair[0], pair[1].get("updated_at")), reverse=True)
    brain_docs = [doc for _, doc in scored[:6]]

    history = await db.messages.find({"conversation_id": conversation["id"]}).sort("created_at", 1).to_list(20)
    reply, provider_name = await ai_service.chat_reply(
        project_name=project["name"],
        stage=project.get("stage", ""),
        description=project.get("description", ""),
        brain_docs=brain_docs,
        recent_messages=history,
        message=input.message.strip(),
    )

    assistant_message = new_message(
        conversation["id"], input.project_id, user["id"], "assistant", reply, provider_name
    )
    await db.messages.insert_one(assistant_message)
    now = utcnow()
    await db.conversations.update_one({"id": conversation["id"]}, {"$set": {"updated_at": now}})

    return ChatOut(
        conversation=ConversationOut(**{**conversation, "updated_at": now}),
        user_message=MessageOut(**user_message),
        assistant_message=MessageOut(**assistant_message),
    )
