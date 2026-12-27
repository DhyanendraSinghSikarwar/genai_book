"""Three backends behind one function: fake (tests), OpenAI-compatible server, Claude."""
import os
import random
import re
import time
from dataclasses import dataclass

import httpx

from .retrieval import tokens


@dataclass
class Result:
    text: str
    input_tokens: int
    output_tokens: int
    model: str
    finish_reason: str = "stop"


class ProviderError(Exception):
    pass


def estimate(text):
    return max(1, round(len(text.split()) * 1.3))  # an estimate; real APIs report usage


def fake(system, question, context, params, model="fake-1"):
    """Deterministic stand-in: the context sentence sharing the most words with the question."""
    best, best_id, best_n = "", "", 0
    for doc_id, text in context:
        for sentence in re.split(r"(?<=\.)\s+", text):
            n = len(set(tokens(sentence)) & set(tokens(question)))
            if n > best_n:
                best, best_id, best_n = sentence, doc_id, n
    answer = f"{best} [{best_id}]" if best_n >= 2 else "I do not know."
    prompt = system + question + " ".join(t for _, t in context)
    return Result(answer, estimate(prompt), estimate(answer), model)


def openai_compatible(system, question, context, params, model):
    """Works with vLLM, Ollama, a gateway, or ops/local_model_server.py."""
    ctx = "\n".join(f"[{d}] {t}" for d, t in context)
    body = {"model": model, "max_tokens": params.get("max_tokens", 120),
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": f"Context:\n{ctx}\n\nQuestion: {question}"}]}
    try:
        r = httpx.post(os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions", json=body, timeout=120)
        r.raise_for_status()
        data = r.json()
        choice, usage = data["choices"][0], data["usage"]
        return Result(choice["message"]["content"].strip(), usage["prompt_tokens"],
                      usage["completion_tokens"], data["model"], choice.get("finish_reason") or "stop")
    except (httpx.HTTPError, ValueError, KeyError, IndexError, AttributeError) as e:
        # A broken reply is a provider failure too: it must reach the fallback, metrics and canary check.
        raise ProviderError(type(e).__name__) from e


def claude(system, question, context, params, model):
    """NOT RUN: needs an Anthropic key. Claude 5.6 models reject `temperature`."""
    import anthropic
    ctx = "\n".join(f"[{d}] {t}" for d, t in context)
    try:
        # max_tokens includes thinking tokens: build Claude releases with --max-tokens 4000 or so.
        r = anthropic.Anthropic().messages.create(
            model=model, max_tokens=params.get("max_tokens", 4000), system=system,
            output_config={"effort": "low"},
            messages=[{"role": "user", "content": f"Context:\n{ctx}\n\nQuestion: {question}"}])
    except anthropic.APIError as e:  # outage, rate limit, bad request: count it as a failed call
        raise ProviderError(type(e).__name__) from e
    if r.stop_reason == "refusal":
        raise ProviderError("refusal")
    text = "".join(b.text for b in r.content if b.type == "text").strip()
    u = r.usage
    cached = (u.cache_read_input_tokens or 0) + (u.cache_creation_input_tokens or 0)
    return Result(text, u.input_tokens + cached, u.output_tokens, r.model, r.stop_reason)


def generate(system, question, context, release):
    """Provider and model come from the release, so a canary or rollback really changes them."""
    params = release["params"]
    fault = params.get("fault", {})  # deliberate breakage for release and alert drills
    if fault:
        time.sleep(fault.get("latency_s", 0))
        if random.random() < fault.get("error_rate", 0):
            raise ProviderError("InjectedFault")
    backend = {"fake": fake, "openai": openai_compatible, "claude": claude}
    return backend[release["provider"]](system, question, context, params, release["model"])
