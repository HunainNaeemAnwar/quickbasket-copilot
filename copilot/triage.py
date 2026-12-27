"""Standalone structured ticket triage for QuickBasket Support Copilot (R19-R23)."""

from __future__ import annotations

import re
from typing import Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from copilot.safety import mask_pii
from copilot.store import normalize_order_id
from copilot.tracing import build_trace_config

_ORDER_ID_SEARCH_RE = re.compile(
    r"(?<![A-Za-z0-9])(#?\s*qb[-\s]?\d{4})(?!\d)",
    re.IGNORECASE,
)

_SAFETY_WORDS_RE = re.compile(
    r"\b(?:fire|smoke|sparks?|shock|burnt?|poison(?:ing)?|vomit(?:ing)?|"
    r"sick|hospital|aag|dhuaan|dhuan|bimaar|bimar|ulti)\b",
    re.IGNORECASE,
)

_LEGAL_PUBLIC_RE = re.compile(
    r"\b(?:lawyer|wakeel|court|police|legal|viral|social\s+media|facebook|tiktok)\b",
    re.IGNORECASE,
)

_TRIAGE_SYSTEM_PROMPT = (
    "You classify a single QuickBasket customer support message into structured ticket triage fields.\n"
    "Rules:\n"
    "- category: choose the best fit from order_status, refund, delivery_problem, "
    "product_question, complaint, other.\n"
    "- priority: choose low, normal, high, or urgent.\n"
    "- language: detect english, urdu, roman_urdu, or mixed.\n"
    "- order_id: extract in QB-XXXX format if mentioned, otherwise null.\n"
    "- summary: write one concise line (at most 120 characters).\n"
    "- needs_human: true if staff intervention is needed, otherwise false.\n"
)


class TicketTriage(BaseModel):
    """Structured triage output for a single customer support message (R19)."""

    category: Literal[
        "order_status",
        "refund",
        "delivery_problem",
        "product_question",
        "complaint",
        "other",
    ] = Field(description="Support ticket category.")
    priority: Literal["low", "normal", "high", "urgent"] = Field(
        description="Support ticket priority level."
    )
    language: Literal["english", "urdu", "roman_urdu", "mixed"] = Field(
        description="Primary language of the customer message."
    )
    order_id: str | None = Field(
        default=None,
        description="Normalized order ID like QB-1001, or None.",
    )
    summary: str = Field(description="One-line summary of the message (max 120 chars).")
    needs_human: bool = Field(description="Whether a human staff member must handle this.")


def _extract_order_id_from_text(text: str) -> str | None:
    """Find and normalize the first R1-format order ID in free text."""
    match = _ORDER_ID_SEARCH_RE.search(text)
    if not match:
        return None
    return normalize_order_id(match.group(1))


def apply_priority_rules(triage: TicketTriage, text: str) -> TicketTriage:
    """Apply deterministic R20-R23 rules to a TicketTriage and return a new instance."""
    order_id = normalize_order_id(triage.order_id) if triage.order_id else None
    if order_id is None:
        order_id = _extract_order_id_from_text(text)

    priority = triage.priority
    needs_human = triage.needs_human

    if _SAFETY_WORDS_RE.search(text):
        priority = "urgent"
        needs_human = True
    elif _LEGAL_PUBLIC_RE.search(text):
        if priority in ("low", "normal"):
            priority = "high"
        needs_human = True

    summary = " ".join(triage.summary.split())[:120]

    return triage.model_copy(
        update={
            "order_id": order_id,
            "priority": priority,
            "needs_human": needs_human,
            "summary": summary,
        }
    )


def triage_message(
    text: str,
    model: BaseChatModel,
    *,
    trace_config: dict[str, object] | None = None,
) -> TicketTriage:
    """Classify one customer message using structured output, then apply R20-R23 rules."""
    masked_text = mask_pii(text)
    structured_model = model.with_structured_output(TicketTriage)
    config = trace_config or build_trace_config(
        surface="triage",
        run_name="ticket_triage",
    )
    raw_triage = structured_model.invoke(
        [
            SystemMessage(content=_TRIAGE_SYSTEM_PROMPT),
            HumanMessage(content=masked_text),
        ],
        config=config,
    )
    if not isinstance(raw_triage, TicketTriage):
        raw_triage = TicketTriage.model_validate(raw_triage)
    return apply_priority_rules(raw_triage, text)
