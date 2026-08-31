"""
FastAPI application entrypoint — Agente de Análise Financeira.

Lifespan:
  - Initialize ChromaDB / RAG Engine
  - Initialize SQLite Checkpointer
  - Initialize JobStore
  - Build LangGraph
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.observability.logger import get_logger

load_dotenv()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize and teardown all application dependencies."""
    logger.info("app_startup_begin")

    # --- RAG Engine ---
    try:
        import app.tools.rag_engine as rag_module
        if rag_module.rag_engine is None or not getattr(rag_module.rag_engine, "_initialized", False):
            rag_module.rag_engine = rag_module.RAGEngine()
        logger.info("rag_engine_ready")
    except Exception as exc:
        logger.error("rag_engine_startup_failed", error=str(exc))

    # --- JobStore ---
    try:
        import app.jobs.job_store as js_module
        if js_module.job_store is None:
            js_module.job_store = js_module.JobStore()
        logger.info("job_store_ready")
    except Exception as exc:
        logger.error("job_store_startup_failed", error=str(exc))

    logger.info("app_startup_complete")
    yield

    logger.info("app_shutdown")


app = FastAPI(
    title="Agente de Análise Financeira",
    description=(
        "Sistema híbrido baseado em LangGraph para análise financeira com RAG, "
        "observabilidade correlacionada e automação low-code."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc: HTTPException):
    """Return structured error payloads at the top level for API contracts."""
    detail = exc.detail
    if isinstance(detail, dict) and "error_code" in detail:
        return JSONResponse(status_code=exc.status_code, content=detail)
    if isinstance(detail, str):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error_code": "HTTP_ERROR", "mensagem": detail},
        )
    return JSONResponse(
        status_code=exc.status_code,
        content={"error_code": "HTTP_ERROR",
                 "mensagem": "Erro interno da requisição"},
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
from app.routers import analise, documentos, health, webhook  # noqa: E402

app.include_router(analise.router)
app.include_router(documentos.router)
app.include_router(webhook.router)
app.include_router(health.router)
