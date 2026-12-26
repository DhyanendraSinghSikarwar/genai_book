"""Claude API: cited answers, where to put a cache mark, and RAG as a tool.
NOT RUN while writing this book (no API key in that environment). Run with your own key."""
import anthropic

from ex02_retrieval import search
from models import CLAUDE_MODEL

FALLBACK = dict(betas=["server-side-fallback-2026-07-01"], fallbacks="default")


def as_document(c):
    return {"type": "document", "title": f"{c['title']} [{c['id']}]", "citations": {"enabled": True},
            "source": {"type": "text", "media_type": "text/plain", "data": c["text"]}}


def cited_answer(client, question, groups=()):
    docs = [as_document(c) for c in search(question, groups)]
    if not docs:
        return "I don't know.", []
    response = client.beta.messages.create(
        model=CLAUDE_MODEL, max_tokens=16000, output_config={"effort": "low"}, **FALLBACK,
        # Cache only what repeats between requests (here the system prompt). Retrieved documents change
        # with each question, so caching them pays for writes that are rarely read. A prefix below the
        # model's minimum size is not cached at all; this short one is only to show where the mark goes.
        system=[{"type": "text", "cache_control": {"type": "ephemeral"},
                 "text": "Answer only from the documents. If they lack the answer, say you don't know."}],
        messages=[{"role": "user", "content": docs + [{"type": "text", "text": question}]}])
    if response.stop_reason == "refusal":
        return "I can't help with that.", []
    text, cites = "", []
    for block in response.content:
        if block.type == "text":
            text += block.text
            cites += [(cit.document_title, cit.cited_text) for cit in (block.citations or [])]
    print("usage:", response.usage)
    return text, cites


TOOL = {"name": "search_policies", "description": "Search company policy documents the user may read.",
        "strict": True,
        "input_schema": {"type": "object", "properties": {"query": {"type": "string"}},
                         "required": ["query"], "additionalProperties": False}}


def tool_loop(client, question, groups=(), max_turns=4):
    """Agentic RAG with native tool calling. `groups` is bound here, outside the model's reach."""
    messages = [{"role": "user", "content": question}]
    for _ in range(max_turns):
        response = client.beta.messages.create(
            model=CLAUDE_MODEL, max_tokens=16000, tools=[TOOL], messages=messages,
            system="Use the search tool before answering. Cite source ids.", **FALLBACK)
        if response.stop_reason != "tool_use":
            if response.stop_reason != "end_turn":
                return f"Stopped: {response.stop_reason}"
            return "".join(b.text for b in response.content if b.type == "text")
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type == "tool_use":
                hits = search(block.input["query"], groups)
                body = "\n".join(f"[{c['id']}] {c['text']}" for c in hits) or "no results"
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": body})
        messages.append({"role": "user", "content": results})
    return "Stopped: too many searches."


if __name__ == "__main__":
    client = anthropic.Anthropic()
    print(cited_answer(client, "How many days of annual leave do I get?"))
    print(tool_loop(client, "What is the sick leave allowance and the hotel cap in metros?"))
