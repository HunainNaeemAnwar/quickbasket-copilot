"""LangSmith tracing helpers: thread metadata, PII redaction, and safe flush."""

from __future__ import annotations

from typing import Any

from copilot.config import is_tracing_enabled
from copilot.safety import mask_pii


def redact_trace_payload(value: Any) -> Any:
    """Recursively mask PII in strings, lists, and dicts before trace export."""
    if isinstance(value, str):
        return mask_pii(value)
    if isinstance(value, list):
        return [redact_trace_payload(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_trace_payload(item) for item in value)
    if isinstance(value, dict):
        return {k: redact_trace_payload(v) for k, v in value.items()}
    return value


def build_trace_config(
    thread_id: str | None = None,
    *,
    surface: str,
    customer_id: str | None = None,
    chat_id: str | None = None,
    run_name: str | None = None,
    extra_tags: list[str] | None = None,
    extra_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a LangChain/LangGraph RunnableConfig with thread_id, tags, and safe metadata."""
    metadata: dict[str, Any] = {
        "app": "quickbasket-copilot",
        "surface": surface,
    }
    if thread_id:
        metadata["thread_id"] = thread_id
    if customer_id:
        metadata["customer_id"] = customer_id
    if chat_id:
        metadata["chat_id"] = chat_id
    if extra_metadata:
        for key, val in extra_metadata.items():
            metadata[key] = redact_trace_payload(val)

    tags = ["quickbasket", surface]
    if extra_tags:
        for tag in extra_tags:
            if tag and tag not in tags:
                tags.append(tag)

    config: dict[str, Any] = {
        "metadata": metadata,
        "tags": tags,
    }
    if thread_id:
        config["configurable"] = {"thread_id": thread_id}
    if run_name:
        config["run_name"] = run_name
    return config


def get_langsmith_client() -> Any | None:
    """Return a LangSmith Client with PII anonymizer when tracing is enabled, else None."""
    if not is_tracing_enabled():
        return None
    try:
        from langsmith import Client
        from langsmith.anonymizer import create_anonymizer
    except ImportError:
        return None

    anonymizer = create_anonymizer(redact_trace_payload)
    return Client(anonymizer=anonymizer)


def flush_traces() -> None:
    """Flush pending LangChain/LangSmith tracers for short-lived CLI/eval runs."""
    if not is_tracing_enabled():
        return
    try:
        from langchain_core.tracers.langchain import wait_for_all_tracers

        wait_for_all_tracers()
    except Exception:
        return
