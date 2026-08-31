"""Node: alerta — triggered when risk level is 'elevado'."""
from __future__ import annotations

from app.agent.state import AgentState
from app.observability.logger import get_logger
from app.observability.tracer import get_tracer

logger = get_logger(__name__)
tracer = get_tracer("alerta")


def node_alerta(state: AgentState) -> AgentState:
    """Log and trace high-risk alert. Does not modify state."""
    job_id = state.get("job_id", "")
    with tracer.start_as_current_span("alerta_risco_elevado") as span:
        span.set_attribute("job_id", job_id)
        span.set_attribute("empresa", state.get("empresa", ""))
        span.set_attribute("risco", state.get("risco", ""))

        logger.warning(
            "alerta_risco_elevado",
            job_id=job_id,
            empresa=state.get("empresa"),
            risco=state.get("risco"),
            anomalias=state.get("anomalias", []),
        )
    return state
