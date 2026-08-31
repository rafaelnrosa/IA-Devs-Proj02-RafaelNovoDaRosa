"""
Prometheus metrics registry for the Financial Analysis Agent.

Registers:
- agent_node_duration_seconds  : Histogram measuring per-node execution latency
- agent_errors_total           : Counter tracking errors by node and error type
- agent_executions_total       : Counter tracking completed/failed/incomplete runs

Provides:
- track_node_metrics(node_name) : decorator that records latency and errors
- get_metrics_output()          : returns the current Prometheus metrics page as bytes
"""

from __future__ import annotations

import functools
import time
from collections.abc import Callable
from typing import Any, TypeVar

try:
    from prometheus_client import Counter, Histogram, generate_latest

    _PROMETHEUS_AVAILABLE = True
except ImportError:  # pragma: no cover
    _PROMETHEUS_AVAILABLE = False

# ---------------------------------------------------------------------------
# Metric definitions
# ---------------------------------------------------------------------------

if _PROMETHEUS_AVAILABLE:
    node_duration = Histogram(
        "agent_node_duration_seconds",
        "Execution latency per agent node in seconds",
        labelnames=["node_name"],
        buckets=[0.1, 0.5, 1.0, 2.5, 5.0, 10.0],
    )

    error_counter = Counter(
        "agent_errors_total",
        "Total number of errors per agent node and error type",
        labelnames=["node_name", "error_type"],
    )

    execution_counter = Counter(
        "agent_executions_total",
        "Total number of agent executions grouped by final status",
        labelnames=["status"],
    )
else:  # pragma: no cover
    # Stub objects so the rest of the module can be imported safely
    node_duration = None  # type: ignore[assignment]
    error_counter = None  # type: ignore[assignment]
    execution_counter = None  # type: ignore[assignment]

# ---------------------------------------------------------------------------
# Decorator
# ---------------------------------------------------------------------------

F = TypeVar("F", bound=Callable[..., Any])


def track_node_metrics(node_name: str) -> Callable[[F], F]:
    """Decorator that automatically records:
    - Execution latency via ``agent_node_duration_seconds``
    - Errors via ``agent_errors_total`` (label ``error_type`` is the exception
      class name)

    Usage::

        @track_node_metrics("analise")
        def node_analise(state: AgentState) -> AgentState:
            ...

    Args:
        node_name: Human-readable name of the LangGraph node.
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            start = time.perf_counter()
            try:
                result = func(*args, **kwargs)
                return result
            except Exception as exc:
                if _PROMETHEUS_AVAILABLE and error_counter is not None:
                    error_counter.labels(
                        node_name=node_name,
                        error_type=type(exc).__name__,
                    ).inc()
                raise
            finally:
                elapsed = time.perf_counter() - start
                if _PROMETHEUS_AVAILABLE and node_duration is not None:
                    node_duration.labels(node_name=node_name).observe(elapsed)

        return wrapper  # type: ignore[return-value]

    return decorator


# ---------------------------------------------------------------------------
# Metrics output
# ---------------------------------------------------------------------------


def get_metrics_output() -> bytes:
    """Return the current Prometheus metrics page as UTF-8-encoded bytes.

    This is intended to be served at ``GET /metrics``.

    Returns:
        Bytes containing the Prometheus text exposition format, or an empty
        ``b""`` if ``prometheus-client`` is not installed.
    """
    if not _PROMETHEUS_AVAILABLE:  # pragma: no cover
        return b""
    return generate_latest()
