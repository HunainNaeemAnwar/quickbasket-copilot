"""Setup tests for S1-S7 (data loading, fake model in agent, env config)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from langchain.agents import create_agent
from langchain_core.documents import Document
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool

from copilot.config import get_embeddings, get_model, get_vector_client, store_today
from tests.fakes import (
    FakeChatModel,
    fake_embeddings,
    make_tool_call_message,
    memory_vector_store,
)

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


def test_P6a_phase2_data_files_load() -> None:
    """Verify customers.json and 20 help markdown files exist and load cleanly."""
    customers = json.loads((DATA_DIR / "customers.json").read_text(encoding="utf-8"))
    help_files = sorted((DATA_DIR / "help").glob("*.md"))

    assert isinstance(customers, list)
    assert len(customers) >= 1
    assert all("customer_id" in c and "phone" in c for c in customers)
    assert len(help_files) == 20


def test_P6b_fake_embeddings_and_memory_vector_store() -> None:
    """Verify fake_embeddings() and memory_vector_store() work offline."""
    emb = fake_embeddings()
    vec = emb.embed_query("Fresh items refund policy")
    assert len(vec) == 64
    assert vec == emb.embed_query("Fresh items refund policy")

    store = memory_vector_store(emb)
    store.add_documents(
        [
            Document(page_content="Fresh items refund policy", metadata={"file": "07.md"}),
            Document(page_content="Karachi delivery areas", metadata={"file": "02.md"}),
        ]
    )
    results = store.similarity_search_with_score("Fresh items refund policy", k=2)
    assert len(results) == 2
    assert results[0][0].metadata["file"] == "07.md"
    assert results[0][1] > 0.99
    assert results[0][1] > results[1][1]


def test_P6c_phase2_embeddings_and_pinecone_config_from_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify get_embeddings() and get_vector_client() read env and validate keys."""
    monkeypatch.setattr("copilot.config.load_dotenv", lambda *args, **kwargs: False)

    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with pytest.raises(ValueError, match="GOOGLE_API_KEY"):
        get_embeddings()

    monkeypatch.setenv("GOOGLE_API_KEY", "test-google-key")
    monkeypatch.setenv("EMBEDDING_MODEL", "gemini-embedding-001")
    monkeypatch.setenv("EMBEDDING_DIM", "768")

    captured_emb: dict[str, object] = {}

    def fake_google_embeddings(**kwargs: object) -> str:
        captured_emb.update(kwargs)
        return "fake-google-embeddings"

    monkeypatch.setattr("copilot.config.GoogleGenerativeAIEmbeddings", fake_google_embeddings)
    assert get_embeddings() == "fake-google-embeddings"
    assert captured_emb["model"] == "gemini-embedding-001"
    assert captured_emb["output_dimensionality"] == 768
    assert "task_type" not in captured_emb

    monkeypatch.delenv("PINECONE_API_KEY", raising=False)
    with pytest.raises(ValueError, match="PINECONE_API_KEY"):
        get_vector_client()

    monkeypatch.setenv("PINECONE_API_KEY", "test-pinecone-key")
    captured_pc: dict[str, object] = {}

    def fake_pinecone(**kwargs: object) -> str:
        captured_pc.update(kwargs)
        return "fake-pinecone-client"

    monkeypatch.setattr("copilot.config.Pinecone", fake_pinecone)
    assert get_vector_client() == "fake-pinecone-client"
    assert captured_pc["api_key"] == "test-pinecone-key"
