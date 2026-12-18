"""Configuration and model factory for QuickBasket Support Copilot."""

from __future__ import annotations

import os
import sys

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.rate_limiters import InMemoryRateLimiter

DEFAULT_STORE_TODAY = "2026-12-21"
DEFAULT_REQUESTS_PER_MINUTE = 6.0


def store_today() -> str:
    """Return the configured STORE_TODAY date string (e.g. '2026-12-21')."""
    load_dotenv()
    value = os.getenv("STORE_TODAY", "").strip()
    return value or DEFAULT_STORE_TODAY


def get_model() -> BaseChatModel:
    """Create and return the configured chat model using init_chat_model.

    Reads GOOGLE_API_KEY, MODEL, and REQUESTS_PER_MINUTE from the environment
    (or .env). Does not set temperature so Gemini 3 models keep their default.
    Raises ValueError with a clear message if required settings are missing.
    """
    load_dotenv()

    api_key = os.getenv("GOOGLE_API_KEY", "").strip()
    if not api_key:
        raise ValueError(
            "Missing GOOGLE_API_KEY. Set it in your .env file (see .env.example)."
        )

    model_name = os.getenv("MODEL", "").strip()
    if not model_name:
        raise ValueError(
            "Missing MODEL. Set it in your .env file (e.g. google_genai:gemini-3.1-flash-lite)."
        )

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

    rate_limiter = InMemoryRateLimiter(
        requests_per_second=rpm / 60.0,
        check_every_n_seconds=0.1,
        max_bucket_size=1,
    )

    return init_chat_model(
        model_name,
        rate_limiter=rate_limiter,
        max_retries=3,
    )


def main() -> None:
    """Run one real model call and print the reply, exiting cleanly on config errors."""
    try:
        model = get_model()
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        sys.exit(1)

    reply = model.invoke(
        "Say hello from QuickBasket Support Copilot in one short sentence."
    )
    print(reply.content)


if __name__ == "__main__":
    main()
