"""Vercel serverless entrypoint for the QuickBasket FastAPI backend."""

from __future__ import annotations

import os

# Vercel's deployment filesystem (/var/task) is read-only; /tmp is the only writable directory.
_db_path = os.getenv("DB_PATH", "").strip()
if not _db_path or not _db_path.startswith("/"):
    os.environ["DB_PATH"] = "/tmp/quickbasket.db"

_log_path = os.getenv("LOG_PATH", "").strip()
if not _log_path or not _log_path.startswith("/"):
    os.environ["LOG_PATH"] = "/tmp/copilot.jsonl"

from copilot.api import create_app

app = create_app(log_path=os.environ["LOG_PATH"])
