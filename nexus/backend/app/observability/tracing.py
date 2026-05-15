"""
NEXUS — OpenTelemetry Tracing Setup
Instruments FastAPI, SQLAlchemy, Redis, Celery, and HTTPX.
"""
from contextlib import contextmanager
from functools import wraps
from typing import Any, Callable

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.celery import CeleryInstrumentor
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.trace import Status, StatusCode

from app.config.settings import get_settings
from app.observability.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()

_tracer: trace.Tracer | None = None


def setup_tracing(app: Any = None) -> trace.Tracer:
    """Initialize OpenTelemetry tracing with OTLP exporter."""
    global _tracer

    resource = Resource.create({
        "service.name": settings.otel.service_name,
        "service.version": settings.otel.service_version,
        "deployment.environment": settings.environment,
    })

    provider = TracerProvider(resource=resource)

    if settings.otel.enabled:
        otlp_exporter = OTLPSpanExporter(
            endpoint=settings.otel.exporter_otlp_endpoint,
            insecure=True,
        )
        provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
    else:
        # Fallback to console for local dev
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))

    trace.set_tracer_provider(provider)
    _tracer = trace.get_tracer(settings.otel.service_name)

    # Auto-instrument libraries
    RedisInstrumentor().instrument()
    CeleryInstrumentor().instrument()
    HTTPXClientInstrumentor().instrument()

    if app is not None:
        FastAPIInstrumentor.instrument_app(app)

    logger.info("OpenTelemetry tracing configured", endpoint=settings.otel.exporter_otlp_endpoint)
    return _tracer


def get_tracer() -> trace.Tracer:
    if _tracer is None:
        return trace.get_tracer(settings.otel.service_name)
    return _tracer


@contextmanager
def start_span(
    name: str,
    attributes: dict[str, Any] | None = None,
    kind: trace.SpanKind = trace.SpanKind.INTERNAL,
):
    """Context manager for creating a trace span."""
    tracer = get_tracer()
    with tracer.start_as_current_span(name, kind=kind) as span:
        if attributes:
            for k, v in attributes.items():
                span.set_attribute(k, str(v))
        try:
            yield span
            span.set_status(Status(StatusCode.OK))
        except Exception as exc:
            span.set_status(Status(StatusCode.ERROR, str(exc)))
            span.record_exception(exc)
            raise


def trace_agent(agent_name: str):
    """Decorator to automatically wrap agent execution in a trace span."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            with start_span(
                f"agent.{agent_name}",
                attributes={
                    "agent.name": agent_name,
                    "agent.function": func.__name__,
                },
            ):
                return await func(*args, **kwargs)
        return wrapper
    return decorator


def trace_tool(tool_name: str):
    """Decorator to wrap tool calls in a trace span."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            with start_span(
                f"tool.{tool_name}",
                attributes={"tool.name": tool_name},
            ) as span:
                result = await func(*args, **kwargs)
                span.set_attribute("tool.success", "true")
                return result
        return wrapper
    return decorator
