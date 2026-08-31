"""Node: validacao — validates required AgentState fields."""
from __future__ import annotations

import re
from datetime import date

from app.agent.state import AgentState
from app.observability.logger import get_logger

logger = get_logger(__name__)

_SYMBOL_RE = re.compile(r"^[A-Z0-9]{1,10}$")


def node_validacao(state: AgentState) -> AgentState:
    """Validate empresa, simbolo and date fields."""
    try:
        job_id = state.get("job_id", "")
        logger.info("node_validacao_started", job_id=job_id)

        errors: list[str] = []

        empresa = state.get("empresa", "").strip()
        if not empresa:
            errors.append("Campo 'empresa' é obrigatório e não pode ser vazio")

        simbolo = state.get("simbolo", "").strip()
        if not _SYMBOL_RE.match(simbolo):
            errors.append(
                f"Campo 'simbolo' inválido: '{simbolo}'. "
                "Use apenas letras maiúsculas e dígitos (1-10 chars)."
            )

        try:
            d_inicio = date.fromisoformat(state.get("data_inicio", ""))
        except ValueError:
            errors.append(
                "Campo 'data_inicio' inválido. Use formato YYYY-MM-DD.")
            d_inicio = None

        try:
            d_fim = date.fromisoformat(state.get("data_fim", ""))
        except ValueError:
            errors.append("Campo 'data_fim' inválido. Use formato YYYY-MM-DD.")
            d_fim = None

        if d_inicio and d_fim and d_inicio > d_fim:
            errors.append(
                "'data_inicio' deve ser anterior ou igual a 'data_fim'")

        if errors:
            msg = "; ".join(errors)
            logger.warning("node_validacao_failed",
                           job_id=job_id, errors=errors)
            return {**state, "status": "failed", "erro": msg}

        logger.info("node_validacao_passed", job_id=job_id)
        return state

    except Exception as exc:
        logger.error("node_validacao_error", error=str(exc), node="validacao")
        return {**state, "status": "failed", "erro": f"validacao: {exc}"}
