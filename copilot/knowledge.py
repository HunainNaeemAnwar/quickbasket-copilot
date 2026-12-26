"""Help center knowledge base (RAG): loading, chunking, indexing, and searching."""

from __future__ import annotations

import math
import re
import time
from collections import Counter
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


def _tokenize(text: str) -> list[str]:
    """Extract lowercase alphanumeric tokens for BM25 keyword matching."""
    return re.findall(r"[a-z0-9]+", text.lower())


def _chunk_key(doc: Document) -> tuple[str, str, str]:
    """Return a deduplication key `(file, source, text)` for a help chunk."""
    file_name = str(doc.metadata.get("file", ""))
    source = str(doc.metadata.get("source") or doc.metadata.get("title", ""))
    return (file_name, source, doc.page_content)


class _BM25Index:
    """Lightweight pure-Python Okapi BM25 index over help chunks."""

    def __init__(
        self,
        chunks: Sequence[Document],
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self._chunks = list(chunks)
        self._k1 = k1
        self._b = b
        self._doc_tokens: list[Counter[str]] = []
        self._doc_lengths: list[int] = []
        df: Counter[str] = Counter()

        for chunk in self._chunks:
            tokens = _tokenize(chunk.page_content)
            counts = Counter(tokens)
            self._doc_tokens.append(counts)
            self._doc_lengths.append(len(tokens))
            for term in counts:
                df[term] += 1

        n_docs = len(self._chunks)
        self._avgdl = (sum(self._doc_lengths) / n_docs) if n_docs else 0.0
        self._idf: dict[str, float] = {
            term: math.log(1.0 + (n_docs - freq + 0.5) / (freq + 0.5))
            for term, freq in df.items()
        }

    def search(self, query: str, top_k: int = 10) -> tuple[dict[tuple[str, str, str], float], list[tuple[Document, float]]]:
        """Return normalized [0, 1] BM25 scores by chunk key and top-k `(doc, score)` pairs."""
        if not self._chunks:
            return {}, []

        q_tokens = _tokenize(query)
        if not q_tokens:
            return {}, []

        raw_scores: list[float] = []
        avgdl = self._avgdl or 1.0
        for idx, counts in enumerate(self._doc_tokens):
            doc_len = self._doc_lengths[idx]
            score = 0.0
            for term in q_tokens:
                tf = counts.get(term, 0)
                if tf == 0:
                    continue
                idf = self._idf.get(term, 0.0)
                denom = tf + self._k1 * (1.0 - self._b + self._b * (doc_len / avgdl))
                score += idf * ((tf * (self._k1 + 1.0)) / denom)
            raw_scores.append(score)

        max_score = max(raw_scores, default=0.0)
        if max_score <= 0.0:
            return {}, []

        by_key: dict[tuple[str, str, str], float] = {}
        scored_docs: list[tuple[Document, float]] = []
        for chunk, raw in zip(self._chunks, raw_scores):
            if raw <= 0.0:
                continue
            norm = raw / max_score
            key = _chunk_key(chunk)
            if norm > by_key.get(key, 0.0):
                by_key[key] = norm
            scored_docs.append((chunk, norm))

        scored_docs.sort(key=lambda pair: pair[1], reverse=True)
        return by_key, scored_docs[:top_k]


class HelpSearch:
    """Hybrid search (vector similarity + BM25) over the QuickBasket help center (K6-K8, H1-H5)."""

    def __init__(
        self,
        client: Any,
        embeddings: Embeddings,
        collection: str = DEFAULT_COLLECTION,
        min_score: float = 0.6,
        folder: str | Path = "data/help",
        chunks: Sequence[Document] | None = None,
        vector_weight: float = 0.7,
        keyword_weight: float = 0.3,
    ) -> None:
        self._client = client
        self._embeddings = embeddings
        self._collection = collection
        self._min_score = float(min_score)
        self._vector_weight = float(vector_weight)
        self._keyword_weight = float(keyword_weight)

        if chunks is not None:
            bm25_chunks = list(chunks)
        else:
            folder_path = Path(folder)
            bm25_chunks = split_pages(load_help_pages(folder_path)) if folder_path.is_dir() else []
        self._bm25 = _BM25Index(bm25_chunks)

    def search(self, query: str) -> dict[str, Any]:
        """Return up to 3 hybrid-ranked help chunks above `min_score`, or not-found/error."""
        if not isinstance(query, str) or not query.strip():
            return {"found": False, "results": [], "error": None}

        cleaned = query.strip()
        try:
            store = _get_vector_store(self._client, self._embeddings, self._collection)
            raw_results = store.similarity_search_with_score(cleaned, k=10)
        except Exception as exc:
            return {
                "found": False,
                "results": [],
                "error": f"Help center is unavailable: {exc}",
            }

        kw_by_key, top_kw_docs = self._bm25.search(cleaned, top_k=10)

        if not raw_results and not top_kw_docs:
            return {"found": False, "results": [], "error": None}

        candidates: dict[tuple[str, str, str], dict[str, Any]] = {}
        for doc, raw_vec_score in raw_results:
            key = _chunk_key(doc)
            vec_score = max(0.0, min(1.0, float(raw_vec_score)))
            existing = candidates.get(key)
            if existing is None or vec_score > existing["vec"]:
                candidates[key] = {
                    "doc": doc,
                    "vec": vec_score,
                    "kw": kw_by_key.get(key, 0.0),
                }

        for doc, kw_score in top_kw_docs:
            key = _chunk_key(doc)
            if key not in candidates:
                candidates[key] = {
                    "doc": doc,
                    "vec": 0.0,
                    "kw": kw_score,
                }

        ranked: list[tuple[Document, float]] = []
        for entry in candidates.values():
            hybrid = (self._vector_weight * entry["vec"]) + (self._keyword_weight * entry["kw"])
            hybrid = max(0.0, min(1.0, hybrid))
            ranked.append((entry["doc"], hybrid))

        ranked.sort(key=lambda pair: pair[1], reverse=True)
        top_results = ranked[:3]
        if not top_results or top_results[0][1] < self._min_score:
            return {"found": False, "results": [], "error": None}

        formatted = [
            {
                "text": doc.page_content,
                "source": str(doc.metadata.get("source") or doc.metadata.get("title", "")),
                "file": str(doc.metadata.get("file", "")),
                "score": round(float(score), 4),
            }
            for doc, score in top_results
        ]
        return {"found": True, "results": formatted, "error": None}
