"""
OpenTelemetry tracer setup.

Reads configuration from environment variables:
- OTEL_SERVICE_NAME   : service name attached to every span (default: "agente-financeiro")
- OTEL_EXPORTER_OTLP_ENDPOINT : gRPC endpoint for the OTLP exporter
                                 (default: http://localhost:4317).
                                 If the variable is NOT set, a ConsoleSpanExporter
                                 is used as fallback so traces are visible locally.

Provides:
- get_tracer(name)         : returns a named tracer
- get_current_trace_id()   : returns the hex trace_id of the active span,
                              or a fresh UUID4 if no span is active.
"""

from __future__ import annotations

import os
import uuid
from typing import Any

try:
    from opentelemetry import trace
    from opentelemetry.sdk.resources import Resource, SERVICE_NAME
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

    _OTEL_AVAILABLE = True
except ImportError:  # pragma: no cover
    _OTEL_AVAILABLE = False

try:
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

    _OTLP_AVAILABLE = True
except ImportError:  # pragma: no cover
    _OTLP_AVAILABLE = False


def _build_provider() -> Any:
    """Instantiate and register a TracerProvider with the appropriate exporter."""
    service_name = os.environ.get("OTEL_SERVICE_NAME", "agente-financeiro")
    resource = Resource(attributes={SERVICE_NAME: service_name})
    provider = TracerProvider(resource=resource)

    otlp_endpoint = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "")

    if otlp_endpoint and _OTLP_AVAILABLE:
        exporter = OTLPSpanExporter(endpoint=otlp_endpoint)
    else:
        # Fallback: print spans to stdout — useful during local development
        exporter = ConsoleSpanExporter()

    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    return provider


if _OTEL_AVAILABLE:
    _provider = _build_provider()


def get_tracer(name: str) -> Any:
    """Return an OpenTelemetry tracer with the given instrumentation scope name.

    Args:
        name: Instrumentation scope / component name (e.g. "financial_api_tool").

    Returns:
        An OpenTelemetry ``Tracer`` instance, or a no-op object if the SDK is
        not installed.
    """
    if not _OTEL_AVAILABLE:  # pragma: no cover
        # Return a minimal no-op tracer so callers don't need try/except
        return _NoOpTracer()
    return trace.get_tracer(name)


def get_current_trace_id() -> str:
    """Return the trace_id of the currently active span as a 32-char hex string.

    If no span is active (or the SDK is unavailable), a new UUID4 is generated
    and returned instead so callers always receive a valid string identifier.

    Returns:
        Hex trace_id string (32 chars) or a UUID4 string.
    """
    if not _OTEL_AVAILABLE:  # pragma: no cover
        return str(uuid.uuid4())

    span = trace.get_current_span()
    span_context = span.get_span_context()

    if span_context is not None and span_context.is_valid:
        # Format as 32-char lowercase hex (standard W3C traceparent trace-id)
        return format(span_context.trace_id, "032x")

    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# No-op fallback (used when opentelemetry-sdk is not installed)
# ---------------------------------------------------------------------------

class _NoOpSpan:
    """Minimal context-manager span that does nothing."""

    def set_attribute(self, key: str, value: Any) -> None:  # noqa: ARG002
        pass

    def __enter__(self) -> "_NoOpSpan":
        return self

    def __exit__(self, *args: Any) -> None:
        pass


class _NoOpTracer:
    """Minimal tracer that returns _NoOpSpan instances."""

    def start_as_current_span(self, name: str, **kwargs: Any) -> _NoOpSpan:  # noqa: ARG002
        return _NoOpSpan()
