"""The real SDKs against the local fake vendor. No network, no keys."""
import asyncio

import pytest

from batch import claude_batch, openai_batch_lines, requests_for
from core import BadRequest, Request, Unavailable, cost_usd
from extract import extract
from fake_vendor import make_vendor
from providers import ClaudeProvider, GeminiProvider, OpenAIProvider
from resilience import Router
from tools import agent

TEXT = "GREEN CAFE\n14/03/2026\nTOTAL 12.50"
ASK = Request([{"role": "user", "content": "x"}])


@pytest.fixture
def vendor(serve):
    app = make_vendor()
    url = serve(app)

    def make(kind):
        if kind == "claude":
            import anthropic
            return ClaudeProvider(client=anthropic.AsyncAnthropic(api_key="test", base_url=url,
                                                                  max_retries=0))
        if kind == "openai":
            import openai
            return OpenAIProvider(client=openai.AsyncOpenAI(api_key="test", base_url=url + "/openai",
                                                            max_retries=0))
        from google import genai
        from google.genai import types
        return GeminiProvider(client=genai.Client(api_key="test", http_options=types.HttpOptions(
            base_url=url, retry_options=types.HttpRetryOptions(attempts=1))))
    return app, make


@pytest.mark.parametrize("kind", ["claude", "openai", "gemini"])
def test_extract_and_tool_loop(vendor, kind):
    app, make = vendor

    async def go():
        p = make(kind)
        out = await extract(p, TEXT)
        assert out["receipt"]["total"] == 12.5 and out["provider"] == kind
        answer = await agent(p, "Where is order A-1?")
        assert answer["turns"] == 2 and answer["stop"] == "end"
        return out
    out = asyncio.run(go())
    assert (out["cost_usd"] is None) == (kind != "claude")


@pytest.mark.parametrize("kind", ["claude", "openai", "gemini"])
def test_http_errors_map_to_our_classes(vendor, kind):
    app, make = vendor

    async def go():
        r = Router([make(kind)], base=0.01)
        app.state.script = [429, 200]
        assert (await r.complete(ASK)).stop == "end"
        app.state.script = [400]
        with pytest.raises(BadRequest):
            await r.complete(ASK)
    asyncio.run(go())
    assert len(app.state.seen) == 3        # 429, retry, 400: no hidden SDK retries


def test_claude_stream_and_error_event(vendor):
    app, make = vendor

    async def go():
        p = make("claude")
        items = [x async for x in p.stream(Request([{"role": "user", "content": "hi"}]))]
        assert items[:2] == ["Hello ", "world"] and items[-1].stop == "end"
        got = []
        with pytest.raises(Unavailable):
            async for x in p.stream(Request([{"role": "user", "content": "break"}])):
                got.append(x)
        assert got == ["Hello ", "world"]     # partial text, then the error
    asyncio.run(go())


def test_batch(vendor):
    app, make = vendor

    async def go():
        items = requests_for([TEXT, TEXT, TEXT])
        out = await claude_batch(make("claude"), items, poll_s=0)
        assert list(out) == list(items)
        assert [v is None for v in out.values()] == [False, False, True]    # one failed
        return out
    out = asyncio.run(go())
    assert sum(cost_usd(r.model, r.usage, batch=True) for r in out.values() if r) > 0
    assert openai_batch_lines(make("openai"), requests_for([TEXT])).count("\n") == 1


@pytest.mark.parametrize("status,message", [
    (429, "enforced_spend_limit_reached"), (400, "You have reached your specified API usage limits")])
def test_claude_spend_limit_is_not_retried(status, message):
    import anthropic
    import httpx
    p = ClaudeProvider(client=anthropic.AsyncAnthropic(api_key="test"))
    response = httpx.Response(status, request=httpx.Request("POST", "http://test"))
    err = p.error(anthropic.APIStatusError(message, response=response, body=None))
    assert err.failover and not err.retry
