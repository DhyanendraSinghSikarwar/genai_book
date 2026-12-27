"""Claude API versions of this chapter's patterns. NOT RUN here (no API key); signatures checked only.

Running any function needs credentials: `ant auth login` or ANTHROPIC_API_KEY.
"""
import anthropic

MODEL = "claude-sonnet-5-6"
FALLBACK = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}


def cached_answer(client, long_policy, question):
    """Cache the stable prefix; the question comes after the breakpoint."""
    response = client.beta.messages.create(
        model=MODEL, max_tokens=16000, output_config={"effort": "low"}, **FALLBACK,
        system=[{"type": "text", "text": long_policy, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": question}])
    if response.stop_reason == "refusal":
        raise RuntimeError("model refused")
    usage = response.usage
    print("written", usage.cache_creation_input_tokens, "read", usage.cache_read_input_tokens,
          "uncached", usage.input_tokens)
    return "".join(b.text for b in response.content if b.type == "text")


def count(client, system, question):
    return client.messages.count_tokens(model=MODEL, system=system,
                                        messages=[{"role": "user", "content": question}]).input_tokens


def with_tool_result_clearing(client, messages, tools):
    """The API drops old tool results once the input grows past a threshold (beta)."""
    response = client.beta.messages.create(
        model=MODEL, max_tokens=16000, messages=messages, tools=tools, output_config={"effort": "low"},
        betas=["context-management-2025-06-27", "server-side-fallback-2026-07-01"], fallbacks="default",
        context_management={"edits": [{"type": "clear_tool_uses_20250919"}]})
    if response.stop_reason == "refusal":
        raise RuntimeError("model refused")
    return response  # the caller still handles stop_reason "tool_use"


def with_memory_tool(client, folder, request):
    """Claude reads and writes files under /memories; the SDK helper keeps them in a local folder."""
    from anthropic.tools import BetaLocalFilesystemMemoryTool
    runner = client.beta.messages.tool_runner(
        model=MODEL, max_tokens=16000, tools=[BetaLocalFilesystemMemoryTool(base_path=folder)],
        output_config={"effort": "low"}, **FALLBACK,
        messages=[{"role": "user", "content": request}], max_iterations=10)
    final = runner.until_done()
    if final.stop_reason == "refusal":
        raise RuntimeError("model refused")
    return final


if __name__ == "__main__":
    client = anthropic.Anthropic()
    print(cached_answer(client, "Policy: refunds take five working days. " * 200, "When is my refund paid?"))
