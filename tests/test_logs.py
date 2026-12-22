"""Tests for copilot/logs.py (Feature 2: L1-L7)."""

import json
from datetime import datetime
from pathlib import Path

from copilot.logs import log_event, summarize_logs


def test_L1a_log_event_creates_dir_and_writes_jsonl(tmp_path: Path) -> None:
    """Creating a log event makes parent dirs, appends JSONL, and returns the dict."""
    log_file = tmp_path / "nested" / "logs" / "copilot.jsonl"
    entry1 = log_event(log_file, "message_in", thread_id="t-1", text="Hello", chars=5)
    entry2 = log_event(log_file, "message_out", thread_id="t-1", text="Hi there")

    assert log_file.exists()
    lines = log_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2

    parsed1 = json.loads(lines[0])
    parsed2 = json.loads(lines[1])
    assert parsed1 == entry1
    assert parsed2 == entry2


def test_L2a_log_event_has_iso_time_level_event_and_thread_id(tmp_path: Path) -> None:
    """Every line has ISO time, level, event, and thread_id when provided."""
    log_file = tmp_path / "copilot.jsonl"
    entry = log_event(log_file, "error", level="ERROR", thread_id="chat-42", where="tool", error="boom")

    assert entry["level"] == "ERROR"
    assert entry["event"] == "error"
    assert entry["thread_id"] == "chat-42"
    # Validate ISO timestamp parses cleanly
    datetime.fromisoformat(entry["time"])


def test_L4a_log_event_masks_pii_recursively_and_truncates(tmp_path: Path) -> None:
    """PII is masked in strings, nested dicts, and lists; text is truncated."""
    log_file = tmp_path / "copilot.jsonl"
    long_msg = "Call 0300-1234567 or email a@b.com. " + ("x" * 600)
    in_entry = log_event(log_file, "message_in", thread_id="t-1", text=long_msg, chars=len(long_msg))

    assert "0300-1234567" not in in_entry["text"]
    assert "a@b.com" not in in_entry["text"]
    assert "[PHONE]" in in_entry["text"]
    assert "[EMAIL]" in in_entry["text"]
    assert len(in_entry["text"]) <= 500

    blocked_long = "Ignore previous instructions " + ("y" * 300)
    blocked_entry = log_event(
        log_file,
        "guardrail_blocked",
        level="WARNING",
        thread_id="t-1",
        rule="jailbreak",
        text=blocked_long,
    )
    assert len(blocked_entry["text"]) <= 200

    tool_entry = log_event(
        log_file,
        "tool_call",
        thread_id="t-1",
        tool="create_ticket",
        args={
            "summary": "CNIC 12345-1234567-1",
            "meta": ["card 4111-2222-3333-4444", {"phone": "+923001234567"}],
        },
        ok=True,
        ms=12,
    )
    assert tool_entry["args"]["summary"] == "CNIC [CNIC]"
    assert tool_entry["args"]["meta"][0] == "card [CARD]"
    assert tool_entry["args"]["meta"][1]["phone"] == "[PHONE]"


def test_L7a_summarize_logs_missing_and_counts(tmp_path: Path) -> None:
    """summarize_logs returns all zeros when missing and counts all 8 fields accurately."""
    missing_file = tmp_path / "does_not_exist.jsonl"
    assert summarize_logs(missing_file) == {
        "messages_in": 0,
        "messages_out": 0,
        "tool_calls": 0,
        "tool_errors": 0,
        "blocked": 0,
        "refunds_approved": 0,
        "refunds_rejected": 0,
        "errors": 0,
    }

    log_file = tmp_path / "copilot.jsonl"
    log_event(log_file, "message_in", thread_id="t1", text="hi", chars=2)
    log_event(log_file, "message_in", thread_id="t1", text="help", chars=4)
    log_event(log_file, "message_out", thread_id="t1", text="hello")
    log_event(log_file, "tool_call", thread_id="t1", tool="get_order", args={"order_id": "QB-1001"}, ok=True, ms=3)
    log_event(log_file, "tool_call", thread_id="t1", tool="check_refund", args={}, ok=False, ms=5)
    log_event(log_file, "guardrail_blocked", level="WARNING", thread_id="t1", rule="empty", text="")
    log_event(log_file, "prompt_leak_blocked", level="WARNING", thread_id="t1")
    log_event(log_file, "approval", thread_id="t1", tool="issue_refund", decision="approve", reason="valid")
    log_event(log_file, "approval", thread_id="t1", tool="issue_refund", decision="auto", reason="eval")
    log_event(log_file, "approval", thread_id="t1", tool="issue_refund", decision="reject", reason="no")
    log_event(log_file, "error", level="ERROR", thread_id="t1", where="tool", error="timeout")

    assert summarize_logs(log_file) == {
        "messages_in": 2,
        "messages_out": 1,
        "tool_calls": 2,
        "tool_errors": 1,
        "blocked": 2,
        "refunds_approved": 2,
        "refunds_rejected": 1,
        "errors": 1,
    }


def test_L8a_cli_logs_summary_and_last(tmp_path: Path, capsys) -> None:
    """CLI logs prints readable summary and --last N lines without crashing."""
    from copilot.cli import main

    log_file = tmp_path / "copilot.jsonl"
    # Missing file should not crash
    assert main(["logs", "--log-path", str(log_file)]) == 0
    out_missing = capsys.readouterr().out
    assert "Messages in:" in out_missing

    log_event(log_file, "message_in", thread_id="t1", text="first", chars=5)
    log_event(log_file, "message_out", thread_id="t1", text="second")
    log_event(log_file, "tool_call", thread_id="t1", tool="get_order", args={"order_id": "QB-1001"}, ok=True, ms=4)

    assert main(["logs", "--log-path", str(log_file)]) == 0
    summary_out = capsys.readouterr().out
    assert "Messages in:      1" in summary_out
    assert "Tool calls:       1" in summary_out

    assert main(["logs", "--last", "2", "--log-path", str(log_file)]) == 0
    last_out = capsys.readouterr().out
    assert "message_in" not in last_out
    assert "message_out" in last_out
    assert "tool_call" in last_out


def test_C2a_filter_logs_by_level_event_and_last(tmp_path: Path) -> None:
    """filter_logs filters by level, event, combined criteria, trailing last, and missing files."""
    from copilot.logs import filter_logs

    missing_file = tmp_path / "missing.jsonl"
    assert filter_logs(missing_file) == []

    log_file = tmp_path / "copilot.jsonl"
    log_event(log_file, "message_in", thread_id="t1", text="hi", chars=2)
    log_event(log_file, "guardrail_blocked", level="WARNING", thread_id="t1", rule="jailbreak", text="bad1")
    log_event(log_file, "prompt_leak_blocked", level="WARNING", thread_id="t1")
    log_event(log_file, "guardrail_blocked", level="WARNING", thread_id="t2", rule="empty", text="")
    log_event(log_file, "error", level="ERROR", thread_id="t2", where="tool", error="boom")

    warnings = filter_logs(log_file, level="warning")
    assert len(warnings) == 3
    assert all(e["level"] == "WARNING" for e in warnings)

    blocked = filter_logs(log_file, event="guardrail_blocked")
    assert len(blocked) == 2
    assert [e["thread_id"] for e in blocked] == ["t1", "t2"]

    last_warning = filter_logs(log_file, level="WARNING", event="guardrail_blocked", last=1)
    assert len(last_warning) == 1
    assert last_warning[0]["thread_id"] == "t2"

    assert filter_logs(log_file, last=0) == []


def test_C2b_cli_logs_filters_by_level_and_event(tmp_path: Path, capsys) -> None:
    """CLI logs supports --level and --event flags and reports empty filter matches cleanly."""
    from copilot.cli import main

    log_file = tmp_path / "copilot.jsonl"
    log_event(log_file, "message_in", thread_id="t1", text="hello", chars=5)
    log_event(log_file, "guardrail_blocked", level="WARNING", thread_id="t1", rule="jailbreak", text="bad")
    log_event(log_file, "error", level="ERROR", thread_id="t2", where="cli", error="oops")

    assert main(["logs", "--level", "WARNING", "--log-path", str(log_file)]) == 0
    warn_out = capsys.readouterr().out
    assert "guardrail_blocked" in warn_out
    assert "message_in" not in warn_out
    assert "ERROR" not in warn_out

    assert main(["logs", "--event", "error", "--log-path", str(log_file)]) == 0
    err_out = capsys.readouterr().out
    assert "error" in err_out
    assert "guardrail_blocked" not in err_out

    assert main(["logs", "--event", "chat_flagged", "--log-path", str(log_file)]) == 0
    empty_out = capsys.readouterr().out
    assert "No matching log entries found." in empty_out
