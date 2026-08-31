"""Node: ingestao — initializes AgentState from input data."""
from __future__ import annotations

import uuid
from typing import Any

from app.agent.state import AgentState
from app.observability.logger import bind_trace_id, get_logger

logger = get_logger(__name__)


def node_ingestao(state: AgentState) -> AgentState:
    """Extract input fields and initialize AgentState."""
    try:
        job_id = state.get("job_id") or str(uuid.uuid4())
        bind_trace_id(job_id)
        logger.info("node_ingestao_started", job_id=job_id,
                    empresa=state.get("empresa"))

        updates: dict[str, Any] = {
            "job_id": job_id,
            "empresa": state.get("empresa", ""),
            "simbolo": state.get("simbolo", ""),
            "data_inicio": str(state.get("data_inicio", "")),
            "data_fim": str(state.get("data_fim", "")),
            "tipo_analise": state.get("tipo_analise", "completa"),
            "iteracoes": 0,
            "status": "running",
            "financial_data": None,
            "rag_context": None,
            "fonte_dados": "api",
            "metricas": None,
            "risco": None,
            "anomalias": None,
            "recomendacoes": None,
            "erro": None,
            "messages": [],
        }

        logger.info("node_ingestao_completed", job_id=job_id)
        return {**state, **updates}

    except Exception as exc:
        logger.error("node_ingestao_failed", error=str(exc), node="ingestao")
        return {**state, "status": "failed", "erro": f"ingestao: {exc}"}
