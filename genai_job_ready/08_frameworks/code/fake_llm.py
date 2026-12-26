"""A small model server that every example talks to.

It speaks two wire formats on localhost:
  OpenAI Chat Completions   POST /v1/chat/completions
  Anthropic Messages        POST /v1/messages

Modes (environment variable LLM_MODE):
  fake  (default) a few fixed rules. No model. Same output every time.
  local           Qwen2.5-1.5B-Instruct on CPU, a real but small model.

The fake is not intelligent. It exists so that you can see what each framework
sends, how it runs tools, and how it pauses, without a key or a bill.
"""
import json
import os
import re
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODEL_NAME = "shop-model"
LOG: list[dict] = []          # one entry per model request
_LOCK = threading.Lock()
_LOCAL = None


# ---------- the decision: fixed rules ----------
def _base(name: str) -> str:
    """mcp__shop__get_order or Shop-get_order -> get_order (SDKs add prefixes)."""
    return name if name.startswith("transfer_to_") else name.split("__")[-1].split("-")[-1]


def rule_based(messages: list[dict], tools: list[dict]) -> dict:
    """messages: [{role, content, tool_calls:[{name,args}], name}], returns the same shape."""
    names = {_base(t["name"]): t["name"] for t in tools}
    results = {_base(m["name"]): m["content"] for m in messages if m["role"] == "tool"}
    text = " ".join(m["content"] for m in messages if m["role"] == "user")
    found = re.search(r"A-\d{4}", text)
    order_id = found.group() if found else None
    context = re.search(r"Context:\s*(.+)", text)
    if context and not names:                      # a retrieval prompt: quote the context
        return {"content": "From the policy: " + context.group(1).strip(), "tool_calls": []}

    def call(tool, **args):
        return {"content": "", "tool_calls": [{"name": names[tool], "args": args}]}

    handoff = [n for n in names if n.startswith("transfer_to_")]     # multi-agent handoff
    if handoff and not any(n.startswith("transfer_to_") for n in results):
        return call(handoff[0])
    if order_id and "get_order" in names and "get_order" not in results:
        return call("get_order", order_id=order_id)
    order = results.get("get_order", "")
    if ("refund" in text.lower() and "damaged" in order and "refund_order" in names
            and "refund_order" not in results):
        total = re.search(r'"total\\?":\s*([\d.]+)', order)
        return call("refund_order", order_id=order_id, amount=float(total.group(1)))
    if "search_policy" in names and not results:
        return call("search_policy", question=text)
    if "refund_order" in results:
        said = results["refund_order"]
        done = "refunded" in said
        answer = (f"Your refund for {order_id} is done." if done
                  else f"I could not refund {order_id}: {said[:120]}")
    elif results:
        answer = "Here is what I found: " + list(results.values())[-1][:200]
    else:
        answer = "Hello. Tell me your order id."
    return {"content": answer, "tool_calls": []}


# ---------- the decision: a real small model ----------
def local_model(messages: list[dict], tools: list[dict]) -> dict:
    global _LOCAL
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    with _LOCK:
        if _LOCAL is None:
            name = os.environ.get("LLM_LOCAL_MODEL", "Qwen/Qwen2.5-1.5B-Instruct")
            torch.set_num_threads(int(os.environ.get("LLM_THREADS", "4")))
            _LOCAL = (AutoTokenizer.from_pretrained(name),
                      AutoModelForCausalLM.from_pretrained(name, dtype=os.environ.get("LLM_DTYPE", "auto")))
        tok, model = _LOCAL
        chat = []
        for m in messages:
            item = {"role": m["role"], "content": m["content"]}
            if m.get("tool_calls"):
                item["tool_calls"] = [{"type": "function", "function": {
                    "name": c["name"], "arguments": c["args"]}} for c in m["tool_calls"]]
            chat.append(item)
        specs = [{"type": "function", "function": t} for t in tools] or None
        ids = tok.apply_chat_template(chat, tools=specs, add_generation_prompt=True,
                                      return_tensors="pt", return_dict=True)
        out = model.generate(**ids, max_new_tokens=160, do_sample=False,
                             pad_token_id=tok.eos_token_id)
        text = tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
    calls = []
    for raw in re.findall(r"<tool_call>\s*(.*?)\s*</tool_call>", text, re.S):
        try:
            data = json.loads(raw)
            calls.append({"name": data["name"], "args": data.get("arguments") or {}})
        except (json.JSONDecodeError, KeyError, TypeError):
            pass                  # unreadable call: fall through and keep the text
    return {"content": "" if calls else text.strip(), "tool_calls": calls}


def decide(messages, tools):
    mode = os.environ.get("LLM_MODE", "fake")
    reply = (local_model if mode == "local" else rule_based)(messages, tools)
    for c in reply["tool_calls"]:
        c["id"] = "call_" + uuid.uuid4().hex[:12]
    return reply


# ---------- translate the two wire formats ----------
def _text(content) -> str:
    if isinstance(content, str) or content is None:
        return content or ""
    return " ".join(b.get("text", "") for b in content if isinstance(b, dict))


def from_openai(body):
    msgs, ids = [], {}
    for m in body["messages"]:
        calls = []
        for c in m.get("tool_calls") or []:
            ids[c["id"]] = c["function"]["name"]
            calls.append({"name": c["function"]["name"],
                          "args": json.loads(c["function"]["arguments"] or "{}")})
        role = "system" if m["role"] == "developer" else m["role"]
        msgs.append({"role": role, "content": _text(m.get("content")), "tool_calls": calls,
                     "name": ids.get(m.get("tool_call_id"), "")})
    tools = [t["function"] for t in body.get("tools") or []]
    return msgs, tools


def from_anthropic(body):
    msgs, ids = [], {}
    if body.get("system"):
        msgs.append({"role": "system", "content": _text(body["system"]), "tool_calls": [], "name": ""})
    for m in body["messages"]:
        blocks = m["content"] if isinstance(m["content"], list) else [
            {"type": "text", "text": m["content"]}]
        calls, texts = [], []
        for b in blocks:
            if b["type"] == "tool_use":
                ids[b["id"]] = b["name"]
                calls.append({"name": b["name"], "args": b["input"]})
            elif b["type"] == "tool_result":
                msgs.append({"role": "tool", "content": _text(b.get("content")),
                             "tool_calls": [], "name": ids.get(b["tool_use_id"], "")})
            elif b["type"] == "text":
                texts.append(b["text"])
        if texts or calls:
            msgs.append({"role": m["role"], "content": " ".join(texts),
                         "tool_calls": calls, "name": ""})
    tools = [{"name": t["name"], "description": t.get("description", ""),
              "parameters": t.get("input_schema", {})}
             for t in body.get("tools") or [] if "input_schema" in t]
    return msgs, tools


def openai_reply(reply):
    msg = {"role": "assistant", "content": reply["content"] or None}
    if reply["tool_calls"]:
        msg["tool_calls"] = [{"id": c["id"], "type": "function", "function": {
            "name": c["name"], "arguments": json.dumps(c["args"])}} for c in reply["tool_calls"]]
    finish = "tool_calls" if reply["tool_calls"] else "stop"
    return msg, finish


def anthropic_reply(reply):
    blocks = [{"type": "text", "text": reply["content"]}] if reply["content"] else []
    blocks += [{"type": "tool_use", "id": c["id"], "name": c["name"], "input": c["args"]}
               for c in reply["tool_calls"]]
    return blocks, "tool_use" if reply["tool_calls"] else "end_turn"


# ---------- HTTP ----------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, obj, status=200):
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _sse(self, events):
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("connection", "close")
        self.end_headers()
        for name, data in events:
            line = f"data: {data if isinstance(data, str) else json.dumps(data)}\n\n"
            self.wfile.write(((f"event: {name}\n" if name else "") + line).encode())
        self.wfile.flush()
        self.close_connection = True

    def do_HEAD(self):
        self._json({})

    def do_GET(self):
        self._json({"object": "list", "data": [{"id": MODEL_NAME, "object": "model"}]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        path = self.path.split("?")[0]
        if path.endswith("/count_tokens"):
            return self._json({"input_tokens": len(json.dumps(body)) // 4})
        try:
            if path.endswith("/chat/completions"):
                return self._openai(body)
            if path.endswith("/messages"):
                return self._anthropic(body)
        except Exception as exc:          # tell the client why, do not hang up
            return self._json({"error": {"type": "api_error", "message": repr(exc)}}, 500)
        self._json({"error": {"type": "not_found_error", "message": path}}, 404)

    def _record(self, api, messages, tools, reply):
        entry = {"api": api, "tools": [t["name"] for t in tools],
                 "chars": sum(len(m["content"]) + len(json.dumps(m["tool_calls"])) for m in messages)
                 + len(json.dumps(tools)),
                 "system": " ".join(m["content"] for m in messages if m["role"] == "system"),
                 "calls": [c["name"] for c in reply["tool_calls"]]}
        LOG.append(entry)
        if os.environ.get("LLM_LOG"):
            with open(os.environ["LLM_LOG"], "a") as f:
                f.write(json.dumps(entry) + "\n")

    def _openai(self, body):
        messages, tools = from_openai(body)
        reply = decide(messages, tools)
        self._record("openai", messages, tools, reply)
        msg, finish = openai_reply(reply)
        base = {"id": "chatcmpl-" + uuid.uuid4().hex, "created": 0, "model": body["model"]}
        usage = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
        if not body.get("stream"):
            return self._json(base | {"object": "chat.completion", "usage": usage, "choices": [
                {"index": 0, "message": msg, "finish_reason": finish}]})

        def chunk(delta, finish_reason=None):
            return None, base | {"object": "chat.completion.chunk", "choices": [
                {"index": 0, "delta": delta, "finish_reason": finish_reason}]}

        events = [chunk({"role": "assistant", "content": ""})]
        events += [chunk({"content": w}) for w in re.findall(r"\S+\s*", reply["content"])]
        for i, c in enumerate(msg.get("tool_calls") or []):
            events.append(chunk({"tool_calls": [c | {"index": i}]}))
        events.append(chunk({}, finish))
        if (body.get("stream_options") or {}).get("include_usage"):
            events.append((None, base | {"object": "chat.completion.chunk",
                                         "choices": [], "usage": usage}))
        events.append((None, "[DONE]"))
        self._sse(events)

    def _anthropic(self, body):
        messages, tools = from_anthropic(body)
        reply = decide(messages, tools)
        self._record("anthropic", messages, tools, reply)
        blocks, stop = anthropic_reply(reply)
        msg = {"id": "msg_" + uuid.uuid4().hex, "type": "message", "role": "assistant",
               "model": body["model"], "content": blocks, "stop_reason": stop,
               "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}
        if not body.get("stream"):
            return self._json(msg)
        events = [("message_start", {"type": "message_start",
                                     "message": msg | {"content": [], "stop_reason": None}})]
        for i, b in enumerate(blocks):
            if b["type"] == "text":
                start, delta = {"type": "text", "text": ""}, {"type": "text_delta", "text": b["text"]}
            else:
                start = b | {"input": {}}
                delta = {"type": "input_json_delta", "partial_json": json.dumps(b["input"])}
            events += [
                ("content_block_start", {"type": "content_block_start", "index": i, "content_block": start}),
                ("content_block_delta", {"type": "content_block_delta", "index": i, "delta": delta}),
                ("content_block_stop", {"type": "content_block_stop", "index": i})]
        events += [("message_delta", {"type": "message_delta", "usage": {"output_tokens": 1},
                                      "delta": {"stop_reason": stop, "stop_sequence": None}}),
                   ("message_stop", {"type": "message_stop"})]
        self._sse(events)


_URL = None


def ensure() -> str:
    """Start the server once, in a background thread. Return its base URL (no /v1).

    Set LLM_BASE_URL to use a real OpenAI-compatible server (vLLM, Ollama) instead.
    """
    global _URL
    if os.environ.get("LLM_BASE_URL"):
        return os.environ["LLM_BASE_URL"]
    if _URL is None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        _URL = f"http://127.0.0.1:{server.server_port}"
        # Never send localhost traffic through a company proxy.
        os.environ["NO_PROXY"] = os.environ["no_proxy"] = "127.0.0.1,localhost"
    return _URL


def openai_url() -> str:
    return ensure() + "/v1"


if __name__ == "__main__":
    # A standalone server, useful when the model runs in another Python environment:
    #   LLM_MODE=local python fake_llm.py 8765
    #   export LLM_BASE_URL=http://127.0.0.1:8765
    import sys
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"serving {os.environ.get('LLM_MODE', 'fake')} model on http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
