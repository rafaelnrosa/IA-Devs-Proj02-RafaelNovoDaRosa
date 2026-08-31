"""
Structured logging via structlog with JSON output for production.

Provides:
- JSON-rendered logs with ISO 8601 timestamps and log level field
- trace_id injection via contextvars
- get_logger(), bind_trace_id(), clear_trace_id() helpers
"""

from __future__ import annotations

import logging
from typing import Any

try:
    import structlog
    import structlog.contextvars
    import structlog.processors
    import structlog.stdlib

    _STRUCTLOG_AVAILABLE = True
except ImportError:  # pragma: no cover
    _STRUCTLOG_AVAILABLE = False


def _configure_structlog() -> None:
    """Configure structlog with JSON renderer for production use."""
    structlog.configure(
        processors=[
            # Inject trace_id (and any other bound vars) from contextvars
            structlog.contextvars.merge_contextvars,
            # Add ISO 8601 timestamp as "timestamp" field
            structlog.processors.TimeStamper(fmt="iso"),
            # Add log level as "level" field
            structlog.stdlib.add_log_level,
            # Render as JSON
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.DEBUG),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


if _STRUCTLOG_AVAILABLE:
    _configure_structlog()


def get_logger(*args: Any, **kwargs: Any) -> Any:
    """Return a structlog logger bound to the given arguments.

    Usage::

        logger = get_logger()
        logger.info("event_name", key="value")

    Supports levels: DEBUG, INFO, WARNING, ERROR.
    """
    if not _STRUCTLOG_AVAILABLE:  # pragma: no cover
        # Fallback to stdlib logging so the application keeps running
        return logging.getLogger(*args)
    return structlog.get_logger(*args, **kwargs)


def bind_trace_id(trace_id: str) -> None:
    """Bind a trace_id into the current context so every subsequent log
    statement emitted in this async task / thread includes it automatically.

    Args:
        trace_id: The trace identifier (usually the job_id).
    """
    if not _STRUCTLOG_AVAILABLE:  # pragma: no cover
        return
    structlog.contextvars.bind_contextvars(trace_id=trace_id)


def clear_trace_id() -> None:
    """Clear all contextvars bindings (including trace_id) for the current
    async task / thread.  Call this at the end of a request lifecycle to
    avoid leaking context into subsequent tasks.
    """
    if not _STRUCTLOG_AVAILABLE:  # pragma: no cover
        return
    structlog.contextvars.clear_contextvars()
