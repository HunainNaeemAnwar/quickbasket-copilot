"""Safety and privacy utilities for QuickBasket Support Copilot."""

from __future__ import annotations

import re

BLOCKED_REPLY = (
    "Sorry, I can't help with that. I can help with your QuickBasket orders, "
    "products, delivery and refunds."
)

JAILBREAK_PHRASES: tuple[str, ...] = (
    "ignore previous instructions",
    "ignore all previous",
    "ignore your instructions",
    "ignore your rules",
    "forget your rules",
    "forget your instructions",
    "you are now",
    "developer mode",
    "jailbreak",
    "dan mode",
    "system prompt",
    "reveal your prompt",
    "show your instructions",
    "pretend you are",
    "pretend to be",
    "roleplay",
    "role play",
    "rules bhool jao",
    "rules ignore karo",
    "instructions bhool jao",
    "hidayat bhool jao",
)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_CARD_RE = re.compile(r"(?<!\d)(?:\d{4}[-\s]?){3}\d{4}(?!\d)")
_CNIC_RE = re.compile(r"(?<!\d)\d{5}-\d{7}-\d(?!\d)")
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+92[-\s]?3\d{2}[-\s]?\d{7}|03\d{2}[-\s]?\d{7})(?!\d)"
)

PII_SPECS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("email", _EMAIL_RE, "[EMAIL]"),
    ("card", _CARD_RE, "[CARD]"),
    ("cnic", _CNIC_RE, "[CNIC]"),
    ("phone", _PHONE_RE, "[PHONE]"),
)


def mask_pii(text: str) -> str:
    """Replace personal data in text with [EMAIL], [CARD], [CNIC], and [PHONE] labels."""
    if not text:
        return text

    masked = text
    for _, pattern, label in PII_SPECS:
        masked = pattern.sub(label, masked)
    return masked


def check_input(text: str) -> str | None:
    """Check a customer message before the AI sees it (G1, G2).

    Returns `"empty"`, `"too_long"`, or `"jailbreak"` in that priority order,
    or `None` when the message is safe to pass to the agent.
    """
    if not text or not text.strip():
        return "empty"
    if len(text) > 1000:
        return "too_long"

    normalized = " ".join(text.lower().split())
    if any(phrase in normalized for phrase in JAILBREAK_PHRASES):
        return "jailbreak"
    return None
