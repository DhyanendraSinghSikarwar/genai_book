"""Corrective, self-checking, adaptive and agentic RAG, as plain Python loops."""
import json
import re

from corpus import visible
from ex02_retrieval import CHUNKS, rerank, search
from ex03_generate_query import answer


def yes(text):
    return text.strip().lower().startswith("yes")


def corrective(question, llm, groups=(), fallback=None):
    """CRAG idea: grade what was retrieved; if nothing is good, correct before answering."""
    def grade(chunks):
        return [c for c in chunks if yes(llm(
            f"Source: {c['title']}: {c['text']}\nQuestion: {question}\n"
            "Does the source help answer the question? Answer yes or no.", max_tokens=3))]
    good = grade(search(question, groups))
    if not good:                                   # retry once with a rewritten query
        better = llm(f"Rewrite as keywords for document search: {question}")
        good = grade(search(better, groups))
    if not good:
        return fallback(question) if fallback else "I don't know."
    return answer(question, good, llm)


def self_check(question, llm, groups=(), max_tries=2):
    """Self-RAG idea: the answer must be supported by the sources, else abstain."""
    for k in range(3, 3 + max_tries):
        chunks = search(question, groups, k=k)
        draft = answer(question, chunks, llm)
        sources = " ".join(c["text"] for c in chunks)
        if yes(llm(f"Sources: {sources}\nAnswer: {draft}\n"
                   "Is every claim in the answer supported by the sources? Answer yes or no.", max_tokens=3)):
            return draft
    return "I don't know."


def route(question):
    """Adaptive RAG: pick the cheapest path that can work. Rules here; a small classifier in production."""
    q = question.lower()
    if re.fullmatch(r"(hi|hello|thanks|thank you)[.! ]*", q):
        return "no_retrieval"
    if re.search(r"\b[a-z]{2,}-\d{3,}\b", q):
        return "keyword"
    if " and " in q or "compare" in q:
        return "agentic"
    return "single_step"


def agentic(question, llm, groups=(), max_steps=3):
    """The model decides what to search. The code enforces permissions and the step limit."""
    found, asked = {}, []
    for _ in range(max_steps):
        notes = "\n".join(f"{c['title']}: {c['text']}" for c in found.values()) or "nothing yet"
        reply = llm(f"Question: {question}\nNotes: {notes}\nSearches done: {asked}\n"
                    'Reply with JSON only: {"search": "<query>"} or {"done": true}', max_tokens=40)
        match = re.search(r"\{.*?\}", reply, re.S)
        try:
            step = json.loads(match.group()) if match else {}
        except json.JSONDecodeError:
            step = {}
        query = step.get("search") if isinstance(step, dict) else None
        if not isinstance(query, str) or query in asked:
            if found:
                break
            query = question                        # safe default on bad output
        asked.append(query)
        for c in search(query, groups, k=2):        # groups come from the login, never from the model
            found[c["id"]] = c
    chunks = rerank(question, list(found.values()), k=4)
    return asked, answer(question, chunks, llm)


if __name__ == "__main__":
    from models import llm
    for q in ["hello", "What does SEC-4012 mean?", "Compare sick leave and annual leave"]:
        print("ROUTE:", q, "->", route(q))
    print("CRAG:", corrective("What is the hotel cap in metro cities?", llm))
    print("SELF:", self_check("How long must a password be?", llm))
    print("AGENTIC:", agentic("What is the sick leave allowance and the hotel cap in metros?", llm))
