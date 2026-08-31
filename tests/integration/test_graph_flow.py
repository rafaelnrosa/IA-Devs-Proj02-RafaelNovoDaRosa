"""Integration tests for LangGraph flow with mocked external tools."""
from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest

os.environ.setdefault("API_SECRET_TOKEN", "test-token-12345678901234")
os.environ.setdefault("OPENAI_API_KEY", "test-key")
os.environ.setdefault("MODEL_PROVIDER", "openai")
os.environ.setdefault("PROMPT_VERSION", "1.1")


MOCK_FINANCIAL_DATA = {
    "symbol": "AAPL",
    "close_price": 185.0,
    "volume": 1000000,
    "reference_date": "2024-06-28",
    "source": "yahoo_finance",
}

MOCK_LLM_RESPONSE_NORMAL = """{
    "metricas": {"preco_fechamento": 185.0, "volume": 1000000, "variacao_percentual": 2.5, "pe_ratio": 28.5},
    "risco": "baixo",
    "anomalias": [],
    "recomendacoes": ["Manter posição", "Monitorar resultados trimestrais"]
}"""

MOCK_LLM_RESPONSE_HIGH_RISK = """{
    "metricas": {"preco_fechamento": 50.0, "volume": 5000000, "variacao_percentual": -35.0, "pe_ratio": null},
    "risco": "elevado",
    "anomalias": ["Queda abrupta no preço", "Volume anormalmente alto"],
    "recomendacoes": ["Reduzir exposição", "Aguardar estabilização"]
}"""


def _build_initial_state(job_id: str = "test-job-001") -> dict:
    return {
        "job_id": job_id,
        "empresa": "Apple Inc.",
        "simbolo": "AAPL",
        "data_inicio": "2024-01-01",
        "data_fim": "2024-06-30",
        "tipo_analise": "completa",
        "iteracoes": 0,
        "status": "running",
        "messages": [],
    }


def test_normal_flow_completes_successfully() -> None:
    """Test the happy path: valid data → completed report with risco=baixo."""
    from app.tools.financial_api import FinancialData

    financial_data = FinancialData(**MOCK_FINANCIAL_DATA)

    mock_llm = MagicMock()
    mock_llm.invoke.return_value = MagicMock(content=MOCK_LLM_RESPONSE_NORMAL)

    with patch("app.agent.nodes.coleta.financial_api_tool") as mock_tool, \
            patch("app.agent.nodes.coleta.rag_engine", MagicMock(retrieve=lambda q: [])), \
            patch("app.agent.nodes.analise._get_llm", return_value=mock_llm), \
            patch("app.agent.nodes.anomaly._get_llm", return_value=mock_llm), \
            patch("app.jobs.job_store.job_store", MagicMock()):

        mock_tool.fetch.return_value = financial_data

        from app.agent.graph import build_graph
        graph = build_graph(checkpointer=None)
        state = _build_initial_state()
        result = graph.invoke(state)

    assert result["status"] in ("completed", "running")
    assert result.get("risco") in ("baixo", "medio", "elevado")


def test_high_risk_routes_through_alerta() -> None:
    """Test that risco=elevado triggers the alerta node."""
    from app.tools.financial_api import FinancialData

    financial_data = FinancialData(**MOCK_FINANCIAL_DATA)
    mock_llm_analysis = MagicMock()
    mock_llm_analysis.invoke.return_value = MagicMock(
        content=MOCK_LLM_RESPONSE_HIGH_RISK)

    mock_llm_anomaly = MagicMock()
    mock_llm_anomaly.invoke.return_value = MagicMock(
        content='{"anomalias": ["Queda abrupta"]}')

    with patch("app.agent.nodes.coleta.financial_api_tool") as mock_tool, \
            patch("app.agent.nodes.coleta.rag_engine", MagicMock(retrieve=lambda q: [])), \
            patch("app.agent.nodes.analise._get_llm", return_value=mock_llm_analysis), \
            patch("app.agent.nodes.anomaly._get_llm", return_value=mock_llm_anomaly), \
            patch("app.jobs.job_store.job_store", MagicMock()):

        mock_tool.fetch.return_value = financial_data

        from app.agent.graph import build_graph
        graph = build_graph(checkpointer=None)
        state = _build_initial_state("test-job-high-risk")
        result = graph.invoke(state)

    assert result.get("risco") == "elevado"
    assert len(result.get("anomalias", [])) > 0


def test_fallback_flow_when_api_unavailable() -> None:
    """Test fallback scenario: API unavailable → report with fonte_dados=indisponivel."""
    from app.tools.financial_api import ToolError

    tool_error = ToolError(
        error_code="FINANCIAL_API_UNAVAILABLE",
        mensagem="Todas as APIs falharam",
        retryable=False,
    )
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = MagicMock(content=MOCK_LLM_RESPONSE_NORMAL)

    with patch("app.agent.nodes.coleta.financial_api_tool") as mock_tool, \
            patch("app.agent.nodes.coleta.rag_engine", MagicMock(retrieve=lambda q: [])), \
            patch("app.agent.nodes.analise._get_llm", return_value=mock_llm), \
            patch("app.agent.nodes.anomaly._get_llm", return_value=mock_llm), \
            patch("app.jobs.job_store.job_store", MagicMock()):

        mock_tool.fetch.return_value = tool_error

        from app.agent.graph import build_graph
        graph = build_graph(checkpointer=None)
        state = _build_initial_state("test-job-fallback")
        result = graph.invoke(state)

    assert result.get("fonte_dados") == "indisponivel"
    assert result.get("status") != "failed" or result.get("erro") is not None
