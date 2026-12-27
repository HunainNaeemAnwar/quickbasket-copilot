"""Offline tests for LangSmith tracing configuration, metadata, and PII redaction."""

from __future__ import annotations

from typing import Any

from copilot.config import is_tracing_enabled, tracing_summary
from copilot.customer_agent import chat_once, stream_chat_once
from copilot.tracing import build_trace_config, flush_traces, redact_trace_payload
from copilot.triage import TicketTriage, triage_message
from tests.fakes import FakeChatModel


def test_LS1_tracing_disabled_by_default(monkeypatch: Any) -> None:
    """Tracing stays disabled unless LANGSMITH_TRACING=true and LANGSMITH_API_KEY are set."""
    monkeypatch.setattr("copilot.config.load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.delenv("LANGSMITH_TRACING", raising=False)
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    assert is_tracing_enabled() is False

    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    assert is_tracing_enabled() is False

    monkeypatch.setenv("LANGSMITH_API_KEY", "lsv2_pt_fake_key")
    assert is_tracing_enabled() is True


def test_LS2_tracing_summary_never_exposes_api_key(monkeypatch: Any) -> None:
    """tracing_summary returns safe config fields and never leaks the API key."""
    monkeypatch.setattr("copilot.config.load_dotenv", lambda *args, **kwargs: False)
    secret_key = "lsv2_pt_super_secret_do_not_leak"
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", secret_key)
    monkeypatch.setenv("LANGSMITH_PROJECT", "quickbasket-test")
    monkeypatch.setenv("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com")
    monkeypatch.setenv("LANGSMITH_TRACING_SAMPLING_RATE", "0.5")

    summary = tracing_summary()
    assert summary["enabled"] is True
    assert summary["project"] == "quickbasket-test"
    assert summary["endpoint"] == "https://api.smith.langchain.com"
    assert summary["sampling_rate"] == 0.5
    assert secret_key not in str(summary)
    assert "api_key" not in summary


def test_LS3_build_trace_config_sets_thread_id_metadata_and_tags() -> None:
    """build_trace_config attaches thread_id in both configurable and metadata."""
    cfg = build_trace_config(
        "C-101:chat-1",
        surface="customer_web",
        customer_id="C-101",
        chat_id="chat-1",
        run_name="customer_chat",
        extra_tags=["vip"],
        extra_metadata={"channel": "web"},
    )
    assert cfg["configurable"]["thread_id"] == "C-101:chat-1"
    assert cfg["metadata"]["thread_id"] == "C-101:chat-1"
    assert cfg["metadata"]["surface"] == "customer_web"
    assert cfg["metadata"]["app"] == "quickbasket-copilot"
    assert cfg["metadata"]["customer_id"] == "C-101"
    assert cfg["metadata"]["chat_id"] == "chat-1"
    assert cfg["metadata"]["channel"] == "web"
    assert "quickbasket" in cfg["tags"]
    assert "customer_web" in cfg["tags"]
    assert "vip" in cfg["tags"]
    assert cfg["run_name"] == "customer_chat"


def test_LS4_redact_trace_payload_masks_pii_recursively() -> None:
    """redact_trace_payload masks phones, CNICs, emails, and cards in nested data."""
    raw = {
        "message": "Call 0300-1234567 or email ali@example.com",
        "nested": [
            "CNIC 42101-1234567-1",
            {"card": "4242 4242 4242 4242", "order_id": "QB-1001"},
        ],
    }
    cleaned = redact_trace_payload(raw)
    assert "0300-1234567" not in cleaned["message"]
    assert "[PHONE]" in cleaned["message"]
    assert "ali@example.com" not in cleaned["message"]
    assert "[EMAIL]" in cleaned["message"]
    assert "[CNIC]" in cleaned["nested"][0]
    assert "[CARD]" in cleaned["nested"][1]["card"]
    assert cleaned["nested"][1]["order_id"] == "QB-1001"


class _RecordingAgent:
    """Minimal fake agent recording the RunnableConfig passed to stream()."""

    def __init__(self) -> None:
        self.configs: list[dict[str, Any]] = []

    def stream(
        self,
        payload: dict[str, Any],
        config: dict[str, Any] | None = None,
        stream_mode: Any = "updates",
        **kwargs: Any,
    ) -> Any:
        self.configs.append(config or {})
        if isinstance(stream_mode, list):
            yield ("updates", {"model": {"messages": []}})
        else:
            yield {"model": {"messages": []}}


def test_LS5_customer_chat_once_and_stream_pass_trace_metadata() -> None:
    """chat_once and stream_chat_once propagate thread_id and surface metadata."""
    agent = _RecordingAgent()
    chat_once(agent, "C-101", "chat-9", "Where is my order?")
    list(stream_chat_once(agent, "C-101", "chat-9", "Check again"))

    assert len(agent.configs) == 2
    for cfg in agent.configs:
        assert cfg["configurable"]["thread_id"] == "C-101:chat-9"
        assert cfg["metadata"]["thread_id"] == "C-101:chat-9"
        assert cfg["metadata"]["surface"] == "customer_web"
        assert cfg["metadata"]["customer_id"] == "C-101"
        assert cfg["run_name"] == "customer_chat"


def test_LS5b_triage_message_supports_trace_config() -> None:
    """triage_message remains offline-compatible and accepts optional trace metadata."""
    fake = FakeChatModel(
        responses=[
            TicketTriage(
                category="order_status",
                priority="normal",
                language="english",
                order_id="QB-1001",
                summary="Customer asking about order status",
                needs_human=False,
            )
        ]
    )
    result = triage_message("Where is QB-1001?", fake)
    assert result.order_id == "QB-1001"
    assert len(fake.calls) == 1


def test_LS6_flush_traces_safe_when_disabled(monkeypatch: Any) -> None:
    """flush_traces is a safe no-op when tracing is disabled."""
    monkeypatch.setattr("copilot.config.load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.delenv("LANGSMITH_TRACING", raising=False)
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    flush_traces()
