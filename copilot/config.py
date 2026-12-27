"""Configuration and model factory for QuickBasket Support Copilot."""

from __future__ import annotations

import os
import sys

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from pinecone import Pinecone

DEFAULT_STORE_TODAY = "2026-12-21"
DEFAULT_REQUESTS_PER_MINUTE = 6.0
DEFAULT_REQUESTY_BASE_URL = "https://router.requesty.ai/v1"
DEFAULT_REQUESTY_MODEL = "google/gemma-4-31b-it"
DEFAULT_EMBEDDING_MODEL = "gemini-embedding-001"
DEFAULT_EMBEDDING_DIM = 768
DEFAULT_LANGSMITH_PROJECT = "quickbasket-copilot"
DEFAULT_LANGSMITH_ENDPOINT = "https://api.smith.langchain.com"
DEFAULT_LANGSMITH_SAMPLING_RATE = 1.0


def store_today() -> str:
    """Return the configured STORE_TODAY date string (e.g. '2026-12-21')."""
    load_dotenv()
    value = os.getenv("STORE_TODAY", "").strip()
    return value or DEFAULT_STORE_TODAY


def _get_rate_limiter() -> InMemoryRateLimiter:
    """Build an InMemoryRateLimiter from REQUESTS_PER_MINUTE."""
    rpm_raw = os.getenv("REQUESTS_PER_MINUTE", str(DEFAULT_REQUESTS_PER_MINUTE)).strip()
    try:
        rpm = float(rpm_raw)
    except ValueError as exc:
        raise ValueError(
            f"Invalid REQUESTS_PER_MINUTE={rpm_raw!r}. Must be a positive number."
        ) from exc
    if rpm <= 0:
        raise ValueError(
            f"Invalid REQUESTS_PER_MINUTE={rpm_raw!r}. Must be greater than 0."
        )
    return InMemoryRateLimiter(
        requests_per_second=rpm / 60.0,
        check_every_n_seconds=0.1,
        max_bucket_size=1,
    )


def get_model() -> BaseChatModel:
    """Create and return the configured chat model using init_chat_model.

    Supports:
    - Google Gemini via GOOGLE_API_KEY + MODEL (e.g. google_genai:gemini-3.1-flash-lite)
    - Requesty.ai (OpenAI-compatible) via REQUESTY_API_KEY + MODEL
      (defaults to google/gemma-4-31b-it at https://router.requesty.ai/v1)

    Does not set temperature so Gemini 3 models keep their default.
    Raises ValueError with a clear message if required settings are missing.
    """
    load_dotenv()

    rate_limiter = _get_rate_limiter()
    model_name = os.getenv("MODEL", "").strip()
    requesty_key = os.getenv("REQUESTY_API_KEY", "").strip()
    google_key = os.getenv("GOOGLE_API_KEY", "").strip()

    use_requesty = bool(requesty_key) and not model_name.startswith("google_genai:")
    if use_requesty:
        target_model = (model_name or DEFAULT_REQUESTY_MODEL).removeprefix("openai:")
        base_url = (
            os.getenv("REQUESTY_BASE_URL", "").strip() or DEFAULT_REQUESTY_BASE_URL
        )
        return init_chat_model(
            target_model,
            model_provider="openai",
            base_url=base_url,
            api_key=requesty_key,
            rate_limiter=rate_limiter,
            max_retries=3,
        )

    if not google_key:
        raise ValueError(
            "Missing GOOGLE_API_KEY. Set it in your .env file (see .env.example)."
        )

    if not model_name:
        raise ValueError(
            "Missing MODEL. Set it in your .env file (e.g. google_genai:gemini-3.1-flash-lite)."
        )

    return init_chat_model(
        model_name,
        rate_limiter=rate_limiter,
        max_retries=3,
    )


def get_embeddings() -> Embeddings:
    """Create and return the configured embedding model without setting task_type."""
    load_dotenv()

    google_key = os.getenv("GOOGLE_API_KEY", "").strip()
    if not google_key:
        raise ValueError(
            "Missing GOOGLE_API_KEY. Set it in your .env file (see .env.example)."
        )

    model_name = os.getenv("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL).strip() or DEFAULT_EMBEDDING_MODEL
    dim_raw = os.getenv("EMBEDDING_DIM", str(DEFAULT_EMBEDDING_DIM)).strip() or str(DEFAULT_EMBEDDING_DIM)
    try:
        dim = int(dim_raw)
    except ValueError as exc:
        raise ValueError(
            f"Invalid EMBEDDING_DIM={dim_raw!r}. Must be a positive integer."
        ) from exc
    if dim <= 0:
        raise ValueError(
            f"Invalid EMBEDDING_DIM={dim_raw!r}. Must be greater than 0."
        )

    return GoogleGenerativeAIEmbeddings(
        model=model_name,
        google_api_key=google_key,
        output_dimensionality=dim,
    )


def get_vector_client() -> Pinecone:
    """Create and return a Pinecone client configured from PINECONE_API_KEY."""
    load_dotenv()

    pinecone_key = os.getenv("PINECONE_API_KEY", "").strip()
    if not pinecone_key:
        raise ValueError(
            "Missing PINECONE_API_KEY. Set it in your .env file (see .env.example)."
        )

    return Pinecone(api_key=pinecone_key)


def _check_rag() -> None:
    """Run one real embedding call and check Pinecone connectivity."""
    try:
        embeddings = get_embeddings()
        client = get_vector_client()
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        sys.exit(1)

    vector = embeddings.embed_query("QuickBasket test")
    client.list_indexes()
    print(f"Embedding length: {len(vector)}")
    print("Pinecone OK")


def is_tracing_enabled() -> bool:
    """Return True when LANGSMITH_TRACING=true and LANGSMITH_API_KEY is non-empty."""
    load_dotenv()
    flag = os.getenv("LANGSMITH_TRACING", "").strip().lower()
    api_key = os.getenv("LANGSMITH_API_KEY", "").strip()
    return flag == "true" and bool(api_key)


def tracing_summary() -> dict[str, object]:
    """Return safe LangSmith tracing settings without exposing LANGSMITH_API_KEY."""
    load_dotenv()
    project = (
        os.getenv("LANGSMITH_PROJECT", DEFAULT_LANGSMITH_PROJECT).strip()
        or DEFAULT_LANGSMITH_PROJECT
    )
    endpoint = (
        os.getenv("LANGSMITH_ENDPOINT", DEFAULT_LANGSMITH_ENDPOINT).strip()
        or DEFAULT_LANGSMITH_ENDPOINT
    )
    rate_raw = (
        os.getenv("LANGSMITH_TRACING_SAMPLING_RATE", str(DEFAULT_LANGSMITH_SAMPLING_RATE)).strip()
        or str(DEFAULT_LANGSMITH_SAMPLING_RATE)
    )
    try:
        sampling_rate = float(rate_raw)
    except ValueError:
        sampling_rate = DEFAULT_LANGSMITH_SAMPLING_RATE

    return {
        "enabled": is_tracing_enabled(),
        "project": project,
        "endpoint": endpoint,
        "sampling_rate": sampling_rate,
    }


def _check_tracing() -> None:
    """Print safe LangSmith tracing status without exposing secrets."""
    summary = tracing_summary()
    status = "enabled" if summary["enabled"] else "disabled"
    print(f"LangSmith tracing: {status}")
    print(f"Project: {summary['project']}")
    print(f"Endpoint: {summary['endpoint']}")
    print(f"Sampling rate: {summary['sampling_rate']}")


def main() -> None:
    """Run one real model check (or `rag` / `tracing` check) and print the reply."""
    if len(sys.argv) > 1 and sys.argv[1] == "rag":
        _check_rag()
        return
    if len(sys.argv) > 1 and sys.argv[1] == "tracing":
        _check_tracing()
        return

    try:
        model = get_model()
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        sys.exit(1)

    reply = model.invoke("aur tum kasie ho?")
    print(reply.content)


if __name__ == "__main__":
    main()
