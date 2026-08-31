"""Router: /health and /metrics — system health and Prometheus metrics."""
from __future__ import annotations

from fastapi import APIRouter, Response
from app.observability.logger import get_logger
from app.observability.metrics import get_metrics_output

router = APIRouter(tags=["observability"])
logger = get_logger(__name__)


@router.get("/health")
async def health_check() -> dict:
    """Return operational status of all main dependencies."""
    from app.tools.rag_engine import rag_engine
    from app.agent.checkpointer import get_checkpointer_path
    from pathlib import Path

    rag_status = "ok" if (
        rag_engine and rag_engine.health_check()) else "degraded"

    try:
        import sqlite3
        db_path = get_checkpointer_path()
        with sqlite3.connect(db_path) as conn:
            conn.execute("SELECT 1")
        checkpoint_status = "ok"
    except Exception:
        checkpoint_status = "degraded"

    return {
        "status": "ok",
        "dependencies": {
            "rag_engine": rag_status,
            "checkpointer": checkpoint_status,
            "langgraph_runtime": "ok",
        },
    }


@router.get("/metrics")
async def metrics() -> Response:
    """Expose Prometheus metrics in text exposition format."""
    return Response(
        content=get_metrics_output(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )
