"""Safety and privacy utilities for QuickBasket Support Copilot."""

from __future__ import annotations

import re

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_CARD_RE = re.compile(r"(?<!\d)(?:\d{4}[-\s]?){3}\d{4}(?!\d)")
_CNIC_RE = re.compile(r"(?<!\d)\d{5}-\d{7}-\d(?!\d)")
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+92[-\s]?3\d{2}[-\s]?\d{7}|03\d{2}[-\s]?\d{7})(?!\d)"
)


def mask_pii(text: str) -> str:
    """Replace personal data in text with [EMAIL], [CARD], [CNIC], and [PHONE] labels."""
    if not text:
        return text

    masked = _EMAIL_RE.sub("[EMAIL]", text)
    masked = _CARD_RE.sub("[CARD]", masked)
    masked = _CNIC_RE.sub("[CNIC]", masked)
    masked = _PHONE_RE.sub("[PHONE]", masked)
    return masked
