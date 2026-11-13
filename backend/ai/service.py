"""AI service facade used by routers. Chooses between the configured provider
and the demo generators; attaches provider metadata to every output."""

import logging

from ai import config, demo_generators, prompts
from ai.providers import AIError, extract_json, get_provider

logger = logging.getLogger(__name__)


def mode() -> dict:
    return config.status()


async def generate_structured(task: str, inputs: dict) -> tuple[dict, str]:
    """Generate a structured document. Returns (content_dict, provider_name)."""
    provider = get_provider()
    if provider is None:
        generator = {
            "discover": lambda: demo_generators.discover_report(inputs.get("query", ""), inputs.get("industry", "")),
            "validate": lambda: demo_generators.validate_report(
                inputs.get("idea", ""), inputs.get("customer", ""), inputs.get("solution", "")
            ),
            "strategy": lambda: demo_generators.strategy_doc(
                inputs.get("project_name", ""), inputs.get("idea", ""), inputs.get("stage", ""),
                inputs.get("focus", ""),
            ),
            "brand": lambda: demo_generators.brand_kit(inputs.get("project_name", ""), inputs.get("notes", "")),
            "launch": lambda: demo_generators.launch_plan(
                inputs.get("project_name", ""), inputs.get("stage", ""), inputs.get("goal", ""),
                inputs.get("window_weeks", 6),
            ),
        }.get(task)
        if generator is None:
            raise AIError(f"No demo generator for task '{task}'.")
        return generator(), "demo"

    schema_hints: dict[str, str] = {
        "discover": (
            "Produce a market research brief with keys: market_overview (string), customer_problems (array of "
            "{problem, verify_by}), opportunities (array of {opportunity, why}), target_customers (array of "
            "{persona, profile, where_to_find}), competitor_landscape ({note, research_targets: array, "
            "compare_on: array}), business_models (array of {model, consider}), risks_and_limitations (array of "
            "strings), open_questions (array of strings)."
        ),
        "validate": (
            "Produce a validation report with keys: core_hypothesis, customer_problem, proposed_solution (strings), "
            "evidence_available (array of strings), unverified_assumptions (array of {assumption, risk_if_wrong, test}), "
            "risks (array of strings), suggested_experiments (array of {name, method, success_criteria}), "
            "validation_checklist (array of strings)."
        ),
        "strategy": (
            "Produce a strategy document with keys: summary, canvas ({key_partners, key_activities, key_resources, "
            "value_proposition, customer_relationships, channels, customer_segments, cost_structure, revenue_streams}), "
            "revenue_models (array of {model, when, watch_out}), pricing_strategy ({principles: array, next_step}), "
            "go_to_market (array of {phase, play}), positioning ({for, who, product_name, is_a, that, unlike, we}), "
            "acquisition_channels (array of {channel, best_for, effort}), roadmap ({now: array, next: array, later: array}), "
            "swot ({strengths, weaknesses, opportunities, threats})."
        ),
        "brand": (
            "Produce a brand kit with keys: name_candidates (array of {name, rationale}), positioning, personality "
            "(array of strings), voice ({we_sound_like: array, we_never: array}), mission, vision, tagline_options "
            "(array of strings), messaging (array of {pillar, message}), target_audience."
        ),
        "launch": (
            "Produce a launch plan with keys: strategy, phases (array of {phase, window, items: array of strings}), "
            "checklist (array of {id, label, group}), marketing_channels (array of {channel, tactic}), "
            "social_content_ideas (array of strings), email_campaigns (array of {campaign, angle}), landing_copy "
            "({headline, subhead, cta, sections: array}), acquisition_plan (array of {step, detail})."
        ),
    }
    hint = schema_hints.get(task)
    if hint is None:
        raise AIError(f"Unknown structured task '{task}'.")

    context = inputs.pop("_context", "")
    system = prompts.TASK_PROMPTS[config.TASK_ANALYSIS]
    user = f"CONTEXT ABOUT THE BUSINESS:\n{context}\n\nTASK INPUTS: {inputs}\n\nDOCUMENT SPEC: {hint}"
    text = await provider.complete(config.TASK_ANALYSIS, system, user, json_mode=True)
    data = extract_json(text)
    data["ai_assisted"] = True
    return data, provider.name


async def chat_reply(
    project_name: str,
    stage: str,
    description: str,
    brain_docs: list[dict],
    recent_messages: list[dict],
    message: str,
) -> tuple[str, str]:
    """Returns (reply_text, provider_name)."""
    provider = get_provider()
    if provider is None:
        note_titles = [d.get("title", "") for d in brain_docs if d.get("title")]
        return demo_generators.chat_reply(project_name, stage, note_titles, message), "demo"

    context = prompts.build_context(project_name, stage, description, brain_docs, recent_messages)
    system = prompts.TASK_PROMPTS[config.TASK_CHAT] + (
        "\n\nBUSINESS CONTEXT:\n" + context if context else ""
    )
    text = await provider.complete(config.TASK_CHAT, system, message)
    return text, provider.name


async def embed(texts: list[str]) -> list[list[float]] | None:
    """Semantic embeddings when an embedding model is configured; None otherwise."""
    provider = get_provider()
    if provider is None or not config.ROUTES[config.TASK_EMBEDDINGS]:
        return None
    try:
        return await provider.embed(texts)
    except AIError as exc:
        logger.warning("Embedding unavailable, falling back to text search: %s", exc)
        return None
