"""A local stand-in for the Claude, OpenAI and Gemini HTTP APIs, so the real SDKs can run offline.

The response shapes were written from the documentation and the SDK types. Passing tests show that
our adapters send and read those shapes, NOT that the real services behave this way.
Set `app.state.script` to a list of status codes to inject failures (200 means succeed).
"""
import json

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse

GOOD = json.dumps({"company": "Green Cafe", "date": "2026-03-14", "total": 12.5})


def make_vendor():
    app = FastAPI()
    app.state.script, app.state.seen, app.state.batch = [], [], []

    def failure():
        status = app.state.script.pop(0) if app.state.script else 200
        if status == 200:
            return None
        kind = {429: "rate_limit_error", 529: "overloaded_error", 400: "invalid_request_error"}
        return JSONResponse({"type": "error", "error": {"type": kind.get(status, "api_error"),
                             "message": "injected", "code": status}}, status,
                            {"retry-after": "0"} if status == 429 else None)

    def claude_message(body):
        content, stop = [{"type": "text", "text": GOOD}], "end_turn"
        answered = any(isinstance(m["content"], list) and m["content"]
                       and m["content"][0].get("type") == "tool_result" for m in body["messages"])
        if body.get("tools") and not answered:
            content, stop = [{"type": "tool_use", "id": "toolu_1", "name": body["tools"][0]["name"],
                              "input": {"order_id": "A-1"}}], "tool_use"
        return {"id": "msg_1", "type": "message", "role": "assistant", "model": body["model"],
                "content": content, "stop_reason": stop, "stop_sequence": None,
                "usage": {"input_tokens": 100, "output_tokens": 20,
                          "cache_read_input_tokens": 400, "cache_creation_input_tokens": 0}}

    @app.post("/v1/messages")
    async def messages(request: Request):
        body = await request.json()
        app.state.seen.append(("claude", body))
        if bad := failure():
            return bad
        msg = claude_message(body)
        if not body.get("stream"):
            return msg

        def events():
            def sse(data):
                return f"event: {data['type']}\ndata: {json.dumps(data)}\n\n"
            start = {**msg, "content": [], "stop_reason": None}
            yield sse({"type": "message_start", "message": start})
            yield sse({"type": "content_block_start", "index": 0,
                       "content_block": {"type": "text", "text": ""}})
            yield sse({"type": "ping"})
            for piece in ("Hello ", "world"):
                yield sse({"type": "content_block_delta", "index": 0,
                           "delta": {"type": "text_delta", "text": piece}})
            if body["messages"][0]["content"] == "break":
                yield sse({"type": "error", "error": {"type": "overloaded_error", "message": "x"}})
                return
            yield sse({"type": "content_block_stop", "index": 0})
            yield sse({"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None},
                       "usage": {"output_tokens": 2}})
            yield sse({"type": "message_stop"})
        return StreamingResponse(events(), media_type="text/event-stream")

    def batch_object(status, request):
        url = str(request.base_url) + "v1/messages/batches/msgbatch_1/results"
        return {"id": "msgbatch_1", "type": "message_batch", "processing_status": status,
                "request_counts": {"processing": 0, "succeeded": len(app.state.batch), "errored": 0,
                                   "canceled": 0, "expired": 0},
                "created_at": "2026-12-26T00:00:00Z", "expires_at": "2026-12-27T00:00:00Z",
                "ended_at": None, "archived_at": None, "cancel_initiated_at": None,
                "results_url": url if status == "ended" else None}

    @app.post("/v1/messages/batches")
    async def create_batch(request: Request):
        app.state.batch = (await request.json())["requests"]
        return batch_object("in_progress", request)

    @app.get("/v1/messages/batches/{batch_id}")
    async def get_batch(batch_id: str, request: Request):
        return batch_object("ended", request)

    @app.get("/v1/messages/batches/{batch_id}/results")
    async def results(batch_id: str):
        lines = []
        for i, item in enumerate(reversed(app.state.batch)):       # results come in any order
            result = ({"type": "errored", "error": {"type": "error", "error": {
                "type": "api_error", "message": "x"}}} if i == 0 else
                {"type": "succeeded", "message": claude_message(item["params"])})
            lines.append(json.dumps({"custom_id": item["custom_id"], "result": result}))
        return PlainTextResponse("\n".join(lines), media_type="application/x-jsonl")

    @app.post("/openai/responses")
    async def responses(request: Request):
        body = await request.json()
        app.state.seen.append(("openai", body))
        if bad := failure():
            return bad
        done = any(i.get("type") == "function_call_output" for i in body["input"])
        output = ([{"type": "function_call", "id": "fc_1", "call_id": "call_1", "status": "completed",
                    "name": "order_status", "arguments": '{"order_id": "A-1"}'}]
                  if body.get("tools") and not done else
                  [{"type": "message", "id": "m1", "role": "assistant", "status": "completed",
                    "content": [{"type": "output_text", "text": GOOD, "annotations": []}]}])
        return {"id": "resp_1", "object": "response", "created_at": 0, "model": body["model"],
                "status": "completed", "output": output, "parallel_tool_calls": True,
                "tool_choice": "auto", "tools": [],
                "usage": {"input_tokens": 500, "output_tokens": 20, "total_tokens": 520,
                          "input_tokens_details": {"cached_tokens": 400, "cache_write_tokens": 0},
                          "output_tokens_details": {"reasoning_tokens": 0}}}

    @app.post("/v1/models/{name}")          # google-genai 3.x calls the v1 path
    async def gemini(name: str, request: Request):
        body = await request.json()
        app.state.seen.append(("gemini", body))
        if bad := failure():
            return bad
        done = any("functionResponse" in p for c in body["contents"] for p in c["parts"])
        part = ({"functionCall": {"name": "order_status", "args": {"order_id": "A-1"}}}
                if body.get("tools") and not done else {"text": GOOD})
        return {"candidates": [{"content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 20}}

    @app.post("/openai/chat/completions")
    async def chat(request: Request):
        body = await request.json()
        app.state.seen.append(("openai-chat", body))
        if bad := failure():
            return bad
        message = {"role": "assistant", "content": GOOD}
        if body.get("tools"):
            message = {"role": "assistant", "content": None, "tool_calls": [{
                "id": "call_1", "type": "function",
                "function": {"name": body["tools"][0]["function"]["name"], "arguments": GOOD}}]}
        return {"id": "c1", "object": "chat.completion", "created": 0, "model": body["model"],
                "choices": [{"index": 0, "message": message,
                             "finish_reason": "tool_calls" if body.get("tools") else "stop"}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}}

    return app
