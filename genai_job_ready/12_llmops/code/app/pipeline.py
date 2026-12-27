"""One request: route, retrieve, call the model, check the answer, record everything."""
import hashlib
import json
import os
import time
import uuid

from opentelemetry.trace import SpanKind, Status, StatusCode

from . import ledger, llm, telemetry, versioning
from .corpus import DOCS
from .logs import get_logger
from .pii import redact
from .retrieval import Index

log = get_logger()
INDEX = Index(DOCS)
# Example prices in USD per million tokens (input, output). Put your vendor's real, dated prices here.
PRICES = {"default": (2.0, 10.0)}
TENANTS = {"hr", "sales", "engineering"}
FALLBACK = "The assistant is unavailable. Please use the policy portal."
SALT = os.getenv("USER_HASH_SALT", "change-me")


def user_hash(user_id):
    return hashlib.sha256(f"{SALT}:{user_id}".encode()).hexdigest()[:16]


def cost(model, input_tokens, output_tokens):
    pin, pout = PRICES.get(model, PRICES["default"])
    return (input_tokens * pin + output_tokens * pout) / 1e6


def run(question, user_id, tenant, release_id, route="stable"):
    tr = telemetry.tracer()
    release = versioning.load_release(release_id)
    tenant = tenant if tenant in TENANTS else "other"
    request_id, started = str(uuid.uuid4()), time.perf_counter()
    with tr.start_as_current_span("ask") as root:
        trace_id = f"{root.get_span_context().trace_id:032x}"
        root.set_attributes({"app.release": release_id, "app.route": route, "app.tenant": tenant,
                             "app.request_id": request_id, "user.hash": user_hash(user_id),
                             "app.index.version": release["index"]["version"]})
        top_k = release["index"]["top_k"]
        with tr.start_as_current_span("retrieval", kind=SpanKind.INTERNAL) as span:  # our own retriever
            hits = INDEX.search(question, top_k)
            span.set_attributes({"gen_ai.operation.name": "retrieval", "gen_ai.data_source.id": "policy-docs",
                                 "gen_ai.retrieval.top_k": top_k,
                                 "gen_ai.retrieval.documents": json.dumps(
                                     [{"id": d, "score": s} for d, s in hits])})
        context = [(d, DOCS[d]) for d, _ in hits]
        prompt = release["prompt"]
        system = versioning.load_prompt(prompt["name"], prompt["version"])
        model = release["model"]
        result, outcome = None, "error"
        with tr.start_as_current_span(f"chat {model}", kind=SpanKind.CLIENT) as span:
            span.set_attributes({"gen_ai.operation.name": "chat", "gen_ai.provider.name": release["provider"],
                                 "gen_ai.request.model": model, "gen_ai.prompt.name": prompt["name"],
                                 "gen_ai.prompt.version": prompt["version"],
                                 "gen_ai.request.max_tokens": release["params"].get("max_tokens", 120)})
            t0 = time.perf_counter()
            try:
                result = llm.generate(system, question, context, release)
            except llm.ProviderError as e:
                span.set_attribute("error.type", str(e))
                span.set_status(Status(StatusCode.ERROR, str(e)))
                log.error("model_call_failed", extra={"fields": {"release": release_id, "error": str(e)}})
            finally:
                telemetry.LLM_SECONDS.labels(model, release_id).observe(time.perf_counter() - t0)
            if result:
                span.set_attributes({"gen_ai.response.model": result.model,
                                     "gen_ai.response.finish_reasons": [result.finish_reason],
                                     "gen_ai.usage.input_tokens": result.input_tokens,
                                     "gen_ai.usage.output_tokens": result.output_tokens})
                telemetry.set_content(span, system, question, result.text)
        answer, sources, usd = FALLBACK, [], 0.0
        if result:
            answer, sources = result.text, [d for d, _ in hits if f"[{d}]" in result.text]
            refused = result.text.lower().startswith("i do not know")
            outcome = "refused" if refused else "answered" if sources else "uncited"
            usd = cost(model, result.input_tokens, result.output_tokens)
            telemetry.INPUT_TOKENS.labels(model, release_id).inc(result.input_tokens)
            telemetry.OUTPUT_TOKENS.labels(model, release_id).inc(result.output_tokens)
            telemetry.COST.labels(release_id, tenant).inc(usd)  # shadow calls cost money too
        root.set_attributes({"app.outcome": outcome, "app.cost_usd": usd})
        if outcome == "error":
            root.set_status(Status(StatusCode.ERROR, "model call failed"))
        seconds = time.perf_counter() - started
        ledger.record(request_id=request_id, trace_id=trace_id, route=route, release=release_id, tenant=tenant,
                      user_hash=user_hash(user_id), model=model,
                      input_tokens=result.input_tokens if result else 0,
                      output_tokens=result.output_tokens if result else 0, cost_usd=usd,
                      latency_ms=seconds * 1000, outcome=outcome,
                      question=redact(question), answer=redact(answer))
        if route != "shadow":
            telemetry.REQUESTS.labels(release_id, outcome).inc()
            telemetry.REQUEST_SECONDS.labels(release_id).observe(seconds)
        # Metadata only: the (masked) text is in the ledger, which has tighter access than logs.
        log.info("request_done", extra={"fields": {"request_id": request_id, "release": release_id,
                 "route": route, "outcome": outcome, "ms": round(seconds * 1000, 1)}})
    return {"request_id": request_id, "trace_id": trace_id, "answer": answer, "sources": sources,
            "release": release_id, "outcome": outcome}
