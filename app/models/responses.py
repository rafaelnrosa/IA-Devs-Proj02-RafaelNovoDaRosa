from pydantic import BaseModel
from datetime import datetime
from typing import List, Optional, Literal


class MetricasFinanceiras(BaseModel):
    preco_fechamento: float
    volume: int
    variacao_percentual: Optional[float] = None
    pe_ratio: Optional[float] = None


class Relatorio(BaseModel):
    job_id: str
    empresa: str
    data_analise: datetime
    metricas: MetricasFinanceiras
    anomalias: List[str]
    recomendacoes: List[str]
    status: Literal["completed", "failed", "incomplete"]
    fonte_dados: Literal["api", "cache", "indisponivel"]
    risco: Literal["baixo", "medio", "elevado"]


class JobStatusResponse(BaseModel):
    job_id: str
    status: Literal["pending", "running", "completed", "failed"]
    created_at: str
    result: Optional[Relatorio] = None
    error: Optional[str] = None


class ErrorResponse(BaseModel):
    error_code: str
    mensagem: str
    detalhes: Optional[dict] = None


class IngestaoResponse(BaseModel):
    doc_id: str
    chunks_indexed: int
    status: Literal["success", "error"]
    mensagem: str


class PDFExportError(BaseModel):
    error_code: str
    mensagem: str
