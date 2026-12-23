"""Offline unit and integration tests for Feature 4: Help Center Knowledge Base (K1-K8)."""

from __future__ import annotations

from pathlib import Path

import pytest
from langchain_core.documents import Document

from tests.fakes import fake_embeddings, memory_vector_store


def test_K1_load_help_pages_reads_all_pages_with_title_and_file() -> None:
    """Verify load_help_pages loads all 20 help pages with file and title metadata."""
    from copilot.knowledge import load_help_pages

    pages = load_help_pages("data/help")
    assert len(pages) == 20
    assert all(isinstance(page, Document) for page in pages)

    refund_page = next(p for p in pages if p.metadata["file"] == "07-refund-policy.md")
    assert refund_page.metadata["title"] == "Refund policy"
    assert "Only delivered orders can get a refund" in refund_page.page_content


def test_K2a_split_pages_splits_at_h2_headings_with_source_metadata() -> None:
    """Verify split_pages splits at ## headings and sets file, title, heading, source."""
    from copilot.knowledge import load_help_pages, split_pages

    pages = load_help_pages("data/help")
    refund_page = [p for p in pages if p.metadata["file"] == "07-refund-policy.md"]
    chunks = split_pages(refund_page)

    assert len(chunks) == 4
    headings = [c.metadata["heading"] for c in chunks]
    assert headings == [
        "Who can get a refund",
        "Reasons we accept",
        "How refunds are approved",
        "How refunds are paid",
    ]
    for chunk in chunks:
        assert chunk.metadata["file"] == "07-refund-policy.md"
        assert chunk.metadata["title"] == "Refund policy"
        assert chunk.metadata["source"] == f"Refund policy › {chunk.metadata['heading']}"


def test_K2b_split_pages_splits_long_sections_under_max_chars() -> None:
    """Verify sections longer than max_chars are split into overlapping chunks <= max_chars."""
    from copilot.knowledge import split_pages

    long_body = " ".join(f"Sentence {i} explains QuickBasket policy details clearly." for i in range(40))
    page = Document(
        page_content=f"# Long Guide\n\n## Detailed Rules\n{long_body}",
        metadata={"file": "99-long.md", "title": "Long Guide"},
    )

    chunks = split_pages([page], max_chars=800)
    assert len(chunks) >= 2
    assert all(len(c.page_content) <= 800 for c in chunks)
    assert all(c.metadata["source"] == "Long Guide › Detailed Rules" for c in chunks)


def test_K5_build_index_returns_counts_and_has_no_duplicates_on_rerun() -> None:
    """Verify build_index returns page/chunk counts and avoids duplicates when run twice."""
    from copilot.knowledge import build_index

    emb = fake_embeddings()
    store = memory_vector_store(emb)

    first = build_index(store, emb, collection="quickbasket-help", folder="data/help")
    second = build_index(store, emb, collection="quickbasket-help", folder="data/help")

    assert first["pages"] == 20
    assert first["chunks"] >= 20
    assert second == first
    assert len(store._records) == first["chunks"]


def test_K6_help_search_returns_top_3_best_first_with_source_and_score() -> None:
    """Verify HelpSearch.search returns at most 3 results sorted best-first."""
    from copilot.knowledge import HelpSearch, build_index, load_help_pages, split_pages

    emb = fake_embeddings()
    store = memory_vector_store(emb)
    build_index(store, emb, collection="quickbasket-help", folder="data/help")

    target_chunk = next(
        c for c in split_pages(load_help_pages("data/help"))
        if c.metadata["file"] == "07-refund-policy.md"
        and c.metadata["heading"] == "How refunds are approved"
    )

    search = HelpSearch(store, emb, collection="quickbasket-help", min_score=0.6)
    result = search.search(target_chunk.page_content)

    assert result["found"] is True
    assert result["error"] is None
    assert 1 <= len(result["results"]) <= 3
    top = result["results"][0]
    assert top["file"] == "07-refund-policy.md"
    assert top["source"] == "Refund policy › How refunds are approved"
    assert top["score"] >= 0.99
    scores = [r["score"] for r in result["results"]]
    assert scores == sorted(scores, reverse=True)


def test_K7a_help_search_returns_not_found_below_min_score() -> None:
    """Verify HelpSearch.search returns found=False and empty results below min_score."""
    from copilot.knowledge import HelpSearch, build_index

    emb = fake_embeddings()
    store = memory_vector_store(emb)
    build_index(store, emb, collection="quickbasket-help", folder="data/help")

    search = HelpSearch(store, emb, collection="quickbasket-help", min_score=0.95)
    result = search.search("completely unrelated quantum astrophysics question xyz123")

    assert result == {"found": False, "results": [], "error": None}


def test_K7b_help_search_handles_blank_query() -> None:
    """Verify HelpSearch.search returns not found on empty or whitespace queries."""
    from copilot.knowledge import HelpSearch

    emb = fake_embeddings()
    store = memory_vector_store(emb)
    search = HelpSearch(store, emb, collection="quickbasket-help", min_score=0.6)

    assert search.search("   ") == {"found": False, "results": [], "error": None}


def test_K8_help_search_handles_vector_store_error_without_crashing() -> None:
    """Verify HelpSearch.search catches vector store errors and returns error message."""
    from copilot.knowledge import HelpSearch

    class BrokenStore:
        def similarity_search_with_score(self, query: str, k: int = 3) -> list[tuple[Document, float]]:
            raise RuntimeError("Pinecone connection timed out")

    emb = fake_embeddings()
    search = HelpSearch(BrokenStore(), emb, collection="quickbasket-help", min_score=0.6)
    result = search.search("refund policy")

    assert result["found"] is False
    assert result["results"] == []
    assert result["error"] is not None
    assert "Pinecone connection timed out" in result["error"]


def test_cli_rebuild_index_prints_pages_and_chunks(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    """Verify `copilot.cli rebuild-index` rebuilds index and prints page/chunk counts."""
    from copilot.cli import main

    (tmp_path / "01-test.md").write_text("# Test Page\n\n## Section\nHello world.", encoding="utf-8")

    emb = fake_embeddings()
    store = memory_vector_store(emb)

    monkeypatch.setattr("copilot.cli.get_embeddings", lambda: emb)
    monkeypatch.setattr("copilot.cli.get_vector_client", lambda: store)

    exit_code = main(["rebuild-index", "--folder", str(tmp_path), "--index", "quickbasket-help"])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "1" in captured.out
    assert len(store._records) == 1
