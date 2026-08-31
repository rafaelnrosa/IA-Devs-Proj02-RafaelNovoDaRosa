"""Router: /webhook/analise — low-code trigger endpoint."""
from __future__ import annotations

import uuid
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import JSONResponse
from app.models.requests import WebhookAnaliseRequest
from app.models.responses import JobStatusResponse, Relatorio
from app.observability.logger import bind_trace_id, get_logger
from app.security.auth import verify_token
from app.security.safety_guard import safety_guard

router = APIRouter(prefix="/webhook/analise", tags=["webhook"])
logger = get_logger(__name__)


async def _run_webhook_analysis(job_id: str, request: WebhookAnaliseRequest) -> None:
    """Background task for webhook-triggered analysis."""
    from app.agent.graph import build_graph
    from app.agent.checkpointer import create_checkpointer
    from app.jobs.job_store import job_store
    import asyncio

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
        logger.error("webhook_analysis_failed", job_id=job_id, error=str(exc))
        if job_store:
            from app.jobs.job_store import job_store as js
            if js:
                js.update(job_id, "failed", error=str(exc))


@router.post("", response_model=JobStatusResponse, status_code=202, dependencies=[Depends(verify_token)])
async def trigger_analysis(
    request: WebhookAnaliseRequest,
    background_tasks: BackgroundTasks,
) -> JobStatusResponse:
    """Trigger financial analysis via webhook (low-code integration)."""
    from app.jobs.job_store import job_store
    import structlog

    violation = safety_guard.inspect(request.empresa)
    if violation:
        payload = violation.model_dump()
        return JSONResponse(status_code=400, content=payload)

    job_id = str(uuid.uuid4())
    if not job_store:
        raise HTTPException(status_code=503, detail={
                            "error_code": "SERVICE_UNAVAILABLE", "mensagem": "JobStore não inicializado"})

    record = job_store.create(job_id)
    background_tasks.add_task(_run_webhook_analysis, job_id, request)

    logger.info(
        "webhook_analysis_triggered",
        job_id=job_id,
        empresa=request.empresa,
        simbolo=request.simbolo,
    )

    return JobStatusResponse(
        job_id=record["job_id"],
        status=record["status"],
        created_at=record["created_at"],
    )


@router.get("/{job_id}", response_model=JobStatusResponse, dependencies=[Depends(verify_token)])
async def get_webhook_status(job_id: str) -> JobStatusResponse:
    """Get status of a webhook-triggered analysis."""
    from app.jobs.job_store import job_store

    if not job_store:
        raise HTTPException(status_code=503, detail={
                            "error_code": "SERVICE_UNAVAILABLE", "mensagem": "JobStore não inicializado"})

    record = job_store.get(job_id)
    if not record:
        raise HTTPException(
            status_code=404,
            detail={"error_code": "JOB_NOT_FOUND",
                    "mensagem": f"Job '{job_id}' não encontrado"},
        )

    result = None
    if record["status"] == "completed" and record.get("result"):
        result = Relatorio(**record["result"])

    return JobStatusResponse(
        job_id=record["job_id"],
        status=record["status"],
        created_at=record["created_at"],
        result=result,
        error=record.get("error"),
    )
