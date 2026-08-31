"""Router: /documentos — document ingestion for RAG."""
from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile

from app.models.responses import IngestaoResponse
from app.observability.logger import get_logger
from app.security.auth import verify_token

router = APIRouter(prefix="/documentos", tags=["documentos"])
logger = get_logger(__name__)


@router.post(
    "/ingesta",
    response_model=IngestaoResponse,
    dependencies=[Depends(verify_token)],
)
async def ingest_document(file: UploadFile) -> IngestaoResponse:
    """Ingest a financial document (PDF, TXT, DOCX) into the RAG vector store."""
    from app.tools.rag_engine import rag_engine

    if rag_engine is None:
        raise HTTPException(
            status_code=503,
            detail={"error_code": "RAG_UNAVAILABLE",
                    "mensagem": "RAG Engine não inicializado"},
        )

    filename = file.filename or "documento"
    content = await file.read()

    with tempfile.NamedTemporaryFile(
        suffix=Path(filename).suffix, delete=False
    ) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    try:
        logger.info("document_ingest_requested",
                    filename=filename, size_bytes=len(content))
        result = rag_engine.ingest(tmp_path, filename)
        return result
    finally:
        Path(tmp_path).unlink(missing_ok=True)
