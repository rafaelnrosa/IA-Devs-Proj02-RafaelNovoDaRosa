"""
LangGraph StateGraph — main agent graph definition.

Flow:
  START → ingestao → validacao → [coleta_financial ∥ coleta_rag]
        → merge_dados → analise → anomaly_detector
        → (risco==elevado) → alerta → gera_relatorio → END
        → (outros)                 → gera_relatorio → END
"""
from __future__ import annotations

from typing import Optional

from langgraph.graph import END, START, StateGraph

from app.agent.nodes.alerta import node_alerta
from app.agent.nodes.analise import node_analise
from app.agent.nodes.anomaly import node_anomaly
from app.agent.nodes.coleta import node_coleta_financial, node_coleta_rag
from app.agent.nodes.ingestao import node_ingestao
from app.agent.nodes.merge import node_merge
from app.agent.nodes.relatorio import node_relatorio
from app.agent.nodes.validacao import node_validacao
from app.agent.state import AgentState


def route_by_risk(state: AgentState) -> str:
    """Route to 'alerta' if risk is 'elevado', else 'gera_relatorio'."""
    return "alerta" if state.get("risco") == "elevado" else "gera_relatorio"


def route_after_validacao(state: AgentState) -> str:
    """Short-circuit to gera_relatorio if validation failed."""
    if state.get("status") == "failed":
        return "gera_relatorio"
    return "coleta"


def build_graph(checkpointer=None):  # type: ignore[no-untyped-def]
    """Build and compile the LangGraph StateGraph.

    Args:
        checkpointer: Optional SqliteSaver for state persistence.

    Returns:
        Compiled LangGraph graph ready for invocation.
    """
    graph = StateGraph(AgentState)

    # Register nodes
    graph.add_node("ingestao", node_ingestao)
    graph.add_node("validacao", node_validacao)
    graph.add_node("coleta_financial", node_coleta_financial)
    graph.add_node("coleta_rag", node_coleta_rag)
    graph.add_node("merge_dados", node_merge)
    graph.add_node("analise", node_analise)
    graph.add_node("anomaly_detector", node_anomaly)
    graph.add_node("alerta", node_alerta)
    graph.add_node("gera_relatorio", node_relatorio)

    # Sequential edges
    graph.add_edge(START, "ingestao")
    graph.add_edge("ingestao", "validacao")

    # Fan-out: validacao → parallel collection
    graph.add_edge("validacao", "coleta_financial")
    graph.add_edge("validacao", "coleta_rag")

    # Fan-in: both collection nodes → merge
    graph.add_edge("coleta_financial", "merge_dados")
    graph.add_edge("coleta_rag", "merge_dados")

    # Sequential: merge → analise → anomaly_detector
    graph.add_edge("merge_dados", "analise")
    graph.add_edge("analise", "anomaly_detector")

    # Conditional: anomaly_detector → alerta | gera_relatorio
    graph.add_conditional_edges(
        "anomaly_detector",
        route_by_risk,
        {"alerta": "alerta", "gera_relatorio": "gera_relatorio"},
    )

    # alerta always leads to report
    graph.add_edge("alerta", "gera_relatorio")
    graph.add_edge("gera_relatorio", END)

    return graph.compile(checkpointer=checkpointer)
