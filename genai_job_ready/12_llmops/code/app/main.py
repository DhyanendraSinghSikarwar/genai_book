"""HTTP service: uvicorn app.main:app"""
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field

from . import ledger, pipeline, telemetry, versioning
from .pii import redact

telemetry.tracer()  # create the provider before the first request
QUIET = ("/metrics", "/healthz", "/readyz")
# FastAPI 0.168 traces requests itself. Keep the request span; drop its extra spans, its own
# metrics and its error logs (validation errors contain what the user typed).
app = FastAPI(title="policy-assistant", telemetry={
    "operation_spans": False, "metrics": False, "logs": False,
    "exclude": lambda scope: scope.get("path") in QUIET})


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    tenant: str = "other"


class Feedback(BaseModel):
    request_id: str
    rating: Literal[-1, 1]  # thumbs down or up
    reason: str = Field(default="", max_length=500)


@app.post("/ask")
def ask(body: Ask, background: BackgroundTasks, x_user_id: str = Header(default="anonymous")):
    # In production take the user from a verified login token, never from a header the client sets.
    a = versioning.aliases()
    if a["kill_switch"]:
        telemetry.REQUESTS.labels("none", "killswitch").inc()
        return {"answer": pipeline.FALLBACK, "outcome": "killswitch"}
    route, release_id = versioning.route(x_user_id, a, pipeline.SALT)
    out = pipeline.run(body.question, x_user_id, body.tenant, release_id, route)
    if a["shadow"]:  # same input, new release, result only recorded. No tools with side effects here.
        background.add_task(pipeline.run, body.question, x_user_id, body.tenant, a["shadow"], "shadow")
    if out["outcome"] == "error":
        raise HTTPException(503, detail={"message": out["answer"], "request_id": out["request_id"]})
    return out


@app.post("/feedback")
def feedback(body: Feedback):
    release = ledger.add_feedback(body.request_id, body.rating, redact(body.reason))
    if release is None:
        raise HTTPException(404, "unknown request_id")
    telemetry.FEEDBACK.labels(release, "up" if body.rating > 0 else "down").inc()
    return {"ok": True}


@app.get("/healthz")
def healthz():
    """Liveness: the process runs. No outside calls, so a slow vendor cannot cause restarts."""
    return {"ok": True}


@app.get("/readyz")
def readyz():
    """Readiness: can this copy serve? The release must load and match its fingerprints."""
    try:
        a = versioning.aliases()
        for key in ("stable", "canary", "shadow"):
            if a[key]:
                versioning.load_release(a[key])
    except (versioning.ReleaseError, OSError, ValueError, KeyError) as e:
        raise HTTPException(503, str(e))
    return {"ready": True, **a}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
