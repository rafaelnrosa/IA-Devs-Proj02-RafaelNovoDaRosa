"""Nodes: coleta_financial and coleta_rag — parallel data collection."""
from __future__ import annotations

from datetime import date

from app.agent.state import AgentState
from app.observability.logger import get_logger
from app.observability.tracer import get_tracer
from app.tools.financial_api import FinancialAPIRequest, FinancialData, financial_api_tool
from app.tools.rag_engine import rag_engine

logger = get_logger(__name__)
tracer = get_tracer("coleta")


def node_coleta_financial(state: AgentState) -> AgentState:
    """Fetch financial market data via FinancialAPI_Tool."""
    job_id = state.get("job_id", "")
    try:
        logger.info("node_coleta_financial_started",
                    job_id=job_id, simbolo=state.get("simbolo"))

        with tracer.start_as_current_span("coleta_financial") as span:
            span.set_attribute("job_id", job_id)
            span.set_attribute("symbol", state.get("simbolo", ""))

            request = FinancialAPIRequest(
                symbol=state.get("simbolo", ""),
                start_date=date.fromisoformat(state.get("data_inicio", "")),
                end_date=date.fromisoformat(state.get("data_fim", "")),
            )
            result = financial_api_tool.fetch(request)

        if isinstance(result, FinancialData):
            logger.info(
                "node_coleta_financial_success",
                job_id=job_id,
                source=result.source,
            )
            return {**state, "financial_data": result.model_dump(), "fonte_dados": result.source}
        else:
            logger.warning(
                "node_coleta_financial_tool_error",
                job_id=job_id,
                error_code=result.error_code,
            )
            return {**state, "financial_data": None, "fonte_dados": "indisponivel"}

    except Exception as exc:
        logger.error("node_coleta_financial_failed",
                     job_id=job_id, error=str(exc))
        return {**state, "financial_data": None, "fonte_dados": "indisponivel"}


def node_coleta_rag(state: AgentState) -> AgentState:
    """Retrieve relevant document chunks from RAG Engine."""
    job_id = state.get("job_id", "")
    try:
        logger.info("node_coleta_rag_started", job_id=job_id)

        if rag_engine is None:
            logger.warning("node_coleta_rag_not_initialized", job_id=job_id)
            return {**state, "rag_context": []}

        with tracer.start_as_current_span("coleta_rag") as span:
            span.set_attribute("job_id", job_id)
            query = f"{state.get('empresa', '')} {state.get('tipo_analise', '')}"
            chunks = rag_engine.retrieve(query)

        logger.info("node_coleta_rag_completed",
                    job_id=job_id, chunks=len(chunks))
        return {**state, "rag_context": chunks}

    except Exception as exc:
        logger.error("node_coleta_rag_failed", job_id=job_id, error=str(exc))
        return {**state, "rag_context": []}
