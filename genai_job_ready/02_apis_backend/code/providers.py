"""One adapter per provider. Each turns the neutral Request into the vendor's shape and back.

Neutral messages:
  {"role": "user", "content": str}
  {"role": "assistant", "content": str, "tool_calls": [ToolCall], "raw": vendor output}
  {"role": "tool", "results": [{"id", "name", "output": str, "is_error": bool}]}

The cloud adapters were run only against fake_vendor.py, never against a real provider.
All SDK retries are turned off: resilience.py is the only retry layer.
"""
import asyncio
import json
import os
import sys
from pathlib import Path

from core import AuthError, BadRequest, Reply, Request, Timeout, ToolCall, Unavailable, Usage, error_for_status


def _retry_after(headers):
    try:
        return float(headers.get("retry-after"))
    except (TypeError, ValueError):
        return None


class FakeProvider:
    """Scripted provider for tests. `script` items: Reply, str, or an exception to raise."""

    def __init__(self, script=("ok",), name="fake", delay=0.0):
        self.name, self.delay, self.script = name, delay, list(script)
        self.calls, self.requests, self.cancelled = 0, [], 0

    def _next(self, request):
        self.calls += 1
        self.requests.append(request)
        item = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if isinstance(item, BaseException):
            raise item
        if isinstance(item, str):
            item = Reply(item, "end", "fake-1", usage=Usage(10, len(item.split())))
        item.provider = self.name
        return item

    async def complete(self, request):
        await asyncio.sleep(self.delay)
        return self._next(request)

    async def stream(self, request):
        reply = self._next(request)
        try:
            for word in reply.text.split(" "):
                await asyncio.sleep(self.delay)
                yield word + " "
            yield reply
        except (asyncio.CancelledError, GeneratorExit):
            self.cancelled += 1
            raise


class ClaudeProvider:
    name = "claude"

    def __init__(self, model="claude-opus-5-6", client=None, effort="low"):
        import anthropic
        self.sdk, self.model, self.effort = anthropic, model, effort
        self.client = client or anthropic.AsyncAnthropic(max_retries=0)

    def params(self, r: Request):
        messages = []
        for m in r.messages:
            if m["role"] == "user":
                messages.append({"role": "user", "content": m["content"]})
            elif m["role"] == "assistant":
                messages.append({"role": "assistant", "content": m.get("raw") or m["content"]})
            else:   # all results of one turn go in ONE user message
                messages.append({"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": x["id"], "content": x["output"],
                     "is_error": x["is_error"]} for x in m["results"]]})
        out = {"model": self.model, "max_tokens": r.max_tokens, "messages": messages,
               "output_config": {"effort": self.effort}}
        if r.system:
            out["system"] = r.system
        if r.schema:
            out["output_config"]["format"] = {"type": "json_schema", "schema": r.schema}
        if r.tools:
            out["tools"] = [{"name": t["name"], "description": t["description"],
                             "input_schema": t["parameters"], "strict": True} for t in r.tools]
        return out

    def reply(self, msg):
        stop = {"end_turn": "end", "stop_sequence": "end", "tool_use": "tool_use",
                "max_tokens": "length", "refusal": "refusal",
                "schema_enforcement_failed": "schema_failed"}.get(msg.stop_reason, msg.stop_reason)
        u = msg.usage
        return Reply(
            text="".join(b.text for b in msg.content if b.type == "text"), stop=stop,
            model=msg.model, provider=self.name, raw=msg.content,
            tool_calls=[ToolCall(b.id, b.name, b.input) for b in msg.content if b.type == "tool_use"],
            usage=Usage(u.input_tokens, u.output_tokens, u.cache_read_input_tokens or 0,
                        u.cache_creation_input_tokens or 0))

    def error(self, e):
        a = self.sdk
        if isinstance(e, a.APITimeoutError):
            return Timeout(str(e))
        if isinstance(e, a.APIStatusError):
            if e.status_code == 200:    # an error event inside a stream
                return Unavailable(str(e))
            # A spend limit will not pass on retry: the tier cap is a 429, your own limit a 400.
            if "enforced_spend_limit_reached" in str(e) or "API usage limits" in str(e):
                return AuthError(str(e))     # no retry, but do fail over
            return error_for_status(e.status_code, str(e), _retry_after(e.response.headers))
        return Unavailable(str(e))

    def fallback_args(self):
        """On a safety refusal the API may answer with another model. Haiku has no such option."""
        if "haiku" in self.model:
            return {}
        return {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}

    async def complete(self, request):
        try:
            msg = await self.client.beta.messages.create(**self.params(request), **self.fallback_args())
        except self.sdk.APIError as e:
            raise self.error(e) from e
        return self.reply(msg)

    async def stream(self, request):
        try:
            async with self.client.beta.messages.stream(
                    **self.params(request), **self.fallback_args()) as s:
                async for text in s.text_stream:
                    yield text
                yield self.reply(await s.get_final_message())
        except self.sdk.APIError as e:
            raise self.error(e) from e


class OpenAIProvider:
    """Responses API."""
    name = "openai"

    def __init__(self, model="gpt-6.3-astra", client=None):
        import openai
        self.sdk, self.model = openai, model
        self.client = client or openai.AsyncOpenAI(max_retries=0)

    def params(self, r: Request):
        items = []
        for m in r.messages:
            if m["role"] == "user":
                items.append({"role": "user", "content": m["content"]})
            elif m["role"] == "assistant":
                items.extend(m.get("raw") or [{"role": "assistant", "content": m["content"]}])
            else:
                items.extend({"type": "function_call_output", "call_id": x["id"],
                              "output": x["output"]} for x in m["results"])
        out = {"model": self.model, "input": items, "max_output_tokens": r.max_tokens}
        if r.system:
            out["instructions"] = r.system
        if r.schema:   # strict mode needs every field required and additionalProperties false
            out["text"] = {"format": {"type": "json_schema", "name": "result",
                                      "schema": r.schema, "strict": True}}
        if r.tools:
            out["tools"] = [{"type": "function", "strict": True, **t} for t in r.tools]
        return out

    def reply(self, res):
        if res.status == "failed":          # HTTP 200, but no answer
            raise Unavailable(f"response failed: {res.error}")
        complete = res.status != "incomplete"      # cut-off arguments are not valid JSON
        calls = [ToolCall(i.call_id, i.name, json.loads(i.arguments))
                 for i in res.output if complete and i.type == "function_call"]
        refused = any(c.type == "refusal" for i in res.output if i.type == "message" for c in i.content)
        stop = ("refusal" if refused else "length" if res.status == "incomplete"
                else "tool_use" if calls else "end")
        cached = res.usage.input_tokens_details.cached_tokens
        return Reply(res.output_text, stop, res.model, self.name, raw=res.output, tool_calls=calls,
                     usage=Usage(res.usage.input_tokens - cached, res.usage.output_tokens, cached))

    async def complete(self, request):
        try:
            return self.reply(await self.client.responses.create(**self.params(request)))
        except self.sdk.APITimeoutError as e:
            raise Timeout(str(e)) from e
        except self.sdk.APIConnectionError as e:
            raise Unavailable(str(e)) from e
        except self.sdk.APIStatusError as e:
            raise error_for_status(e.status_code, str(e), _retry_after(e.response.headers)) from e


class GeminiProvider:
    """generate_content. Google now recommends the Interactions API for new code (see chapter)."""
    name = "gemini"

    def __init__(self, model="gemini-3.8-flash", client=None):
        from google import genai
        from google.genai import errors, types
        self.types, self.errors, self.model = types, errors, model
        self.client = client or genai.Client(
            http_options=types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=1)))

    async def complete(self, r: Request):
        t = self.types
        contents = []
        for m in r.messages:
            if m["role"] == "user":
                contents.append(t.Content(role="user", parts=[t.Part(text=m["content"])]))
            elif m["role"] == "assistant":
                contents.append(m.get("raw") or t.Content(role="model", parts=[t.Part(text=m["content"])]))
            else:
                contents.append(t.Content(role="user", parts=[t.Part.from_function_response(
                    name=x["name"], response={"error" if x["is_error"] else "result": x["output"]})
                    for x in m["results"]]))
        config = {"max_output_tokens": r.max_tokens, "system_instruction": r.system or None}
        if r.schema:
            config.update(response_mime_type="application/json", response_json_schema=r.schema)
        if r.tools:
            config["tools"] = [t.Tool(function_declarations=[t.FunctionDeclaration(
                name=x["name"], description=x["description"], parameters_json_schema=x["parameters"])
                for x in r.tools])]
        try:
            res = await self.client.aio.models.generate_content(
                model=self.model, contents=contents, config=t.GenerateContentConfig(**config))
        except self.errors.APIError as e:
            raise error_for_status(e.code, str(e)) from e
        except Exception as e:      # network errors surface as HTTP library exceptions
            raise Unavailable(str(e)) from e
        if not res.candidates:
            return Reply("", "refusal", self.model, self.name)
        cand = res.candidates[0]
        parts = (cand.content.parts if cand.content else None) or []  # blocked: none
        calls = [ToolCall(p.function_call.id or f"call_{i}", p.function_call.name, dict(p.function_call.args))
                 for i, p in enumerate(parts) if p.function_call]
        reason = cand.finish_reason.name if cand.finish_reason else "STOP"
        stop = "tool_use" if calls else {"STOP": "end", "MAX_TOKENS": "length"}.get(reason, "refusal")
        u = res.usage_metadata
        cached = u.cached_content_token_count or 0
        return Reply("".join(p.text for p in parts if p.text), stop, self.model, self.name,
                     raw=cand.content, tool_calls=calls,
                     usage=Usage(u.prompt_token_count - cached,
                                 (u.candidates_token_count or 0) + (u.thoughts_token_count or 0), cached))


class LocalProvider:
    """The small open model from chapter 5, on CPU. It cannot enforce a schema."""
    name = "local"

    def __init__(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "05_rag" / "code"))
        import models
        self.models = models
        self.model = models.LOCAL_LLM
        self.lock = asyncio.Lock()      # one generation at a time on CPU

    def _generate(self, r):
        tok, model = self.models._local()
        messages = [{"role": "system", "content": r.system}]
        messages += [{"role": m["role"], "content": m["content"]} for m in r.messages]
        inputs = tok.apply_chat_template(messages, add_generation_prompt=True,
                                         return_tensors="pt", return_dict=True)
        n_in = inputs["input_ids"].shape[1]
        out = model.generate(**inputs, max_new_tokens=min(r.max_tokens, 300), do_sample=False,
                             pad_token_id=tok.eos_token_id)[0][n_in:]
        stop = "end" if out[-1].item() == tok.eos_token_id else "length"
        return Reply(tok.decode(out, skip_special_tokens=True).strip(), stop, self.model, self.name,
                     usage=Usage(n_in, len(out)))

    async def complete(self, request):
        if request.tools:
            raise BadRequest("local adapter has no tool support")
        # A thread keeps the event loop free. A timeout stops waiting but cannot stop the thread,
        # so the caller returns at once and the lock stays taken until the thread really ends.
        await self.lock.acquire()
        task = asyncio.ensure_future(asyncio.to_thread(self._generate, request))
        task.add_done_callback(lambda _: self.lock.release())
        return await asyncio.shield(task)

    async def stream(self, request):
        reply = await self.complete(request)    # not real token streaming
        yield reply.text
        yield reply


def build(names=None):
    """Providers named in LLM_PROVIDERS, in fallback order. Default: local."""
    fake = '{"company": "X", "date": null, "total": 1.0}'
    kinds = {"local": LocalProvider, "claude": ClaudeProvider, "openai": OpenAIProvider,
             "gemini": GeminiProvider, "fake": lambda: FakeProvider([fake])}
    return [kinds[n.strip()]() for n in (names or os.getenv("LLM_PROVIDERS", "local")).split(",")]
