"""Node: merge_dados — fan-in after parallel data collection."""
from __future__ import annotations

from app.agent.state import AgentState
from app.observability.logger import get_logger

logger = get_logger(__name__)


def node_merge(state: AgentState) -> AgentState:
    """Consolidate results from parallel collection nodes."""
    job_id = state.get("job_id", "")
    logger.info(
        "node_merge_completed",
        job_id=job_id,
        has_financial=state.get("financial_data") is not None,
        rag_chunks=len(state.get("rag_context") or []),
        fonte_dados=state.get("fonte_dados"),
    )
    return state
