"""Help center knowledge base (RAG): loading, chunking, indexing, and searching."""

from __future__ import annotations

import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_pinecone import PineconeVectorStore
from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)
from pinecone import ServerlessSpec

DEFAULT_COLLECTION = "quickbasket-help"


def _extract_title(text: str, fallback: str) -> str:
    """Return the first `# ` Markdown heading or fallback."""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# ") and not stripped.startswith("## "):
            return stripped[2:].strip() or fallback
    return fallback


def _is_direct_vector_store(client: Any) -> bool:
    """Return True if client exposes similarity_search_with_score directly (offline test store)."""
    return hasattr(client, "similarity_search_with_score")


def _get_vector_store(client: Any, embeddings: Embeddings, collection: str) -> Any:
    """Return a vector store wrapper for either an offline test store or Pinecone client."""
    if _is_direct_vector_store(client):
        return client
    return PineconeVectorStore(index=client.Index(collection), embedding=embeddings)


def _ensure_pinecone_index(client: Any, embeddings: Embeddings, collection: str) -> Any:
    """Ensure the Pinecone index exists, is ready, and is cleared of old vectors."""
    existing_names = set(client.list_indexes().names())
    if collection not in existing_names:
        dim = len(embeddings.embed_query("dimension check"))
        client.create_index(
            name=collection,
            dimension=dim,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )
        for _ in range(30):
            desc = client.describe_index(collection)
            status = getattr(desc, "status", {}) or {}
            ready = status.get("ready") if isinstance(status, dict) else getattr(status, "ready", False)
            if ready:
                break
            time.sleep(1)

    index = client.Index(collection)
    stats = index.describe_index_stats()
    total_vectors = (
        stats.get("total_vector_count", 0)
        if isinstance(stats, dict)
        else getattr(stats, "total_vector_count", 0)
    )
    if total_vectors:
        index.delete(delete_all=True)
    return index


def load_help_pages(folder: str | Path = "data/help") -> list[Document]:
    """Load all Markdown help pages from `folder` with `file` and `title` metadata (K1)."""
    base = Path(folder)
    pages: list[Document] = []
    for path in sorted(base.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = _extract_title(text, fallback=path.stem)
        pages.append(
            Document(
                page_content=text,
                metadata={"file": path.name, "title": title},
            )
        )
    return pages


def split_pages(pages: Sequence[Document], max_chars: int = 800) -> list[Document]:
    """Split help pages at `##` headings and enforce `max_chars` with overlap (K2)."""
    header_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("##", "heading")],
        strip_headers=False,
    )
    overlap = min(80, max(0, max_chars // 10))
    char_splitter = RecursiveCharacterTextSplitter(
        chunk_size=max_chars,
        chunk_overlap=overlap,
    )

    chunks: list[Document] = []
    for page in pages:
        file_name = str(page.metadata.get("file", ""))
        title = str(page.metadata.get("title") or _extract_title(page.page_content, file_name))

        sections = header_splitter.split_text(page.page_content)
        if not sections:
            sections = [Document(page_content=page.page_content, metadata={})]

        for section in sections:
            heading = str(section.metadata.get("heading") or title).strip()
            source = f"{title} › {heading}"
            base_meta = {
                "file": file_name,
                "title": title,
                "heading": heading,
                "source": source,
            }

            if len(section.page_content) > max_chars:
                sub_docs = char_splitter.create_documents(
                    [section.page_content],
                    metadatas=[base_meta],
                )
                chunks.extend(sub_docs)
            else:
                chunks.append(Document(page_content=section.page_content, metadata=base_meta))

    return chunks


def build_index(
    client: Any,
    embeddings: Embeddings,
    collection: str = DEFAULT_COLLECTION,
    folder: str | Path = "data/help",
) -> dict[str, int]:
    """Rebuild the help index from scratch without duplicates and return counts (K3-K5)."""
    pages = load_help_pages(folder)
    chunks = split_pages(pages)

    if _is_direct_vector_store(client):
        if hasattr(client, "clear"):
            client.clear()
        client.add_documents(chunks)
    else:
        index = _ensure_pinecone_index(client, embeddings, collection)
        vector_store = PineconeVectorStore(index=index, embedding=embeddings)
        vector_store.add_documents(chunks)

    return {"pages": len(pages), "chunks": len(chunks)}


class HelpSearch:
    """Search the indexed QuickBasket help center with score cutoff and error safety (K6-K8)."""

    def __init__(
        self,
        client: Any,
        embeddings: Embeddings,
        collection: str = DEFAULT_COLLECTION,
        min_score: float = 0.6,
    ) -> None:
        self._client = client
        self._embeddings = embeddings
        self._collection = collection
        self._min_score = float(min_score)

    def search(self, query: str) -> dict[str, Any]:
        """Return up to 3 matching help chunks above `min_score`, or not-found/error."""
        if not isinstance(query, str) or not query.strip():
            return {"found": False, "results": [], "error": None}

        try:
            store = _get_vector_store(self._client, self._embeddings, self._collection)
            raw_results = store.similarity_search_with_score(query.strip(), k=3)
        except Exception as exc:
            return {
                "found": False,
                "results": [],
                "error": f"Help center is unavailable: {exc}",
            }

        if not raw_results:
            return {"found": False, "results": [], "error": None}

        sorted_results = sorted(raw_results, key=lambda pair: float(pair[1]), reverse=True)[:3]
        best_score = float(sorted_results[0][1])
        if best_score < self._min_score:
            return {"found": False, "results": [], "error": None}

        formatted = [
            {
                "text": doc.page_content,
                "source": str(doc.metadata.get("source") or doc.metadata.get("title", "")),
                "file": str(doc.metadata.get("file", "")),
                "score": round(float(score), 4),
            }
            for doc, score in sorted_results
        ]
        return {"found": True, "results": formatted, "error": None}
