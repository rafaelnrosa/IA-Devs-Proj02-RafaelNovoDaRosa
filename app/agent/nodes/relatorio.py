"""Node: gera_relatorio — builds final Relatorio and persists to JobStore."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from app.agent.state import AgentState
from app.models.responses import MetricasFinanceiras, Relatorio
from app.observability.logger import get_logger
from app.observability.metrics import track_node_metrics

logger = get_logger(__name__)


@track_node_metrics("gera_relatorio")
def node_relatorio(state: AgentState) -> AgentState:
    """Serialize AgentState into Relatorio and persist to JobStore."""
    job_id = state.get("job_id", "")
    try:
        from app.jobs.job_store import job_store

        logger.info("node_relatorio_started", job_id=job_id)

        metricas_raw = state.get("metricas") or {}
        metricas = MetricasFinanceiras(
            preco_fechamento=float(metricas_raw.get("preco_fechamento", 0.0)),
            volume=int(metricas_raw.get("volume", 0)),
            variacao_percentual=metricas_raw.get("variacao_percentual"),
            pe_ratio=metricas_raw.get("pe_ratio"),
        )

        status = state.get("status", "running")
        final_status = "completed" if status == "running" else status

        relatorio = Relatorio(
            job_id=job_id,
            empresa=state.get("empresa", ""),
            data_analise=datetime.now(timezone.utc),
            metricas=metricas,
            anomalias=state.get("anomalias") or [],
            recomendacoes=state.get("recomendacoes") or [],
            status=final_status,  # type: ignore[arg-type]
            # type: ignore[arg-type]
            fonte_dados=state.get("fonte_dados", "indisponivel"),
            risco=state.get("risco", "baixo"),  # type: ignore[arg-type]
        )

        if job_store is not None:
            job_store.update(job_id, "completed",
                             result=relatorio.model_dump(mode="json"))

        logger.info("node_relatorio_completed",
                    job_id=job_id, status=final_status)
        return {**state, "status": final_status}

    except Exception as exc:
        logger.error("node_relatorio_failed", job_id=job_id,
                     error=str(exc), node="gera_relatorio")
        if job_store is not None:
            from app.jobs.job_store import job_store as js
            if js:
                js.update(job_id, "failed", error=str(exc))
        return {**state, "status": "failed", "erro": f"gera_relatorio: {exc}"}
