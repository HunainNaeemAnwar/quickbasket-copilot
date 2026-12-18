"""Setup tests for S1-S7 (data loading, fake model in agent, env config)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool

from copilot.config import get_model, store_today
from tests.fakes import FakeChatModel, make_tool_call_message

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_S7a_data_files_load() -> None:
    """Verify orders.json has 25 orders and products.json has 20 products."""
    orders = json.loads((DATA_DIR / "orders.json").read_text(encoding="utf-8"))
    products = json.loads((DATA_DIR / "products.json").read_text(encoding="utf-8"))

    assert isinstance(orders, list)
    assert len(orders) == 25
    assert isinstance(products, list)
    assert len(products) == 20


def test_S7b_fake_model_works_inside_agent_with_tool() -> None:
    """Verify FakeChatModel works inside create_agent and executes one tool call."""
    observed: list[str] = []

    @tool
    def lookup_order(order_id: str) -> str:
        """Look up a sample order by ID."""
        observed.append(order_id)
        return f"Order {order_id} is delivered."

    fake_model = FakeChatModel(
        responses=[
            make_tool_call_message("lookup_order", {"order_id": "QB-1001"}),
            "Order QB-1001 has been delivered.",
        ]
    )

    agent = create_agent(model=fake_model, tools=[lookup_order])
    result = agent.invoke({"messages": [HumanMessage(content="Check QB-1001")]})

    assert observed == ["QB-1001"]
    assert len(fake_model.calls) == 2
    assert result["messages"][-1].content == "Order QB-1001 has been delivered."


def test_S7c_settings_read_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify store_today() and get_model() read settings from environment."""
    monkeypatch.setattr("copilot.config.load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setenv("STORE_TODAY", "2026-12-25")
    assert store_today() == "2026-12-25"

    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("REQUESTY_API_KEY", raising=False)
    monkeypatch.setenv("MODEL", "google_genai:gemini-3.1-flash-lite")
    with pytest.raises(ValueError, match="GOOGLE_API_KEY"):
        get_model()

    monkeypatch.setenv("GOOGLE_API_KEY", "test-key-not-real")
    monkeypatch.delenv("MODEL", raising=False)
    with pytest.raises(ValueError, match="MODEL"):
        get_model()


def test_S7d_requesty_config_builds_openai_compatible_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify REQUESTY_API_KEY configures init_chat_model with Requesty base_url."""
    monkeypatch.setattr("copilot.config.load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("REQUESTY_API_KEY", "req-test-key")
    monkeypatch.setenv("MODEL", "google/gemma-4-31b-it")

    captured: dict[str, object] = {}

    def fake_init_chat_model(model: str, **kwargs: object) -> str:
        captured["model"] = model
        captured.update(kwargs)
        return "fake-requesty-model"

    monkeypatch.setattr("copilot.config.init_chat_model", fake_init_chat_model)

    result = get_model()
    assert result == "fake-requesty-model"
    assert captured["model"] == "google/gemma-4-31b-it"
    assert captured["model_provider"] == "openai"
    assert captured["base_url"] == "https://router.requesty.ai/v1"
    assert captured["api_key"] == "req-test-key"
    assert "temperature" not in captured
