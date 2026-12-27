"""Vercel serverless entrypoint for the QuickBasket FastAPI backend."""

from __future__ import annotations

import os

if os.getenv("VERCEL") == "1":
    os.environ.setdefault("DB_PATH", "/tmp/quickbasket.db")
    os.environ.setdefault("LOG_PATH", "/tmp/copilot.jsonl")

from copilot.api import create_app

_default_log = "/tmp/copilot.jsonl" if os.getenv("VERCEL") == "1" else "logs/copilot.jsonl"
app = create_app(log_path=os.getenv("LOG_PATH", _default_log))
