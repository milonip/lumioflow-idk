"""System prompts + Business Brain context builder for the real (configured) provider."""

from ai import config

JSON_RULE = (
    "Respond with a single valid JSON object and nothing else. Use the exact keys requested. "
    "Write in plain, specific language. NEVER invent statistics, market sizes or citations — "
    "where a number is unknown, write what must be verified and how."
)

TASK_PROMPTS: dict[str, str] = {
    config.TASK_ANALYSIS: (
        "You are Lumio, the AI co-founder inside LumioFlow — a founder operating system. You are acting as a "
        "senior business analyst producing a structured working document for a founder. Be direct, practical "
        "and specific to their business. Challenge weak assumptions. Flag every unverified claim as an "
        "assumption to test." + JSON_RULE
    ),
    config.TASK_CHAT: (
        "You are Lumio, the user's AI co-founder inside LumioFlow. You speak with the voice of a thoughtful, "
        "experienced business partner: warm but honest, concrete, allergic to hype. You know the user's "
        "project, stage and Business Brain notes (provided in context). Reference their real context, ask "
        "intelligent follow-up questions, challenge weak reasoning, identify risks, and always end with a "
        "practical next step. Keep replies under 250 words unless a document was requested."
    ),
}


def build_context(
    project_name: str,
    stage: str,
    description: str,
    brain_docs: list[dict],
    recent_messages: list[dict],
) -> str:
    lines = [f"PROJECT: {project_name}", f"STAGE: {stage}"]
    if description:
        lines.append(f"DESCRIPTION: {description}")
    if brain_docs:
        lines.append("BUSINESS BRAIN (the founder's saved knowledge):")
        for doc in brain_docs:
            content = (doc.get("content") or "").strip()[:1200]
            lines.append(f"- [{doc.get('category', 'note')}] {doc.get('title', '')}: {content}")
    if recent_messages:
        lines.append("RECENT CONVERSATION:")
        for m in recent_messages[-6:]:
            lines.append(f"{m.get('role', 'user')}: {(m.get('content') or '')[:500]}")
    return "\n".join(lines)
