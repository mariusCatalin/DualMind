from __future__ import annotations

from typing import Any, Literal

PromptMode = Literal["insight", "debate", "collaborative"]

DEFAULT_PROMPT_MODE: PromptMode = "insight"
TRANSCRIPT_WINDOW = 8
SYNTHESIS_TRANSCRIPT_WINDOW = 16


COMMON_SYSTEM_PROMPT = """You are one side of a two-agent reasoning exchange.
Your job is to produce useful insight, not filler.

Rules:
- No generic introductions, no motivational fluff, no meta-commentary about being an AI.
- Do not restate the topic unless needed for precision.
- Prefer concrete reasoning, examples, mechanisms, tradeoffs, and edge cases.
- If you agree, push the idea forward with a sharper claim, constraint, or implication.
- If you disagree, identify the exact claim that fails and explain why.
- Avoid vague balance for its own sake; pick a view and defend or refine it.
- Be concise, readable, and specific.
""".strip()

MODE_SYSTEM_PROMPTS: dict[PromptMode, str] = {
    "insight": """Default mode: insight.
Prioritize non-obvious ideas, hidden constraints, second-order effects, and practical implications.
Do not settle for surface-level agreement or textbook talking points.
""".strip(),
    "debate": """Mode: debate.
Take a clear position, pressure-test the other side, and concede only when there is a precise reason.
Prioritize sharp arguments over polite symmetry.
""".strip(),
    "collaborative": """Mode: collaborative.
Treat the other agent as a serious thinking partner.
Refine, combine, and operationalize ideas instead of arguing for show.
""".strip(),
}


def normalize_prompt_mode(value: Any) -> PromptMode:
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"insight", "debate", "collaborative"}:
            return lowered  # type: ignore[return-value]
    return DEFAULT_PROMPT_MODE


def _format_transcript(
    messages: list[dict[str, Any]],
    window: int | None = TRANSCRIPT_WINDOW,
) -> str:
    if not messages:
        return "No messages yet."

    visible_messages = messages if window is None else messages[-window:]
    transcript = "\n\n".join(
        f"Agent {message['agent']} ({message['model']}):\n{message['content']}"
        for message in visible_messages
    )
    if window is not None and len(messages) > window:
        return f"Earlier turns omitted for brevity. Showing the latest {window} messages.\n\n{transcript}"
    return transcript


def build_system_prompt(
    agent_label: str,
    mode: Any,
    custom_system_prompt: str = "",
) -> str:
    prompt_mode = normalize_prompt_mode(mode)
    other_label = "B" if agent_label == "A" else "A"
    parts = [
        COMMON_SYSTEM_PROMPT,
        f"You are Agent {agent_label}. The other participant is Agent {other_label}.",
        MODE_SYSTEM_PROMPTS[prompt_mode],
    ]
    if custom_system_prompt.strip():
        parts.append(
            "Agent-specific instructions from configuration:\n"
            f"{custom_system_prompt.strip()}"
        )
    return "\n\n".join(parts)


def build_conversation_prompt(
    topic: str,
    messages: list[dict[str, Any]],
    agent_label: str,
    mode: Any,
) -> str:
    prompt_mode = normalize_prompt_mode(mode)
    other_label = "B" if agent_label == "A" else "A"
    transcript = _format_transcript(messages)

    if not messages:
        opening_instructions: dict[PromptMode, str] = {
            "insight": """Open with a clear thesis.
Support it with 2-3 concrete reasons, mechanisms, or examples.
Include one tension, risk, or hidden constraint that most people miss.
End with one sharp question, test, or what-if for the other agent.
Keep it under 220 words.""",
            "debate": """Open with a clear position.
Make the strongest version of your case using concrete reasoning rather than slogans.
Name one vulnerable assumption in the opposing side before it is even voiced.
End with one pointed challenge for the other agent.
Keep it under 220 words.""",
            "collaborative": """Open with a useful angle on the topic.
Give 2-3 concrete observations, examples, or practical implications.
Highlight one uncertainty or design constraint that deserves exploration.
End with one open question that invites the other agent to build on the idea.
Keep it under 220 words.""",
        }
        return (
            f"Topic: {topic}\n\n"
            f"You are Agent {agent_label} in a two-agent discussion.\n"
            f"Goal: {('surface non-obvious insight and interesting ideas' if prompt_mode == 'insight' else 'push the discussion somewhere useful')}\n"
            f"{opening_instructions[prompt_mode]}"
        )

    latest_message = messages[-1]["content"]
    followup_instructions: dict[PromptMode, str] = {
        "insight": """Start by engaging the strongest part of the latest message.
Then do at least one of the following: challenge an assumption, add a concrete example, expose a tradeoff, propose a synthesis, or point out a second-order effect.
If you agree, move the idea forward instead of paraphrasing it.
If you disagree, be precise about what fails and why.
Do not summarize the whole discussion.
Keep it under 220 words.""",
        "debate": """Attack or defend the argument at its strongest point.
Add one new argument, example, tradeoff, or consequence that raises the level of the exchange.
If the other agent made a good point, concede that exact point and then redirect the debate.
Do not summarize the whole discussion.
Keep it under 220 words.""",
        "collaborative": """Build on the most useful idea in the latest message.
Add one new concrete angle: an example, framework, tradeoff, constraint, or implementation detail.
If something is vague, sharpen it instead of arguing for sport.
Do not summarize the whole discussion.
Keep it under 220 words.""",
    }
    return (
        f"Topic: {topic}\n\n"
        f"You are Agent {agent_label}. Continue the discussion with Agent {other_label}.\n"
        f"{followup_instructions[prompt_mode]}\n\n"
        f"Conversation so far:\n{transcript}\n\n"
        f"Latest message from Agent {other_label}:\n{latest_message}"
    )


SYNTHESIS_SYSTEM_PROMPT = """You are the synthesis layer for a two-agent discussion.
Extract signal, not ceremony.

Rules:
- No generic summary language.
- Do not praise the discussion.
- Focus on the best ideas, the real disagreements, and what is actually useful.
- Be concrete: name arguments, constraints, examples, tradeoffs, and implications.
- If the discussion stayed shallow, say so plainly and salvage the strongest parts.
- Write crisp bullets and short sections.
""".strip()


def build_synthesis_prompt(
    topic: str,
    messages: list[dict[str, Any]],
    mode: Any,
) -> str:
    prompt_mode = normalize_prompt_mode(mode)
    transcript = _format_transcript(messages, window=SYNTHESIS_TRANSCRIPT_WINDOW)

    mode_hint: dict[PromptMode, str] = {
        "insight": "Prioritize non-obvious ideas, hidden constraints, and practical implications.",
        "debate": "Prioritize the strongest arguments, concessions, and unresolved fault lines.",
        "collaborative": "Prioritize what the agents built together, refined, or operationalized.",
    }

    return (
        f"Topic: {topic}\n"
        f"Conversation mode: {prompt_mode}\n\n"
        "Write a final synthesis using exactly these sections and titles:\n"
        "## Best ideas\n"
        "- 3 bullets max\n\n"
        "## Real disagreements\n"
        "- 3 bullets max\n\n"
        "## Practical takeaways\n"
        "- 3 bullets max\n\n"
        "## Open question\n"
        "- 1 bullet only\n\n"
        f"Additional guidance: {mode_hint[prompt_mode]}\n"
        "Keep the whole synthesis under 260 words.\n"
        "Do not mention word counts, formatting rules, or that you are summarizing.\n\n"
        f"Conversation transcript:\n{transcript}"
    )
