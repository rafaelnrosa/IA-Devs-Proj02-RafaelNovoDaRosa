"""
app.tools — ferramentas do agente de análise financeira.

Exporta:
- RAGEngine: motor de recuperação de documentos (ChromaDB + OpenAI Embeddings)
- rag_engine: instância singleton inicializada no lifespan do FastAPI

FinancialAPITool e ToolRegistry serão exportados quando implementados
(tarefas 5 e 7 do plano de implementação).
"""

from app.tools.rag_engine import RAGEngine, rag_engine

__all__ = [
    "RAGEngine",
    "rag_engine",
]
