"""Node: analise — LLM-based financial analysis."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from app.agent.state import AgentState
from app.observability.logger import get_logger
from app.observability.metrics import track_node_metrics

logger = get_logger(__name__)

MAX_ITERATIONS = 3


def _get_llm() -> Any:
    provider = os.environ.get("MODEL_PROVIDER", "openai").lower()
    model_name = os.environ.get("MODEL_NAME", "gpt-4o-mini")
    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=model_name, temperature=0)
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=model_name, temperature=0)


@track_node_metrics("analise")
def node_analise(state: AgentState) -> AgentState:
    """Run LLM analysis on collected financial data."""
    job_id = state.get("job_id", "")
    try:
        iteracoes = state.get("iteracoes", 0)
        if iteracoes >= MAX_ITERATIONS:
            logger.warning("node_analise_max_iterations",
                           job_id=job_id, iteracoes=iteracoes)
            return {**state, "status": "incomplete"}

        logger.info("node_analise_started",
                    job_id=job_id, iteracao=iteracoes + 1)

        # Load prompt from registry
        from app.prompts.registry import PromptRegistry, ConfigurationError
        versions_dir = Path(__file__).parent.parent.parent / \
            "prompts" / "versions"
        registry = PromptRegistry(versions_dir)
        prompt_version = os.environ.get("PROMPT_VERSION", "1.1")
        try:
            system_prompt = registry.get("analise_financeira", prompt_version)
        except ConfigurationError:
            system_prompt = registry.get("analise_financeira", "1.0")

        # Build user message
        financial_data = state.get("financial_data") or {}
        rag_context = state.get("rag_context") or []
        rag_text = "\n\n".join(
            rag_context) if rag_context else "Nenhum documento contextual disponível."

        user_message = (
            f"Empresa: {state.get('empresa')}\n"
            f"Símbolo: {state.get('simbolo')}\n"
            f"Período: {state.get('data_inicio')} a {state.get('data_fim')}\n"
            f"Tipo de análise: {state.get('tipo_analise')}\n\n"
            f"Dados financeiros:\n{json.dumps(financial_data, ensure_ascii=False, indent=2)}\n\n"
            f"Contexto de documentos:\n{rag_text}"
        )

        llm = _get_llm()
        from langchain_core.messages import HumanMessage, SystemMessage
        messages = [SystemMessage(content=system_prompt),
                    HumanMessage(content=user_message)]
        response = llm.invoke(messages)

        # Parse JSON response
        content = response.content.strip()
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]

        parsed = json.loads(content)
        metricas = parsed.get("metricas", {})
        risco = parsed.get("risco", "baixo")
        recomendacoes = parsed.get("recomendacoes", [])

        logger.info("node_analise_completed", job_id=job_id, risco=risco)
        return {
            **state,
            "iteracoes": iteracoes + 1,
            "metricas": metricas,
            "risco": risco,
            "recomendacoes": recomendacoes,
            "messages": state.get("messages", []) + [
                {"role": "user", "content": user_message},
                {"role": "assistant", "content": response.content},
            ],
        }

    except json.JSONDecodeError as exc:
        logger.error("node_analise_json_error", job_id=job_id, error=str(exc))
        return {**state, "status": "failed", "erro": f"Erro ao parsear resposta do LLM: {exc}"}
    except Exception as exc:
        logger.error("node_analise_failed", job_id=job_id,
                     error=str(exc), node="analise")
        return {**state, "status": "failed", "erro": f"analise: {exc}"}
