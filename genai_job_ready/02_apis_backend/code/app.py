"""The service. Run:  LLM_PROVIDERS=local uvicorn app:app   (or fake, or claude,openai)"""
import asyncio
import logging
import os
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, ConfigDict, Field

import providers
from core import BadRequest, LLMError, RateLimited, Request, cost_usd
from extract import ExtractionFailed, extract
from resilience import Router, TokenBucket
from store import Idempotency

log = logging.getLogger("service")


class ExtractIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=8000)


def error(status, detail, retry_after=None):
    headers = {"Retry-After": str(max(1, round(retry_after)))} if retry_after else None
    return HTTPException(status, detail, headers=headers)


def create_app(router=None, *, keys=None, rate=1.0, burst=5, slots=4, max_waiting=8,
               budget_s=60.0, store=None):
    app = FastAPI()
    app.state.router = router
    # The lease must outlive the longest request, or a duplicate can take over a running one.
    app.state.store = store or Idempotency(os.getenv("IDEM_DB", ":memory:"), lease_s=budget_s + 60)
    app.state.spend = {}                       # client -> USD, known prices only
    # Keys come from the environment or a secret manager. No built-in default: with no
    # APP_KEYS every request is refused. Format: key1:client1,key2:client2
    if keys is None:
        keys = dict(p.split(":", 1) for p in os.getenv("APP_KEYS", "").split(",") if p)
    buckets, limit = {}, asyncio.Semaphore(slots)
    waiting = 0

    def get_router():
        if app.state.router is None:           # built on first use, so imports stay cheap
            app.state.router = Router(providers.build(), per_try_s=budget_s)
        return app.state.router

    def client(x_api_key: str = Header("")):
        if x_api_key not in keys:
            raise error(401, "unknown API key")
        return keys[x_api_key]

    async def limited(who: str = Depends(client)):
        # async, so it runs on the event loop and the bucket needs no lock
        wait = buckets.setdefault(who, TokenBucket(rate, burst)).try_acquire()
        if wait:
            raise error(429, "rate limit", wait)
        return who

    def refuse_if_full():
        if limit.locked() and waiting >= max_waiting:
            raise error(503, "server busy", 2)

    @asynccontextmanager
    async def slot():
        """Bounded concurrency with a bounded queue. Refuse early instead of piling up."""
        nonlocal waiting
        refuse_if_full()
        waiting += 1
        try:
            await limit.acquire()
        finally:
            waiting -= 1
        try:
            yield
        finally:
            limit.release()

    async def room_in_queue():
        refuse_if_full()     # a stream must be refused before the 200 status is sent

    def add_spend(who, usd):
        if usd is not None:
            app.state.spend[who] = app.state.spend.get(who, 0.0) + usd

    @app.post("/extract")
    async def post_extract(body: ExtractIn, who: str = Depends(limited),
                           idempotency_key: str | None = Header(None, max_length=100)):
        request_id, started = str(uuid.uuid4()), time.monotonic()
        # SQLite calls here are sync but tiny. With Postgres or Redis, use an async client.
        idem, key = app.state.store, idempotency_key
        if key:
            state, saved = idem.begin(who, key, body.model_dump_json())
            if state == "mismatch":
                raise error(422, "this Idempotency-Key was used with a different body")
            if state == "busy":
                raise error(409, "the first request with this key is still running", 2)
            if state == "done":
                return JSONResponse(saved["body"], saved["status"], {"Idempotent-Replay": "true"})
        saved = False
        try:
            try:
                async with asyncio.timeout(budget_s):       # total budget, queueing included
                    deadline = time.monotonic() + budget_s
                    async with slot():
                        result = await extract(get_router(), body.text, deadline=deadline)
                status = 200
                add_spend(who, result["cost_usd"])
            except ExtractionFailed as e:                    # a final answer: store it too
                add_spend(who, e.cost_usd)                   # failed attempts are billed too
                result, status = {"error": "could not extract", "reason": e.reason}, 422
            except RateLimited as e:
                raise error(429, "provider rate limit", e.retry_after or 5)
            except BadRequest:
                log.exception("bad request to provider id=%s", request_id)
                raise error(500, "internal error")
            except (LLMError, TimeoutError) as e:
                log.warning("provider failure id=%s type=%s", request_id, type(e).__name__)
                raise error(503, "model unavailable", 5)
            if key:
                idem.finish(who, key, {"status": status, "body": result})
                saved = True
            # Log ids, sizes and timings. Never the receipt text or any key.
            log.info("extract id=%s client=%s status=%s ms=%d chars=%d", request_id, who, status,
                     (time.monotonic() - started) * 1000, len(body.text))
            return JSONResponse(result, status, {"X-Request-Id": request_id})
        finally:
            if key and not saved:
                idem.abandon(who, key)      # failures and cancellations may be retried

    @app.post("/stream", response_class=EventSourceResponse, dependencies=[Depends(room_in_queue)])
    async def post_stream(body: ExtractIn, who: str = Depends(limited)):
        request = Request([{"role": "user", "content": body.text}], system="Answer briefly.")
        try:
            async with asyncio.timeout(budget_s):            # total budget, queueing included
                async with slot():
                    async for item in get_router().stream(request):
                        if isinstance(item, str):
                            yield ServerSentEvent(event="token", data={"text": item})
                        else:
                            add_spend(who, cost_usd(item.model, item.usage))
                            yield ServerSentEvent(event="done", data={
                                "stop": item.stop, "usage": item.usage.__dict__})
        except (LLMError, TimeoutError, HTTPException) as e:
            # The status is already 200, so errors must travel inside the stream.
            yield ServerSentEvent(event="error", data={"type": type(e).__name__})

    @app.get("/health")
    async def health():
        return {"status": "up"}                       # process only: no database, no model

    @app.get("/ready")
    async def ready():
        r = app.state.router
        if r is None:
            return {"status": "ready"}
        up = r.available()
        if not up:
            return JSONResponse({"status": "no provider"}, 503)
        return {"status": "ready" if len(up) == len(r.providers) else "degraded", "providers": up}

    return app


app = create_app(budget_s=float(os.getenv("BUDGET_S", "60")))
