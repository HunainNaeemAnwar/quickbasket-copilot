"""Offline unit tests for Ticket Triage bonus feature (R19-R23)."""

from __future__ import annotations

import pytest

from copilot.triage import TicketTriage, apply_priority_rules, triage_message
from tests.fakes import FakeChatModel


def _make_triage(
    *,
    category: str = "other",
    priority: str = "low",
    language: str = "english",
    order_id: str | None = None,
    summary: str = "Customer inquiry",
    needs_human: bool = False,
) -> TicketTriage:
    return TicketTriage(
        category=category,
        priority=priority,
        language=language,
        order_id=order_id,
        summary=summary,
        needs_human=needs_human,
    )


def test_R19_triage_message_calls_structured_output_once_and_masks_pii() -> None:
    """triage_message calls with_structured_output once, masks PII, and returns TicketTriage."""
    scripted = _make_triage(
        category="order_status",
        priority="normal",
        language="roman_urdu",
        order_id="QB-1005",
        summary="Customer asking about order QB-1005 status.",
        needs_human=False,
    )
    model = FakeChatModel(responses=[scripted])

    result = triage_message("Mera order QB-1005 kahan hai? Call 0300-1234567", model)

    assert isinstance(result, TicketTriage)
    assert result.category == "order_status"
    assert result.priority == "normal"
    assert result.language == "roman_urdu"
    assert result.order_id == "QB-1005"
    assert result.needs_human is False
    assert len(model.calls) == 1
    sent_text = " ".join(str(m.content) for m in model.calls[0])
    assert "0300-1234567" not in sent_text
    assert "[PHONE]" in sent_text


def test_R20_extracts_and_normalizes_order_id_when_ai_misses_it() -> None:
    """R20 extracts QB-XXXX from message if AI missed it and normalizes existing IDs."""
    missed = _make_triage(order_id=None)
    res_from_msg = apply_priority_rules(missed, "Please check my order #qb 1005")
    assert res_from_msg.order_id == "QB-1005"

    unnormalized = _make_triage(order_id="qb1009")
    res_norm = apply_priority_rules(unnormalized, "Tea return")
    assert res_norm.order_id == "QB-1009"

    none_present = _make_triage(order_id=None)
    res_none = apply_priority_rules(none_present, "Do you sell basmati rice?")
    assert res_none.order_id is None


@pytest.mark.parametrize(
    "message",
    [
        "The kettle from QB-1003 gave a shock and there was smoke!",
        "Is heater se AAG aur DHUAAN nikal raha hai",
        "My child got sick and is in hospital after drinking this milk",
        "Bachay ko ULTI ho rahi hai, bimaar ho gaya",
    ],
)
def test_R21_safety_words_force_urgent_and_needs_human(message: str) -> None:
    """R21 safety keywords force priority='urgent' and needs_human=True."""
    base = _make_triage(category="complaint", priority="low", needs_human=False)
    updated = apply_priority_rules(base, message)

    assert updated.priority == "urgent"
    assert updated.needs_human is True


def test_R21_safety_words_match_whole_words_only() -> None:
    """R21 does not trigger on substrings like 'sparkling' or 'burning'."""
    base = _make_triage(category="product_question", priority="low", needs_human=False)
    updated = apply_priority_rules(base, "Do you have sparkling water?")

    assert updated.priority == "low"
    assert updated.needs_human is False


@pytest.mark.parametrize(
    "message",
    [
        "I will post about you on social media if QB-1013 is not fixed today",
        "Mera wakeel aap ko legal notice bheje ga",
        "Going to police and court over this",
        "Uploading this on Facebook and TikTok",
    ],
)
def test_R22_legal_and_public_words_raise_priority_to_high(message: str) -> None:
    """R22 legal/public keywords raise low/normal priority to high and set needs_human=True."""
    base = _make_triage(category="complaint", priority="normal", needs_human=False)
    updated = apply_priority_rules(base, message)

    assert updated.priority == "high"
    assert updated.needs_human is True


def test_R22_does_not_downgrade_urgent_priority() -> None:
    """R22 keeps priority='urgent' when both safety and legal words appear."""
    base = _make_triage(category="complaint", priority="low", needs_human=False)
    updated = apply_priority_rules(base, "Kettle gave a shock! Calling my lawyer!")

    assert updated.priority == "urgent"
    assert updated.needs_human is True


def test_R23_summary_is_single_line_and_max_120_chars() -> None:
    """R23 collapses newlines/whitespace and truncates summary to 120 characters."""
    long_summary = "Line one\nLine two   " + ("x" * 150)
    base = _make_triage(summary=long_summary)
    updated = apply_priority_rules(base, "Hello")

    assert "\n" not in updated.summary
    assert len(updated.summary) <= 120
    assert base.summary == long_summary  # original not mutated


def test_R19_cli_triage_prints_structured_json(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """CLI `triage` subcommand prints valid TicketTriage JSON using get_model()."""
    import json
    from copilot import cli

    scripted = _make_triage(
        category="complaint",
        priority="normal",
        language="english",
        order_id=None,
        summary="Kettle gave shock",
        needs_human=False,
    )
    fake_model = FakeChatModel(responses=[scripted])
    monkeypatch.setattr(cli, "get_model", lambda: fake_model)

    exit_code = cli.main(["triage", "The kettle from qb1003 gave a shock!"])
    assert exit_code == 0

    out = capsys.readouterr().out
    parsed = json.loads(out)
    assert parsed["category"] == "complaint"
    assert parsed["priority"] == "urgent"
    assert parsed["order_id"] == "QB-1003"
    assert parsed["needs_human"] is True
