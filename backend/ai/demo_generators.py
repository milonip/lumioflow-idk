"""Demo generators — deterministic, template-based outputs built ONLY from the
user's own inputs. They never invent statistics. Every output is surfaced in
the UI with a clear "Demo mode" badge, and routers attach provider="demo".

When a real provider is configured (ai.config.is_configured()), none of this
code runs — the OpenAI-compatible provider generates the same schemas instead.
"""

from urllib.parse import quote


def _title_case(text: str) -> str:
    return text.strip().strip(".").capitalize() if text.strip() else text


def _kw(text: str, stop: int = 12) -> str:
    words = [w for w in "".join(c if c.isalnum() else " " for c in text).split() if len(w) > 2]
    return " ".join(words[:stop]) if words else text.strip()


# ---------------------------------------------------------------- discover --
def discover_report(query: str, industry: str) -> dict:
    topic = _kw(query) or "this problem space"
    industry = industry.strip() or "the relevant industry"
    return {
        "market_overview": (
            f"You are exploring: \"{_title_case(query)}\" within {industry}. "
            "This overview is a framing, not verified market data: map the market yourself before "
            "acting — identify who already sells into it, how customers solve this problem today, and "
            "which regulations or platforms shape it. Use the questions in each section below as your "
            "research plan, and record verified figures only when you find primary sources."
        ),
        "customer_problems": [
            {
                "problem": f" people affected by \"{topic}\" currently rely on workarounds (spreadsheets, manual steps, generic tools).",
                "verify_by": "5-10 customer conversations asking how they handle this today and what it costs them.",
            },
            {
                "problem": "the problem is frequent or painful enough that people actively look for alternatives.",
                "verify_by": "Search forums, communities and review sites for complaints about existing solutions.",
            },
            {
                "problem": "the problem sits alongside adjacent pains (budget, time, compliance) that shape buying decisions.",
                "verify_by": "Ask early interviewees what else competes for the same budget or time.",
            },
        ],
        "opportunities": [
            {
                "opportunity": f"a focused tool or service for \"{topic}\" that is dramatically simpler than incumbents.",
                "why": "Specialised solutions can win on clarity and workflow fit before scale advantages matter.",
            },
            {
                "opportunity": "an underserved segment within the market that incumbents ignore.",
                "why": "Smaller segments are easier to dominate first; expand outward from there.",
            },
            {
                "opportunity": "a services-first wedge that productises later once patterns repeat.",
                "why": "Services fund discovery of what should become software.",
            },
        ],
        "target_customers": [
            {
                "persona": "The hands-on operator",
                "profile": "Feels the pain of \"" + topic + "\" weekly, has budget authority, solves it manually today.",
                "where_to_find": "Industry communities, LinkedIn groups, local meetups in " + industry + ".",
            },
            {
                "persona": "The delegating owner",
                "profile": "Experiences the problem indirectly through their team; buys outcomes, not features.",
                "where_to_find": "Referrals from operators, industry newsletters, associations.",
            },
        ],
        "competitor_landscape": {
            "note": "AI-generated starting frame — verify each name and claim yourself.",
            "research_targets": [
                "Direct incumbents: search \"" + topic + "\" + 'software'/'tool'/'service' and list every product you find.",
                "Indirect substitutes: how people solve this without dedicated tools.",
                "Adjacent players who could add this feature overnight.",
            ],
            "compare_on": ["pricing model", "target segment", "onboarding effort", "what customers complain about"],
        },
        "business_models": [
            {"model": "Monthly subscription", "consider": f"if \"{topic}\" is a recurring operational problem."},
            {"model": "One-time purchase or lifetime deal", "consider": "if the need is episodic — also useful for early cash flow."},
            {"model": "Service / productised retainer", "consider": "to learn workflows closely before building software."},
            {"model": "Usage-based pricing", "consider": "if value scales directly with how much the customer uses it."},
        ],
        "risks_and_limitations": [
            "Market size is unverified — quantify it with at least one primary source before committing.",
            "Incumbents may bundle this feature; your moat must come from focus and workflow depth.",
            f"Demand for \"{topic}\" may be seasonal or trend-driven — test across weeks, not days.",
            "Buyer may differ from user; validate who actually signs the cheque.",
        ],
        "open_questions": [
            f"Who exactly loses money or time because of \"{topic}\" today?",
            "What do they currently pay (in money, time or stress) to live with it?",
            "What would make them switch from their current workaround?",
            "Which single segment should you serve first, and why them?",
        ],
        "ai_assisted": False,
    }


# ---------------------------------------------------------------- validate --
def validate_report(idea: str, customer: str, solution: str) -> dict:
    idea_k = _kw(idea) or "this idea"
    customer = customer.strip() or "your target customer"
    solution = solution.strip() or "your proposed solution"
    return {
        "core_hypothesis": (
            f"{customer} will adopt {solution} because it removes a real, recurring pain: \"{idea_k}\". "
            "State this as a falsifiable claim: WHO, WILL DO WHAT, BECAUSE OF WHAT."
        ),
        "customer_problem": (
            f"The working assumption is that {customer} loses time or money to \"{idea_k}\" regularly enough "
            "to want a better way. Verify: how do they handle it today, what does that cost, and who else "
            "failed to sell them a fix?"
        ),
        "proposed_solution": (
            f"{solution}. Describe the smallest version that delivers the core value — one workflow, "
            "done end to end, better than the customer's current workaround."
        ),
        "evidence_available": [
            "Your own conviction and observations so far (weak evidence — treat as intuition, not proof).",
            "Onboarding notes you wrote in LumioFlow, which capture your current understanding.",
        ],
        "unverified_assumptions": [
            {"assumption": f"{customer} has this problem frequently enough to pay.", "risk_if_wrong": "No budget means no sale regardless of quality.", "test": "Problem interviews: ask about the last time it happened, not hypotheticals."},
            {"assumption": "Your proposed solution is wanted, not just needed on paper.", "risk_if_wrong": "Building the right fix for the wrong workflow.", "test": "Show a mockup or landing page; measure sign-ups or replies, not compliments."},
            {"assumption": "Customers can be reached affordably.", "risk_if_wrong": "Great product, no distribution.", "test": "List 3 channels and get 5 real conversations from each."},
            {"assumption": "They will pay the price you need.", "risk_if_wrong": "Unit economics never close.", "test": "Ask for a refundable deposit or a signed letter of intent."},
        ],
        "risks": [
            "Confirmation bias: interviewing people who already like the idea.",
            "Spending weeks building before a single checkout or commitment test.",
            "Solving a rare or mild version of the problem.",
        ],
        "suggested_experiments": [
            {"name": "Problem interview sprint", "method": "5-8 interviews with your target customer; ask about their last experience with the problem.", "success_criteria": "At least 4 of 8 describe the pain unprompted and show current effort to solve it."},
            {"name": "Landing page smoke test", "method": "One page describing the offer with a single call to action; drive small, real traffic.", "success_criteria": "A conversion rate you can act on (define the bar before launching)."},
            {"name": "Concierge MVP", "method": f"Deliver \"{idea_k}\" manually for 2-3 customers before automating anything.", "success_criteria": "Customers return for a second round and would pay without prompting."},
            {"name": "Pricing commitment test", "method": "Offer to invoice early believers at your target price.", "success_criteria": "At least one signed commitment, not verbal praise."},
        ],
        "validation_checklist": [
            "Defined the target customer precisely (who is NOT the customer too).",
            "Hypothesis written as a falsifiable statement.",
            "5+ problem interviews completed and logged.",
            "One smoke test or concierge experiment run.",
            "Pricing tested with a real commitment.",
            "Decision recorded: proceed, pivot, or park.",
        ],
        "ai_assisted": False,
    }


# ---------------------------------------------------------------- strategy --
def strategy_doc(project_name: str, idea: str, stage: str, focus: str) -> dict:
    idea_k = _kw(idea) or "your idea"
    name = project_name.strip() or "Your venture"
    focus_note = f" Strategic focus you asked for: \"{focus.strip()}\"." if focus.strip() else ""
    return {
        "summary": f"Working strategy for {name} at the '{stage}' stage, built around: {idea_k}.{focus_note} Every block below is editable — replace the guidance with your decisions.",
        "canvas": {
            "key_partners": "Who must you partner with (suppliers, platforms, channels)? List the 3 most critical.",
            "key_activities": f"What must be true weekly for {name} to deliver \"{idea_k}\"? Name the repeatable activities.",
            "key_resources": "Team, IP, data, community, capital — what gives you an unfair edge?",
            "value_proposition": f"The one-sentence promise to your customer about \"{idea_k}\": outcome + for whom + unlike alternatives.",
            "customer_relationships": "High-touch concierge now, self-serve later? Decide and write it down.",
            "channels": "Where does your customer already pay attention? Pick two, not ten.",
            "customer_segments": "The narrowest group that feels the pain most acutely — start there.",
            "cost_structure": "What are the fixed and variable costs that grow with customers? (Model this in Financials.)",
            "revenue_streams": "Who pays, for what, how often? (Model this in Financials.)",
        },
        "revenue_models": [
            {"model": "Subscription", "when": "recurring operational pain", "watch_out": "churn management becomes the core skill."},
            {"model": "One-time sale", "when": "episodic need or hardware", "watch_out": "constant new-customer acquisition required."},
            {"model": "Usage-based", "when": "value scales with volume", "watch_out": "harder to predict; customers fear bill shock."},
            {"model": "Hybrid (platform fee + usage)", "when": "mixed customer sizes", "watch_out": "complexity — only after product-market fit."},
        ],
        "pricing_strategy": {
            "principles": [
                "Price on value delivered, not on your costs.",
                "Choose a metric that grows with the customer's success.",
                "Three tiers: one to anchor, one to buy, one to grow into.",
            ],
            "next_step": "Run the Pricing Calculator in Financials with your real cost inputs, then test a commitment at the target price.",
        },
        "go_to_market": [
            {"phase": "First 10 customers", "play": "Founder-led: direct outreach, communities, one-to-one demos. Learn the exact words customers use."},
            {"phase": "First 100 customers", "play": "Double down on the single channel that converted best; write the repeatable playbook."},
            {"phase": "Beyond", "play": "Referrals, content, partnerships — only after the first channel is predictable."},
        ],
        "positioning": {
            "for": "describe the customer",
            "who": "describe their situation",
            "product_name": name,
            "is_a": "category you play in",
            "that": f"key benefit regarding \"{idea_k}\"",
            "unlike": "the main alternative",
            "we": "your unique difference",
        },
        "acquisition_channels": [
            {"channel": "Direct outreach", "best_for": "high-intent niche audiences", "effort": "high"},
            {"channel": "Community participation", "best_for": "trust-building early", "effort": "medium"},
            {"channel": "Content / SEO", "best_for": "long-term compounding demand", "effort": "high, slow"},
            {"channel": "Partnerships", "best_for": "borrowed trust and reach", "effort": "medium"},
        ],
        "roadmap": {
            "now": ["Validate the core hypothesis with real customers (see Validate).", "Model the economics honestly (see Financials)."],
            "next": ["Build the smallest sellable version (see Brand & Product).", "Land the first 10 customers founder-led."],
            "later": ["Systematise the best channel.", "Expand to the adjacent segment."],
        },
        "swot": {
            "strengths": ["Founder insight into the problem", "Focus and speed as an unfunded builder"],
            "weaknesses": ["No brand recognition yet", "Limited resources — must choose one beachhead"],
            "opportunities": [f"Underserved segments within \"{idea_k}\"", "Incumbents under-serving small customers"],
            "threats": ["Incumbents bundling this feature", "Demand being seasonal or trend-driven"],
        },
        "ai_assisted": False,
    }


# ------------------------------------------------------------------- brand --
def brand_kit(project_name: str, notes: str) -> dict:
    name = project_name.strip() or "Your brand"
    notes_k = _kw(notes) or _kw(name)
    return {
        "name_candidates": [
            {"name": f"{name} Labs", "rationale": "Keeps your core name; 'Labs' signals building and iteration."},
            {"name": f"{name} & Co.", "rationale": "Warm, human framing if you serve businesses personally."},
            {"name": f"Get{name}", "rationale": "Action-oriented domain-friendly pattern; check domain availability."},
            {"name": f"{name} HQ", "rationale": "Positions the product as the operating home for the customer."},
        ],
        "positioning": f"For [exact customer], {name} is the [category] that [key benefit about {notes_k}] — unlike [alternative], it [unique difference].",
        "personality": ["Clear", "Warm", "Direct", "Resourceful"],
        "voice": {
            "we_sound_like": ["Plain words over jargon", "Specific over hype", "Encouraging, never condescending"],
            "we_never": ["Fake urgency", "Invented statistics", "Buzzword stacking"],
        },
        "mission": f"Mission draft: give [exact customer] an unfair advantage with {notes_k}.",
        "vision": f"Vision draft: a world where {notes_k} is handled so well it becomes invisible.",
        "tagline_options": [
            f"{name}. Built for the messy middle.",
            f"From idea to first customer, with {name}.",
            f"{name}: the quiet advantage.",
        ],
        "messaging": [
            {"pillar": "Outcome", "message": f"Lead with the result customers get from {notes_k}."},
            {"pillar": "Proof", "message": "Show real screenshots, real numbers from real pilots — only once true."},
            {"pillar": "Empathy", "message": "Name the customer's current workaround honestly; show you get it."},
        ],
        "target_audience": "Primary: the narrowest segment that feels the pain weekly. Secondary: adjacent roles who influence the purchase.",
        "ai_assisted": False,
    }


# ------------------------------------------------------------------ launch --
def launch_plan(project_name: str, stage: str, goal: str, window_weeks: int) -> dict:
    name = project_name.strip() or "Your launch"
    goal_k = _kw(goal) or "a successful first release"
    week = max(2, min(26, window_weeks))
    return {
        "strategy": (
            f"{name} is launching from the '{stage}' stage. Goal: {goal_k}. Plan window: {week} weeks. "
            "Sequence: make the offer concrete, earn the first commitments before the noise, launch small, "
            "then amplify what works. Each checklist item below is actionable — push them to your dashboard tasks."
        ),
        "phases": [
            {"phase": "Foundations", "window": "Weeks 1-2", "items": ["Finalise the one-sentence offer", "Landing page live with a working call to action", "Basic analytics in place", "List of 50 reachable target customers"]},
            {"phase": "Warm-up", "window": "Weeks 3-" + str(max(3, week // 2)), "items": ["10 problem conversations logged", "3 pieces of value content published", "Beta users onboarded and interviewed", "Pricing tested with a real commitment"]},
            {"phase": "Launch", "window": "Weeks " + str(max(3, week // 2 + 1)) + f"-{week}", "items": ["Announce to your network personally", "Post in 2-3 relevant communities", "Publish the launch story", "Collect and respond to every piece of feedback"]},
            {"phase": "Aftermath", "window": f"Weeks {week + 1}-{week + 2}", "items": ["Thank every early user individually", "Publish what you learned", "Convert launch users to paid", "Decide the next 30-day focus"]},
        ],
        "checklist": [
            {"id": "offer", "label": "One-sentence offer written and tested on 5 people", "group": "Foundations"},
            {"id": "landing", "label": "Landing page live with working signup", "group": "Foundations"},
            {"id": "analytics", "label": "Basic analytics or event tracking installed", "group": "Foundations"},
            {"id": "list50", "label": "List of 50 reachable target customers", "group": "Foundations"},
            {"id": "convos", "label": "10 customer conversations logged", "group": "Warm-up"},
            {"id": "beta", "label": "3-5 beta users actively using the product", "group": "Warm-up"},
            {"id": "price", "label": "Pricing validated with a real commitment", "group": "Warm-up"},
            {"id": "announce", "label": "Personal announcement sent to your network", "group": "Launch"},
            {"id": "communities", "label": "Posted in 2-3 relevant communities", "group": "Launch"},
            {"id": "story", "label": "Launch story published (blog or social)", "group": "Launch"},
            {"id": "followup", "label": "Every launch-day responder followed up", "group": "Aftermath"},
            {"id": "paid", "label": "First paid conversion achieved", "group": "Aftermath"},
        ],
        "marketing_channels": [
            {"channel": "Founder network", "tactic": "Personal messages, not blasts — ask for intros, not applause."},
            {"channel": "Niche communities", "tactic": "Give value first; share the build story; answer questions."},
            {"channel": "Content", "tactic": "Write the exact problem your customers google at 11pm."},
            {"channel": "Partnerships", "tactic": "Co-marketing with tools your customers already use."},
        ],
        "social_content_ideas": [
            "Build-in-public update: what changed this week and why",
            "Customer problem teardown: name the workaround, show the fix",
            "Behind the scenes of one real customer workflow",
            "Launch-day retrospective with honest numbers",
        ],
        "email_campaigns": [
            {"campaign": "Pre-launch waitlist", "angle": "Teach one useful thing, then hint at what's coming. 3 emails."},
            {"campaign": "Launch day", "angle": "Short story + single call to action + real screenshot."},
            {"campaign": "Post-launch nurture", "angle": "Use case deep-dives to convert the hesitant. 2 emails."},
        ],
        "landing_copy": {
            "headline": f"{name}: {_title_case(goal_k)} without the guesswork.",
            "subhead": "Describe who it is for, the pain it removes, and the proof it works — one sentence each.",
            "cta": "Start free / Join the waitlist / Book a demo — pick one action only.",
            "sections": ["Problem (their words)", "How it works (3 steps)", "Proof (screenshots, pilot numbers)", "Pricing", "FAQ (objections)"],
        },
        "acquisition_plan": [
            {"step": "Pick one primary channel for the first 90 days", "detail": "Commit; avoid channel-hopping."},
            {"step": "Define the weekly activity metric", "detail": "e.g. 20 conversations or 2 content pieces per week."},
            {"step": "Track CAC from day one", "detail": "Log every hour and rupee spent per acquired customer."},
        ],
        "ai_assisted": False,
    }


# --------------------------------------------------------------------- chat --
def chat_reply(project_name: str, stage: str, context_notes: list[str], message: str) -> str:
    """Template-based co-founder reply used only in demo mode."""
    name = project_name.strip() or "your project"
    msg = message.strip()
    context_line = ""
    if context_notes:
        bullets = "\n".join(f"- {t}" for t in context_notes[:3])
        context_line = f"\n\nFrom your Business Brain I'm weighing:\n{bullets}"
    lowered = msg.lower()
    core = ""  # always initialised; every branch below assigns it

    def _pick(*options: str) -> str:
        return options[len(msg) % len(options)]

    if any(k in lowered for k in ("price", "pricing", "charge", "cost")):
        core = (
            f"On pricing for {name}: anchor on the value of the outcome, not your costs. Start by writing "
            "down the single metric your success scales with, then set three tiers around it. Before building "
            "deeper, ask one current believer for a real commitment at your target price — a deposit, an LOI, "
            "or a signed invoice. Verbal praise is not pricing data."
        )
    elif any(k in lowered for k in ("launch", "market", "customer", "growth", "acquire")):
        core = (
            f"Where {name} stands, the highest-leverage move is narrow distribution: one channel, one message, "
            "four straight weeks. List the 50 people who feel the problem most, reach them personally, and "
            "log every conversation in Validate. If fewer than a third engage after honest outreach, the "
            "message — not the channel — is what to fix."
        )
    elif any(k in lowered for k in ("idea", "validate", "should i", "worth it")):
        core = (
            f"Let's pressure-test the {name} idea rather than cheer for it. Write the hypothesis as a "
            "falsifiable sentence: who, does what, because of what. Then design the cheapest test that could "
            "prove you wrong — five problem interviews or a one-page smoke test. I'd rather see disconfirming "
            "evidence this week than a polished plan nobody asked for."
        )
    elif any(k in lowered for k in ("fund", "investor", "raise", "pitch")):
        core = (
            f"Raising for {name} is a distribution problem too. Before any deck: know your numbers cold — "
            "monthly burn, runway, and the one metric that proves customers return. Fundraising rewards "
            "traction stories, so consider whether the next 60 days of customer evidence would move you up a "
            "round size more than the raise itself would move the product."
        )
    else:
        core = _pick(
            f"On \"{msg}\": the useful next step is to make this concrete. Turn it into one decision you can "
            f"make this week about {name}, with a deadline and a definition of done.",
            f"Here's how I'd approach \"{msg}\" for {name}: write down what would have to be true for this to "
            "succeed, then pick the cheapest assumption to test first. Momentum beats certainty at this stage.",
        )
    challenge = _pick(
        "One thing to consider: is the problem painful often enough that people actively seek a fix, or merely annoying?",
        "One thing to consider: who in this market signs the cheque, and is that the same person who feels the pain?",
        "One thing to consider: what would make an incumbent ignore this niche — and would that still be true in a year?",
    )
    followup = _pick(
        "What would you need to see to be confident a month from now?",
        "What's the single number that would tell you this is working?",
        "Which part of this are you least sure about?",
    )
    demo_note = "\n\n---\n\n*Demo mode — template-based reply, not model-generated. Development demo provider (AI_PROVIDER=demo).*"
    return f"{core}{context_line}\n\n{challenge}\n\n{followup}{demo_note}"


def brainstorm_names(seed: str) -> list[str]:
    return [f"{_title_case(seed)}", f"{_title_case(seed)} Labs", f"{_title_case(seed)}ly"]
