"""Unit tests for RAGEngine — format validation, size, threshold."""
from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


def _make_engine_with_mock() -> tuple:
    """Return (engine, mock_vectorstore) with ChromaDB mocked."""
    with patch("app.tools.rag_engine.RAGEngine._initialize"):
        from app.tools.rag_engine import RAGEngine
        engine = RAGEngine(persist_directory="/tmp/test_chroma")
        engine._initialized = True
        engine._vectorstore = MagicMock()
        engine._embeddings = MagicMock()
    return engine, engine._vectorstore


def test_ingest_rejects_unsupported_format() -> None:
    engine, _ = _make_engine_with_mock()
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
        f.write(b"fake content")
        tmp_path = f.name

    result = engine.ingest(tmp_path, "documento.xlsx")
    assert result.status == "error"
    assert "Formato não suportado" in result.mensagem


def test_ingest_rejects_oversized_file() -> None:
    engine, _ = _make_engine_with_mock()

    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
        f.write(b"x" * (51 * 1024 * 1024))  # 51 MB
        tmp_path = f.name

    result = engine.ingest(tmp_path, "big.txt")
    assert result.status == "error"
    assert "grande" in result.mensagem.lower()

    Path(tmp_path).unlink(missing_ok=True)


def test_retrieve_filters_by_threshold() -> None:
    engine, mock_vs = _make_engine_with_mock()

    from unittest.mock import MagicMock
    doc_high = MagicMock()
    doc_high.page_content = "High similarity content"
    doc_low = MagicMock()
    doc_low.page_content = "Low similarity content"

    # ChromaDB returns (doc, distance) — distance 0.1 → similarity 0.95 ✓
    # distance 0.7 → similarity 0.65 ✗ (below 0.75)
    mock_vs.similarity_search_with_score.return_value = [
        (doc_high, 0.1),
        (doc_low, 0.7),
    ]

    results = engine.retrieve("query about finances")
    assert len(results) == 1
    assert results[0] == "High similarity content"


def test_retrieve_returns_empty_when_below_threshold() -> None:
    engine, mock_vs = _make_engine_with_mock()

    from unittest.mock import MagicMock
    doc = MagicMock()
    doc.page_content = "Low relevance"
    mock_vs.similarity_search_with_score.return_value = [
        (doc, 0.9)]  # similarity = 0.55

    results = engine.retrieve("unrelated query")
    assert results == []


def test_retrieve_returns_empty_on_empty_vectorstore() -> None:
    engine, mock_vs = _make_engine_with_mock()
    mock_vs.similarity_search_with_score.return_value = []

    results = engine.retrieve("any query")
    assert results == []
