from typing import TypedDict, Optional, List, Annotated
from langgraph.graph.message import add_messages


class FinancialData(TypedDict):
    symbol: str
    close_price: float
    volume: int
    reference_date: str
    source: str  # "yahoo_finance" | "alpha_vantage" | "cache" | "unavailable"


class AgentState(TypedDict):
    # Input
    job_id: str
    empresa: str
    simbolo: str
    data_inicio: str
    data_fim: str
    tipo_analise: str

    # Dados coletados
    financial_data: Optional[FinancialData]
    rag_context: Optional[List[str]]
    fonte_dados: str  # "api" | "cache" | "indisponivel"

    # Análise
    metricas: Optional[dict]
    risco: Optional[str]  # "baixo" | "medio" | "elevado"
    anomalias: Optional[List[str]]
    recomendacoes: Optional[List[str]]

    # Controle de loop
    iteracoes: int
    status: str  # "running" | "completed" | "failed" | "incomplete"
    erro: Optional[str]

    # Mensagens LLM
    messages: Annotated[list, add_messages]
