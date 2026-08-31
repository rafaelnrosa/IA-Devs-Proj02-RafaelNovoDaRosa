"""
FinancialAPI_Tool — fetches market data from Yahoo Finance (primary) and
Alpha Vantage (fallback), with disk cache (24h TTL) and exponential retry.
"""
from __future__ import annotations

import os
import time
from datetime import date, datetime
from typing import Optional, Union

import diskcache
import requests
import yfinance as yf
from pydantic import BaseModel, Field, model_validator

from app.observability.logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Cache setup
# ---------------------------------------------------------------------------
_CACHE_DIR = os.environ.get("FINANCIAL_CACHE_DIR", "./data/financial_cache")
_cache = diskcache.Cache(_CACHE_DIR)
_CACHE_TTL_SECONDS = 86400  # 24 hours


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class FinancialAPIRequest(BaseModel):
    symbol: str = Field(..., pattern=r"^[A-Z0-9]{1,10}$")
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def validate_dates(self) -> "FinancialAPIRequest":
        today = date.today()
        if self.start_date > today:
            raise ValueError("start_date não pode ser no futuro")
        if self.start_date > self.end_date:
            raise ValueError("start_date deve ser anterior a end_date")
        if (self.end_date - self.start_date).days > 1825:
            raise ValueError(
                "Intervalo de datas não pode exceder 5 anos (1825 dias)")
        return self


class FinancialData(BaseModel):
    symbol: str
    close_price: float
    volume: int
    reference_date: str
    source: str  # "yahoo_finance" | "alpha_vantage" | "cache"


class ToolError(BaseModel):
    error_code: str
    mensagem: str
    retryable: bool = True
    fonte_api: Optional[str] = None


# ---------------------------------------------------------------------------
# Cache helpers
# ---------------------------------------------------------------------------

def get_cached(symbol: str) -> Optional[FinancialData]:
    """Return cached data if fresh (< 24h), else None."""
    key = f"financial:{symbol}"
    entry = _cache.get(key)
    if entry is None:
        return None
    age = time.time() - entry.get("cached_at", 0)
    if age > _CACHE_TTL_SECONDS:
        return None
    return FinancialData(**{k: v for k, v in entry.items() if k != "cached_at"})


def set_cached(symbol: str, data: FinancialData) -> None:
    """Store data in cache with current timestamp."""
    entry = data.model_dump()
    entry["cached_at"] = time.time()
    _cache.set(f"financial:{symbol}", entry)


def _mask_key(value: str) -> str:
    """Replace credential value with asterisks."""
    return "***" if value else ""


# ---------------------------------------------------------------------------
# Fetch from Yahoo Finance
# ---------------------------------------------------------------------------

def _fetch_yfinance(request: FinancialAPIRequest) -> Optional[FinancialData]:
    """Attempt to fetch data from Yahoo Finance with 10s timeout."""
    try:
        ticker = yf.Ticker(request.symbol)
        hist = ticker.history(
            start=request.start_date.isoformat(),
            end=request.end_date.isoformat(),
            timeout=10,
        )
        if hist.empty:
            logger.warning("yfinance_empty_response", symbol=request.symbol)
            return None
        last_row = hist.iloc[-1]
        data = FinancialData(
            symbol=request.symbol,
            close_price=float(last_row["Close"]),
            volume=int(last_row["Volume"]),
            reference_date=str(hist.index[-1].date()),
            source="yahoo_finance",
        )
        set_cached(request.symbol, data)
        logger.info("yfinance_success", symbol=request.symbol)
        return data
    except Exception as exc:
        logger.warning("yfinance_error", symbol=request.symbol, error=str(exc))
        return None


# ---------------------------------------------------------------------------
# Fetch from Alpha Vantage
# ---------------------------------------------------------------------------

def _fetch_alpha_vantage(request: FinancialAPIRequest) -> Optional[FinancialData]:
    """Attempt to fetch data from Alpha Vantage with masked credentials."""
    api_key = os.environ.get("ALPHA_VANTAGE_API_KEY", "")
    masked_key = _mask_key(api_key)

    if not api_key:
        logger.warning("alpha_vantage_no_key", masked_key=masked_key)
        return None

    url = "https://www.alphavantage.co/query"
    params = {
        "function": "TIME_SERIES_DAILY",
        "symbol": request.symbol,
        "outputsize": "compact",
        "apikey": api_key,
    }
    try:
        resp = requests.get(url, params=params, timeout=10)
        if resp.status_code >= 400:
            logger.error(
                "alpha_vantage_http_error",
                status=resp.status_code,
                fonte_api="alpha_vantage",
                error_class="client" if resp.status_code < 500 else "server",
                retryable=resp.status_code >= 500,
                masked_key=masked_key,
            )
            return None
        payload = resp.json()
        series = payload.get("Time Series (Daily)", {})
        if not series:
            logger.warning("alpha_vantage_empty_series", symbol=request.symbol)
            return None
        latest_date = sorted(series.keys())[-1]
        day = series[latest_date]
        data = FinancialData(
            symbol=request.symbol,
            close_price=float(day["4. close"]),
            volume=int(day["5. volume"]),
            reference_date=latest_date,
            source="alpha_vantage",
        )
        set_cached(request.symbol, data)
        logger.info("alpha_vantage_success", symbol=request.symbol)
        return data
    except Exception as exc:
        logger.error(
            "alpha_vantage_error",
            symbol=request.symbol,
            error=str(exc),
            masked_key=masked_key,
        )
        return None


# ---------------------------------------------------------------------------
# Main tool class
# ---------------------------------------------------------------------------

class FinancialAPITool:
    """Fetch financial market data with retry, fallback, and cache."""

    MAX_RETRIES = 3
    BACKOFF_INTERVALS = [1, 2, 4]  # seconds

    def fetch(self, request: FinancialAPIRequest) -> Union[FinancialData, ToolError]:
        """Fetch data: Yahoo Finance → Alpha Vantage → cache → error.

        Retries up to 3 times with exponential backoff before falling back.
        """
        last_error: Optional[str] = None

        for attempt in range(self.MAX_RETRIES + 1):
            if attempt > 0:
                sleep_time = self.BACKOFF_INTERVALS[min(attempt - 1, 2)]
                logger.info(
                    "financial_api_retry",
                    attempt=attempt,
                    sleep_seconds=sleep_time,
                    symbol=request.symbol,
                )
                time.sleep(sleep_time)

            # Try Yahoo Finance first
            result = _fetch_yfinance(request)
            if result:
                return result

            # Fallback to Alpha Vantage
            result = _fetch_alpha_vantage(request)
            if result:
                return result

            last_error = f"Tentativa {attempt + 1} falhou (yfinance + alpha_vantage)"
            logger.warning("financial_api_attempt_failed",
                           attempt=attempt + 1, symbol=request.symbol)

        # All retries exhausted — try cache
        cached = get_cached(request.symbol)
        if cached:
            cached.source = "cache"
            logger.info("financial_api_cache_fallback", symbol=request.symbol)
            return cached

        # Nothing available
        logger.error(
            "financial_api_all_failed",
            symbol=request.symbol,
            last_error=last_error,
        )
        return ToolError(
            error_code="FINANCIAL_API_UNAVAILABLE",
            mensagem=f"Dados indisponíveis para {request.symbol}: cache vazio e APIs falharam",
            retryable=False,
            fonte_api="all",
        )


# Singleton
financial_api_tool = FinancialAPITool()
