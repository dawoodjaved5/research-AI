"""Shared graph state.

Every agent reads from and writes to this state object as the conversation
flows through the graph. The `messages` list is the running conversation
transcript that gives each agent the context of previous turns.
"""

from typing import Annotated, Optional, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    # Running conversation transcript, shared across every agent and turn.
    messages: Annotated[list[AnyMessage], add_messages]

    # Clarity agent output.
    clarity_status: str            # "clear" | "needs_clarification"
    clarification: Optional[str]   # the user's answer to a clarifying question

    # Research agent output.
    findings: str
    raw_research: str
    sources: list[dict]
    claim_audit: list[dict]
    confidence_score: int          # 0-10

    # Validator agent output.
    validation_result: str         # "sufficient" | "insufficient"
    attempts: int                  # number of research attempts so far

    # Operational metadata.
    errors: list[str]
    estimated_input_tokens: int
    estimated_total_tokens: int
