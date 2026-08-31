"""
JobStore — tracks async analysis job status.

In-memory store (dict) for fast access + SQLite persistence for
survival across restarts. States: pending → running → completed | failed.
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional, TypedDict

from app.observability.logger import get_logger

logger = get_logger(__name__)

JobStatus = Literal["pending", "running", "completed", "failed"]


class JobRecord(TypedDict):
    job_id: str
    status: JobStatus
    created_at: str
    result: Optional[dict]
    error: Optional[str]


class JobStore:
    """Thread-safe job store with in-memory + SQLite persistence."""

    def __init__(self, db_path: Optional[str] = None) -> None:
        self._store: dict[str, JobRecord] = {}
        self._db_path = db_path or os.environ.get(
            "SQLITE_CHECKPOINT_PATH", "./data/checkpoints/checkpoints.db"
        ).replace("checkpoints.db", "jobs.db")
        self._init_db()
        self._load_from_db()

    def _init_db(self) -> None:
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    result TEXT,
                    error TEXT
                )
                """
            )
            conn.commit()

    def _load_from_db(self) -> None:
        """Restore in-memory store from SQLite on startup."""
        try:
            with sqlite3.connect(self._db_path) as conn:
                rows = conn.execute("SELECT * FROM jobs").fetchall()
                for row in rows:
                    job_id, status, created_at, result_json, error = row
                    self._store[job_id] = JobRecord(
                        job_id=job_id,
                        status=status,  # type: ignore[arg-type]
                        created_at=created_at,
                        result=json.loads(
                            result_json) if result_json else None,
                        error=error,
                    )
        except Exception as exc:
            logger.warning("job_store_load_failed", error=str(exc))

    def _persist(self, record: JobRecord) -> None:
        try:
            with sqlite3.connect(self._db_path) as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO jobs (job_id, status, created_at, result, error)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        record["job_id"],
                        record["status"],
                        record["created_at"],
                        json.dumps(record["result"]
                                   ) if record["result"] else None,
                        record["error"],
                    ),
                )
                conn.commit()
        except Exception as exc:
            logger.error("job_store_persist_failed",
                         job_id=record["job_id"], error=str(exc))

    def create(self, job_id: str) -> JobRecord:
        record = JobRecord(
            job_id=job_id,
            status="pending",
            created_at=datetime.now(timezone.utc).isoformat(),
            result=None,
            error=None,
        )
        self._store[job_id] = record
        self._persist(record)
        logger.info("job_created", job_id=job_id)
        return record

    def update(
        self,
        job_id: str,
        status: JobStatus,
        result: Optional[dict] = None,
        error: Optional[str] = None,
    ) -> Optional[JobRecord]:
        record = self._store.get(job_id)
        if record is None:
            logger.warning("job_update_not_found", job_id=job_id)
            return None
        record["status"] = status
        if result is not None:
            record["result"] = result
        if error is not None:
            record["error"] = error
        self._persist(record)
        logger.info("job_updated", job_id=job_id, status=status)
        return record

    def get(self, job_id: str) -> Optional[JobRecord]:
        return self._store.get(job_id)


# Global singleton — initialized eagerly so ASGI tests and startup hooks share the same state.
job_store: JobStore = JobStore()
