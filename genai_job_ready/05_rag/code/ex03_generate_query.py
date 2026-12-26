"""Grounded answer, then query rewriting, multi-query and HyDE."""
from corpus import visible
from ex02_retrieval import CHUNKS, dense_search, rrf, search, vectors
from models import embed_docs

SYSTEM = ("You answer from the sources and cite ids. "
          "If the sources do not cover the question, say: I don't know.")
STRICT = ("Answer only from the sources. Cite the source id in square brackets. "
          "If the sources do not contain the answer, reply exactly: I don't know.")
# Two worked examples: one answerable, one not. ex10 measures whether they help.
EXAMPLES = ("Example 1\nSources:\n[a#0] Parking is free for two-wheelers.\n"
            "Question: Do I pay to park my scooter?\nAnswer: No, parking is free for two-wheelers [a#0].\n"
            "Example 2\nSources:\n[a#0] Parking is free for two-wheelers.\n"
            "Question: What is the dress code?\nAnswer: I don't know.\n")


def build_prompt(question, chunks, style="brackets", examples=False):
    """Returns (prompt, system). The two options exist so ex10 can compare them."""
    if style == "xml":
        sources = "\n".join(f'<source id="{c["id"]}">{c["title"]}: {c["text"]}</source>' for c in chunks)
    else:
        sources = "\n".join(f"[{c['id']}] {c['title']}: {c['text']}" for c in chunks)
    body = f"Sources:\n{sources}\nQuestion: {question}\nAnswer:"
    if examples:
        body = EXAMPLES + "Now the real one.\n" + body
    return body, STRICT if style == "xml" else SYSTEM


def answer(question, chunks, llm, style="brackets", examples=False):
    if not chunks:
        return "I don't know."
    prompt, system = build_prompt(question, chunks, style, examples)
    return llm(prompt, system=system)


def rewrite(history, question, llm):
    """Turn a follow-up into a standalone search query."""
    return llm(f"Chat so far:\n{history}\nFollow-up: {question}\n"
               "Rewrite the follow-up as one standalone search query. Output only the query.")


def multi_query(question, llm, n=3, groups=()):
    text = llm(f"Write {n} different search queries for: {question}\nOne per line, no numbering.")
    queries = [question] + [q.strip("-0123456789. ") for q in text.splitlines() if q.strip()][:n]
    chunks = visible(CHUNKS, groups)
    return queries, rrf(*[dense_search(q, chunks) for q in queries])[:3]


def hyde(question, llm, groups=()):
    """Search with a made-up answer. The made-up text is never shown to the user."""
    fake = llm(f"Write a two-sentence company policy passage that answers: {question}")
    v = embed_docs([fake])[0]
    ranked = sorted(visible(CHUNKS, groups), key=lambda c: -float(vectors()[c["id"]] @ v))
    return fake, ranked[:3]


if __name__ == "__main__":
    from models import llm
    q = "How many days of annual leave do I get?"
    hits = search(q)
    print("ANSWER:", answer(q, hits, llm))
    print("NO SOURCE:", answer("What is the dress code?", search("What is the dress code?"), llm))
    print("REWRITE:", rewrite("user: Tell me about travel to Pune.\nassistant: Sure.", "and the hotel limit there?", llm))
    queries, hits = multi_query("laptop gone missing", llm)
    print("MULTI:", queries, "->", [c["id"] for c in hits])
    fake, hits = hyde("Can I fly business class to Delhi?", llm)
    print("HYDE:", fake, "->", [c["id"] for c in hits])
