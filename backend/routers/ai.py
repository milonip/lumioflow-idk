"""AI Co-Founder endpoints: status, conversations, chat."""

from fastapi import APIRouter, Depends, HTTPException

from ai import service as ai_service
from lib.auth import owned_project, require_user, utcnow
from lib.db import db
from lib.retrieval import retrieve
from models.ai import (
    AiUsageOut,
    AiStatusOut,
    ChatIn,
    ChatOut,
    ConversationOut,
    MessageOut,
    new_conversation,
    new_message,
)

router = APIRouter(prefix="/ai", tags=["ai"])
status_router = APIRouter(prefix="/ai", tags=["ai"])


async def _owned_conversation(user_id: str, conversation_id: str) -> dict:
    conv = await db.conversations.find_one({"id": conversation_id, "user_id": user_id})
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@status_router.get("/status", response_model=AiStatusOut)
async def ai_status():
    return AiStatusOut(**(await ai_service.status()))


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

    brain_docs, _method = await retrieve(user["id"], input.project_id, input.message)

    history = await db.messages.find({"conversation_id": conversation["id"]}).sort("created_at", 1).to_list(20)
    try:
        reply, provider_name = await ai_service.chat_reply(
            project_name=project["name"],
            stage=project.get("stage", ""),
            description=project.get("description", ""),
            brain_docs=brain_docs,
            recent_messages=history,
            message=input.message.strip(),
        )
    except ai_service.AIError:
        await db.messages.delete_one({"id": user_message["id"]})
        if not input.conversation_id:
            await db.conversations.delete_one({"id": conversation["id"]})
        raise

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


@status_router.get("/usage", response_model=AiUsageOut)
async def my_usage(user: dict = Depends(require_user)):
    """The signed-in founder's own AI usage (last 30 days) and monthly allowance."""
    data = await ai_service.usage_summary(user["id"])
    data["today_cost_usd"] = 0.0  # platform-wide spend is admin-only
    return data
