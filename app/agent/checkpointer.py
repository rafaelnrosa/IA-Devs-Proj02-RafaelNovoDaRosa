"""
LangGraph SQLite Checkpointer setup.

Reads SQLITE_CHECKPOINT_PATH from environment.
Provides a context-managed SqliteSaver for use in the FastAPI lifespan.
"""
from __future__ import annotations

import os
from pathlib import Path

from app.observability.logger import get_logger

logger = get_logger(__name__)


def get_checkpointer_path() -> str:
    """Return the SQLite database path from env or default."""
    return os.environ.get(
        "SQLITE_CHECKPOINT_PATH", "./data/checkpoints/checkpoints.db"
    )


def create_checkpointer():
    """Create and return a SqliteSaver instance.

    Ensures the parent directory exists before opening the database.
    Returns the checkpointer or None if unavailable.
    """
    try:
        from langgraph.checkpoint.sqlite import SqliteSaver

        db_path = get_checkpointer_path()
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        checkpointer = SqliteSaver.from_conn_string(db_path)
        logger.info("checkpointer_initialized", db_path=db_path)
        return checkpointer
    except Exception as exc:
        logger.error("checkpointer_init_failed", error=str(exc))
        return None
