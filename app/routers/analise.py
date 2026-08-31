"""Router: /analise — start and query financial analysis jobs."""
from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from fastapi.responses import JSONResponse, StreamingResponse

from app.models.requests import AnaliseRequest
from app.models.responses import ErrorResponse, JobStatusResponse, Relatorio
from app.observability.logger import bind_trace_id, get_logger
from app.security.auth import verify_token
from app.security.safety_guard import safety_guard

router = APIRouter(prefix="/analise", tags=["analise"])
logger = get_logger(__name__)

ANALYSIS_TIMEOUT_SECONDS = 120


async def _run_analysis(job_id: str, request: AnaliseRequest) -> None:
    """Background task: run LangGraph analysis and update job store."""
    from app.agent.graph import build_graph
    from app.agent.checkpointer import create_checkpointer
    from app.jobs.job_store import job_store

    bind_trace_id(job_id)
    if job_store:
        job_store.update(job_id, "running")

    try:
        checkpointer = create_checkpointer()
        graph = build_graph(checkpointer=checkpointer)

        initial_state = {
            "job_id": job_id,
            "empresa": request.empresa,
            "simbolo": request.simbolo,
            "data_inicio": request.data_inicio.isoformat(),
            "data_fim": request.data_fim.isoformat(),
            "tipo_analise": request.tipo_analise,
            "iteracoes": 0,
            "status": "running",
            "messages": [],
        }

        config = {"configurable": {"thread_id": job_id}}
        await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: graph.invoke(initial_state, config=config),
        )

    except Exception as exc:
        logger.error("analysis_background_failed",
                     job_id=job_id, error=str(exc))
        if job_store:
            job_store.update(job_id, "failed", error=str(exc))


@router.post(
    "",
    response_model=JobStatusResponse,
    status_code=202,
    dependencies=[Depends(verify_token)],
)
async def start_analysis(
    request: AnaliseRequest,
    background_tasks: BackgroundTasks,
) -> JobStatusResponse:
    """Start an asynchronous financial analysis."""
    from app.jobs.job_store import job_store
    from app.security.safety_guard import safety_guard

    # Safety check on empresa field
    violation = safety_guard.inspect(request.empresa)
    if violation:
        payload = violation.model_dump()
        logger.warning("safety_violation_analise", **payload)
        return JSONResponse(status_code=400, content=payload)

    job_id = str(uuid.uuid4())
    if job_store:
        record = job_store.create(job_id)
    else:
        raise HTTPException(status_code=503, detail={
                            "error_code": "SERVICE_UNAVAILABLE", "mensagem": "JobStore não inicializado"})

    background_tasks.add_task(_run_analysis, job_id, request)
    logger.info("analysis_started", job_id=job_id, empresa=request.empresa)

    return JobStatusResponse(
        job_id=record["job_id"],
        status=record["status"],
        created_at=record["created_at"],
    )


@router.get(
    "/{job_id}",
    response_model=JobStatusResponse,
    dependencies=[Depends(verify_token)],
)
async def get_analysis_status(job_id: str) -> JobStatusResponse:
    """Get the status and result of an analysis job."""
    from app.jobs.job_store import job_store

    if job_store is None:
        raise HTTPException(status_code=503, detail={
                            "error_code": "SERVICE_UNAVAILABLE", "mensagem": "JobStore não inicializado"})

    record = job_store.get(job_id)
    if record is None:
        raise HTTPException(
            status_code=404,
            detail={"error_code": "JOB_NOT_FOUND",
                    "mensagem": f"Job '{job_id}' não encontrado"},
        )

    result = None
    if record["status"] in ("completed",) and record.get("result"):
        result = Relatorio(**record["result"])

    return JobStatusResponse(
        job_id=record["job_id"],
        status=record["status"],
        created_at=record["created_at"],
        result=result,
        error=record.get("error"),
    )


@router.get(
    "/{job_id}/pdf",
    dependencies=[Depends(verify_token)],
)
async def export_pdf(job_id: str) -> StreamingResponse:
    """Export analysis report as PDF."""
    from app.jobs.job_store import job_store

    if job_store is None:
        raise HTTPException(status_code=503, detail={
                            "error_code": "SERVICE_UNAVAILABLE", "mensagem": "JobStore não inicializado"})

    record = job_store.get(job_id)
    if not record:
        raise HTTPException(status_code=404, detail={
                            "error_code": "JOB_NOT_FOUND", "mensagem": f"Job '{job_id}' não encontrado"})

    if record["status"] != "completed" or not record.get("result"):
        raise HTTPException(status_code=409, detail={
                            "error_code": "JOB_NOT_COMPLETED", "mensagem": "Análise ainda não concluída"})

    try:
        from app.utils.pdf_export import export_pdf as _export_pdf
        relatorio = Relatorio(**record["result"])
        pdf_bytes = _export_pdf(relatorio)
        return StreamingResponse(
            iter([pdf_bytes]),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="relatorio_{job_id}.pdf"'},
        )
    except Exception as exc:
        logger.error("pdf_export_failed", job_id=job_id, error=str(exc))
        raise HTTPException(
            status_code=500,
            detail={"error_code": "PDF_EXPORT_FAILED",
                    "mensagem": f"Falha ao gerar PDF: {exc}"},
        )
