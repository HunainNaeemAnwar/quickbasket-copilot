"""Structured JSON Lines logging and log summarization for QuickBasket Copilot."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from copilot.safety import mask_pii

_TEXT_LIMITS: dict[str, int] = {
    "message_in": 500,
    "message_out": 500,
    "guardrail_blocked": 200,
}


def _mask_value(value: Any) -> Any:
    """Recursively mask PII in strings, dicts, and lists."""
    if isinstance(value, str):
        return mask_pii(value)
    if isinstance(value, dict):
        return {k: _mask_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_mask_value(item) for item in value]
    return value


def log_event(
    path: str | Path,
    event: str,
    level: str = "INFO",
    **fields: Any,
) -> dict[str, Any]:
    """Write one masked JSONL log event to `path` and return the logged dict."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    entry: dict[str, Any] = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "level": level.upper(),
        "event": event,
    }

    masked_fields: dict[str, Any] = _mask_value(fields)
    if "thread_id" in masked_fields and masked_fields["thread_id"] is not None:
        entry["thread_id"] = masked_fields.pop("thread_id")
    else:
        masked_fields.pop("thread_id", None)

    limit = _TEXT_LIMITS.get(event)
    if limit is not None and isinstance(masked_fields.get("text"), str):
        masked_fields["text"] = masked_fields["text"][:limit]

    entry.update(masked_fields)

    with target.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    return entry


def summarize_logs(path: str | Path) -> dict[str, int]:
    """Return summary counts from a JSONL log file (all zeros if missing)."""
    summary: dict[str, int] = {
        "messages_in": 0,
        "messages_out": 0,
        "tool_calls": 0,
        "tool_errors": 0,
        "blocked": 0,
        "refunds_approved": 0,
        "refunds_rejected": 0,
        "errors": 0,
    }

    target = Path(path)
    if not target.exists():
        return summary

    with target.open("r", encoding="utf-8") as f:
        for line in f:
            raw = line.strip()
            if not raw:
                continue
            entry = json.loads(raw)
            event = entry.get("event")
            level = entry.get("level")

            if level == "ERROR":
                summary["errors"] += 1

            if event == "message_in":
                summary["messages_in"] += 1
            elif event == "message_out":
                summary["messages_out"] += 1
            elif event == "tool_call":
                summary["tool_calls"] += 1
                if not entry.get("ok", False):
                    summary["tool_errors"] += 1
            elif event in ("guardrail_blocked", "prompt_leak_blocked"):
                summary["blocked"] += 1
            elif event == "approval" and entry.get("tool") == "issue_refund":
                decision = entry.get("decision")
                if decision in ("approve", "auto"):
                    summary["refunds_approved"] += 1
                elif decision == "reject":
                    summary["refunds_rejected"] += 1

    return summary


def filter_logs(
    path: str | Path,
    level: str | None = None,
    event: str | None = None,
    last: int | None = None,
) -> list[dict[str, Any]]:
    """Read JSONL log entries filtered by optional `level`, `event`, and trailing `last` count."""
    target = Path(path)
    if not target.exists():
        return []

    target_level = level.upper() if level else None
    target_event = event.lower() if event else None
    entries: list[dict[str, Any]] = []

    with target.open("r", encoding="utf-8") as f:
        for line in f:
            raw = line.strip()
            if not raw:
                continue
            entry = json.loads(raw)
            if target_level and str(entry.get("level", "")).upper() != target_level:
                continue
            if target_event and str(entry.get("event", "")).lower() != target_event:
                continue
            entries.append(entry)

    if last is not None:
        return entries[-last:] if last > 0 else []
    return entries
