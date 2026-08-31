"""Node: anomaly_detector — detects anomalies in financial metrics."""
from __future__ import annotations

import json
import os
from typing import Any

from app.agent.state import AgentState
from app.observability.logger import get_logger
from app.observability.metrics import track_node_metrics

logger = get_logger(__name__)


def _get_llm() -> Any:
    provider = os.environ.get("MODEL_PROVIDER", "openai").lower()
    model_name = os.environ.get("MODEL_NAME", "gpt-4o-mini")
    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=model_name, temperature=0)
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=model_name, temperature=0)


@track_node_metrics("anomaly_detector")
def node_anomaly(state: AgentState) -> AgentState:
    """Detect anomalies in financial metrics using LLM."""
    job_id = state.get("job_id", "")
    try:
        financial_data = state.get("financial_data")
        metricas = state.get("metricas")

        if not financial_data or not metricas:
            logger.warning("node_anomaly_insufficient_data", job_id=job_id)
            return {**state, "anomalias": ["Dados insuficientes para detectar anomalias"]}

        logger.info("node_anomaly_started", job_id=job_id)

        system_prompt = (
            "Você é um detector de anomalias financeiras. "
            "Analise as métricas fornecidas e identifique anomalias ou inconsistências. "
            "Retorne SOMENTE um JSON com o campo 'anomalias' contendo uma lista de strings. "
            "Se não houver anomalias, retorne {\"anomalias\": []}."
        )
        user_message = (
            f"Dados financeiros brutos:\n{json.dumps(financial_data, ensure_ascii=False, indent=2)}\n\n"
            f"Métricas calculadas:\n{json.dumps(metricas, ensure_ascii=False, indent=2)}"
        )

        llm = _get_llm()
        from langchain_core.messages import HumanMessage, SystemMessage
        response = llm.invoke(
            [SystemMessage(content=system_prompt), HumanMessage(content=user_message)])

        content = response.content.strip()
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]

        parsed = json.loads(content)
        anomalias = parsed.get("anomalias", [])

        logger.info("node_anomaly_completed", job_id=job_id,
                    anomalias_count=len(anomalias))
        return {**state, "anomalias": anomalias}

    except Exception as exc:
        logger.error("node_anomaly_failed", job_id=job_id,
                     error=str(exc), node="anomaly_detector")
        return {**state, "anomalias": [f"Erro na detecção de anomalias: {exc}"]}
