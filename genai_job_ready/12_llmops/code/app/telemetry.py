"""OpenTelemetry setup, GenAI attribute names, and Prometheus metrics.

Attribute names follow open-telemetry/semantic-conventions-genai v0.1.0 (status: Development).
"""
import json
import os

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import Counter, Histogram

from .pii import redact


def setup_tracing(service="policy-assistant", exporter=None):
    """Spans go to OTEL_EXPORTER_OTLP_(TRACES_)ENDPOINT if set. The app knows nothing about the backend."""
    provider = TracerProvider(resource=Resource.create({
        "service.name": service,
        "service.version": os.getenv("GIT_SHA", "dev"),
        "deployment.environment.name": os.getenv("APP_ENV", "local"),
    }))
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT") or os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
    if exporter is None and endpoint:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        exporter = OTLPSpanExporter()  # reads the endpoint from the environment
    if exporter is not None:
        provider.add_span_processor(BatchSpanProcessor(exporter))  # never blocks the request
    return provider


def capture_content():
    value = os.getenv("OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT", "NO_CONTENT").upper()
    return value in ("SPAN_ONLY", "SPAN_AND_EVENT")


def set_content(span, system, user, answer):
    """Prompts and answers are personal data: off by default, masked when on."""
    if not capture_content():
        return
    def msg(role, text):
        return {"role": role, "parts": [{"type": "text", "content": redact(text)}]}
    span.set_attribute("gen_ai.system_instructions",
                       json.dumps([{"type": "text", "content": redact(system)}]))
    span.set_attribute("gen_ai.input.messages", json.dumps([msg("user", user)]))
    span.set_attribute("gen_ai.output.messages", json.dumps([msg("assistant", answer)]))


DURATION_BUCKETS = (0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60)
# Label values must come from a small fixed set. Never label by user or request id.
REQUESTS = Counter("app_requests", "User requests", ["release", "outcome"])
REQUEST_SECONDS = Histogram("app_request_duration_seconds", "End to end", ["release"],
                            buckets=DURATION_BUCKETS)
LLM_SECONDS = Histogram("gen_ai_client_inference_duration_seconds", "Model call",
                        ["model", "release"], buckets=DURATION_BUCKETS)
INPUT_TOKENS = Counter("gen_ai_client_inference_usage_input_tokens", "Input tokens", ["model", "release"])
OUTPUT_TOKENS = Counter("gen_ai_client_inference_usage_output_tokens", "Output tokens", ["model", "release"])
COST = Counter("app_cost_usd", "Spend in US dollars", ["release", "tenant"])
FEEDBACK = Counter("app_feedback", "Thumbs from users", ["release", "rating"])

tracer_provider = None


def tracer():
    global tracer_provider
    if tracer_provider is None:
        tracer_provider = setup_tracing()
        trace.set_tracer_provider(tracer_provider)
    return tracer_provider.get_tracer("policy-assistant")
