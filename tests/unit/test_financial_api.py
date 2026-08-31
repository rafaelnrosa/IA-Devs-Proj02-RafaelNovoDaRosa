"""Unit tests for FinancialAPI_Tool — validation, cache, retry."""
from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError

from app.tools.financial_api import (
    FinancialAPIRequest,
    FinancialData,
    FinancialAPITool,
    ToolError,
    get_cached,
    set_cached,
)


# ---------------------------------------------------------------------------
# Pydantic validation
# ---------------------------------------------------------------------------

def test_valid_request() -> None:
    req = FinancialAPIRequest(
        symbol="AAPL",
        start_date=date(2024, 1, 1),
        end_date=date(2024, 6, 30),
    )
    assert req.symbol == "AAPL"


def test_invalid_symbol_special_chars() -> None:
    with pytest.raises(ValidationError):
        FinancialAPIRequest(
            symbol="AAPL!",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 6, 30),
        )


def test_invalid_symbol_too_long() -> None:
    with pytest.raises(ValidationError):
        FinancialAPIRequest(
            symbol="TOOLONGNAME",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 6, 30),
        )


def test_future_start_date() -> None:
    future = date.today() + timedelta(days=10)
    with pytest.raises(ValidationError):
        FinancialAPIRequest(
            symbol="AAPL",
            start_date=future,
            end_date=future + timedelta(days=30),
        )


def test_start_after_end() -> None:
    with pytest.raises(ValidationError):
        FinancialAPIRequest(
            symbol="AAPL",
            start_date=date(2024, 6, 30),
            end_date=date(2024, 1, 1),
        )


def test_interval_exceeds_5_years() -> None:
    with pytest.raises(ValidationError):
        FinancialAPIRequest(
            symbol="AAPL",
            start_date=date(2019, 1, 1),
            end_date=date(2024, 12, 31),
        )


# ---------------------------------------------------------------------------
# Cache TTL
# ---------------------------------------------------------------------------

def test_cache_miss_returns_none() -> None:
    result = get_cached("NONEXISTENT_SYMBOL_XYZ")
    assert result is None


def test_cache_hit_returns_data() -> None:
    data = FinancialData(
        symbol="TEST",
        close_price=100.0,
        volume=1000,
        reference_date="2024-01-01",
        source="yahoo_finance",
    )
    set_cached("TEST", data)
    cached = get_cached("TEST")
    assert cached is not None
    assert cached.symbol == "TEST"
    assert cached.close_price == 100.0


# ---------------------------------------------------------------------------
# Tool with mocked APIs
# ---------------------------------------------------------------------------

def test_fetch_returns_tool_error_when_all_fail() -> None:
    tool = FinancialAPITool()
    tool.MAX_RETRIES = 0  # skip retries for speed

    req = FinancialAPIRequest(
        symbol="FAKE",
        start_date=date(2024, 1, 1),
        end_date=date(2024, 6, 30),
    )

    with patch("app.tools.financial_api._fetch_yfinance", return_value=None), \
            patch("app.tools.financial_api._fetch_alpha_vantage", return_value=None), \
            patch("app.tools.financial_api.get_cached", return_value=None):
        result = tool.fetch(req)

    assert isinstance(result, ToolError)
    assert result.error_code == "FINANCIAL_API_UNAVAILABLE"
    assert result.retryable is False


def test_fetch_returns_cached_on_api_failure() -> None:
    tool = FinancialAPITool()
    tool.MAX_RETRIES = 0

    req = FinancialAPIRequest(
        symbol="CACHEDX",
        start_date=date(2024, 1, 1),
        end_date=date(2024, 6, 30),
    )
    cached_data = FinancialData(
        symbol="CACHEDX",
        close_price=50.0,
        volume=500,
        reference_date="2024-01-01",
        source="cache",
    )

    with patch("app.tools.financial_api._fetch_yfinance", return_value=None), \
            patch("app.tools.financial_api._fetch_alpha_vantage", return_value=None), \
            patch("app.tools.financial_api.get_cached", return_value=cached_data):
        result = tool.fetch(req)

    assert isinstance(result, FinancialData)
    assert result.source == "cache"
