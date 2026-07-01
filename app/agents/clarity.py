"""Clarity agent.

Decides whether the user's request is specific enough to research. If a
company is not identifiable or the question is too vague, it pauses the graph
and asks the user a clarifying question (human-in-the-loop) before continuing.
"""

from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from app.budget import enforce_budget
from app.config import settings
from app.llm import get_llm
from app.state import AgentState

CLARITY_SYSTEM_PROMPT = """You are the Clarity Agent in a company-research assistant.
You will be shown the recent conversation history followed by the user's latest message.

Decide whether the latest request—read IN CONTEXT of the conversation—is specific
enough to begin research.

A request is "clear" when:
- It names (or unambiguously implies) a specific company, OR
- It is a natural follow-up to a previous turn that already established the company
  (e.g. "yes", "tell me more", "what else?", "continue", "go deeper").

It "needs_clarification" ONLY when no company can be identified even from context,
or the ask is truly too broad to act on.

If clarification is needed, write a single, friendly question that would unblock you."""


class ClarityVerdict(BaseModel):
    status: Literal["clear", "needs_clarification"]
    question: str = Field(default="", description="Question to ask when unclear.")


def _mock_clarity(user_query: str, has_prior_context: bool) -> ClarityVerdict:
    words = [word.strip(" ?!.:,;").lower() for word in user_query.split()]
    # Short follow-up words are fine when there is prior context.
    follow_up_terms = {"yes", "sure", "ok", "okay", "more", "continue", "tell", "go", "deeper", "ahead"}
    vague_terms = {"company", "startup", "business", "competitors", "they", "it", "hi", "hello", "hey"}
    known_companies = {
        "apple", "amazon", "google", "meta", "microsoft",
        "netflix", "nvidia", "openai", "stripe", "tesla",
        "spotify", "chatgpt", "anthropic", "deepmind", "uber",
    }
    has_known_company = any(word in known_companies for word in words)
    is_follow_up = any(word in follow_up_terms for word in words)

    if has_known_company:
        return ClarityVerdict(status="clear")
    if is_follow_up and has_prior_context:
        return ClarityVerdict(status="clear")
    if len(words) <= 2 or set(words) & vague_terms:
        return ClarityVerdict(
            status="needs_clarification",
            question="Which company are you asking about?",
        )
    return ClarityVerdict(status="clear")


def _build_context_messages(state: AgentState) -> list:
    """Return the bounded conversation history for context, then the latest user query."""
    all_messages = state["messages"]
    # Include up to the last N messages (excluding the current one) as context.
    context_window = settings.max_context_messages
    history = all_messages[-(context_window + 1):-1]  # prior messages
    latest = all_messages[-1]  # the new user message

    context_text = ""
    if history:
        lines = []
        for msg in history:
            role = "User" if msg.__class__.__name__ == "HumanMessage" else "Assistant"
            lines.append(f"{role}: {str(msg.content)[:300]}")
        context_text = "Recent conversation:\n" + "\n".join(lines) + "\n\n"

    return context_text, str(latest.content)


def clarity_node(state: AgentState) -> dict:
    context_text, user_query = _build_context_messages(state)
    has_prior_context = bool(context_text)

    full_prompt = context_text + f"Latest user message: {user_query}"
    budget = enforce_budget(label="clarity", prompt_text=CLARITY_SYSTEM_PROMPT + full_prompt)

    if settings.mock_mode:
        verdict = _mock_clarity(user_query, has_prior_context)
    else:
        llm = get_llm(temperature=0).with_structured_output(ClarityVerdict)
        verdict: ClarityVerdict = llm.invoke(
            [SystemMessage(content=CLARITY_SYSTEM_PROMPT), HumanMessage(content=full_prompt)]
        )

    if verdict.status == "needs_clarification":
        # Pause the graph and surface the question to the user. Execution
        # resumes here once the user replies with a clarification.
        answer = str(interrupt({"question": verdict.question}))
        return {
            "clarity_status": "clear",
            "clarification": answer,
            "messages": [HumanMessage(content=answer)],
            **budget,
        }

    return {"clarity_status": "clear", **budget}
