"""
RAG Engine — document ingestion and semantic retrieval using ChromaDB.

Supports PDF, TXT, DOCX documents up to 50 MB.
Uses OpenAI text-embedding-3-small for embeddings.
Similarity threshold: 0.75 (returns 1-5 chunks).
"""
from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import List, Optional

from app.observability.logger import get_logger
from app.models.responses import IngestaoResponse

logger = get_logger(__name__)

_MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB
_SUPPORTED_FORMATS = {".pdf", ".txt", ".docx"}
_SIMILARITY_THRESHOLD = 0.75
_MAX_CHUNKS = 5


class RAGEngine:
    """Document ingestion and semantic retrieval using ChromaDB."""

    def __init__(self, persist_directory: Optional[str] = None) -> None:
        self._persist_dir = persist_directory or os.environ.get(
            "CHROMA_PERSIST_DIR", "./data/chroma_db"
        )
        self._vectorstore = None
        self._embeddings = None
        self._initialized = False
        self._initialize()

    def _initialize(self) -> None:
        """Lazy initialization — only loads heavy deps when called."""
        try:
            import chromadb  # noqa: F401
            from langchain_openai import OpenAIEmbeddings
            from langchain_community.vectorstores import Chroma

            self._embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
            self._vectorstore = Chroma(
                collection_name="financial_docs",
                embedding_function=self._embeddings,
                persist_directory=self._persist_dir,
            )
            self._initialized = True
            logger.info("rag_engine_initialized",
                        persist_dir=self._persist_dir)
        except Exception as exc:
            logger.error("rag_engine_init_failed", error=str(exc))
            self._initialized = False

    def ingest(self, file_path: str, filename: str) -> IngestaoResponse:
        """Ingest a financial document into the vector store.

        Args:
            file_path: Absolute path to the uploaded file.
            filename: Original filename (used for format detection).

        Returns:
            IngestaoResponse with doc_id, chunks_indexed and status.
        """
        path = Path(file_path)
        suffix = Path(filename).suffix.lower()

        # Validate format
        if suffix not in _SUPPORTED_FORMATS:
            logger.warning("rag_ingest_invalid_format",
                           filename=filename, suffix=suffix)
            return IngestaoResponse(
                doc_id="",
                chunks_indexed=0,
                status="error",
                mensagem=f"Formato não suportado: '{suffix}'. Use PDF, TXT ou DOCX.",
            )

        # Validate size
        try:
            file_size = path.stat().st_size
        except OSError:
            file_size = 0

        if file_size > _MAX_FILE_SIZE_BYTES:
            size_mb = file_size / (1024 * 1024)
            logger.warning("rag_ingest_file_too_large",
                           filename=filename, size_mb=round(size_mb, 1))
            return IngestaoResponse(
                doc_id="",
                chunks_indexed=0,
                status="error",
                mensagem=f"Arquivo muito grande: {size_mb:.1f} MB (máximo 50 MB).",
            )

        if not self._initialized or self._vectorstore is None:
            return IngestaoResponse(
                doc_id="",
                chunks_indexed=0,
                status="error",
                mensagem="RAG Engine não inicializado. Verifique a configuração do ChromaDB.",
            )

        try:
            from langchain_community.document_loaders import (
                PyPDFLoader,
                TextLoader,
                Docx2txtLoader,
            )
            from langchain.text_splitter import RecursiveCharacterTextSplitter

            # Load document
            if suffix == ".pdf":
                loader = PyPDFLoader(str(path))
            elif suffix == ".txt":
                loader = TextLoader(str(path), encoding="utf-8")
            else:  # .docx
                loader = Docx2txtLoader(str(path))

            documents = loader.load()

            # Chunk
            splitter = RecursiveCharacterTextSplitter(
                chunk_size=1000,
                chunk_overlap=200,
            )
            chunks = splitter.split_documents(documents)

            # Add doc_id metadata
            doc_id = str(uuid.uuid4())
            for chunk in chunks:
                chunk.metadata["doc_id"] = doc_id
                chunk.metadata["source_filename"] = filename

            # Index
            self._vectorstore.add_documents(chunks)

            logger.info(
                "rag_ingest_success",
                doc_id=doc_id,
                filename=filename,
                chunks=len(chunks),
            )
            return IngestaoResponse(
                doc_id=doc_id,
                chunks_indexed=len(chunks),
                status="success",
                mensagem=f"Documento indexado com sucesso: {len(chunks)} chunks.",
            )

        except Exception as exc:
            logger.error("rag_ingest_error", filename=filename, error=str(exc))
            return IngestaoResponse(
                doc_id="",
                chunks_indexed=0,
                status="error",
                mensagem=f"Erro ao indexar documento: {str(exc)}",
            )

    def retrieve(self, query: str) -> List[str]:
        """Retrieve relevant document chunks for a query.

        Returns 1-5 chunks with similarity >= 0.75.
        Returns empty list if nothing passes the threshold.
        """
        if not self._initialized or self._vectorstore is None:
            logger.warning("rag_retrieve_not_initialized")
            return []

        try:
            results = self._vectorstore.similarity_search_with_score(
                query, k=_MAX_CHUNKS)

            # ChromaDB returns L2 distance; convert to cosine similarity approximation
            # For normalized embeddings: similarity ≈ 1 - (distance / 2)
            filtered = []
            max_score = 0.0

            for doc, distance in results:
                similarity = max(0.0, 1.0 - (distance / 2.0))
                max_score = max(max_score, similarity)
                if similarity >= _SIMILARITY_THRESHOLD:
                    filtered.append(doc.page_content)

            logger.info(
                "rag_retrieve_result",
                query_len=len(query),
                chunks_returned=len(filtered),
                max_similarity=round(max_score, 3),
                threshold=_SIMILARITY_THRESHOLD,
            )
            return filtered[:_MAX_CHUNKS]

        except Exception as exc:
            logger.error("rag_retrieve_error", error=str(exc))
            return []

    def health_check(self) -> bool:
        """Check if ChromaDB is accessible."""
        try:
            if not self._initialized or self._vectorstore is None:
                return False
            self._vectorstore.get()
            return True
        except Exception:
            return False


# Global instance — initialized eagerly to keep the app testable without relying on lifespan.
rag_engine: RAGEngine = RAGEngine()
