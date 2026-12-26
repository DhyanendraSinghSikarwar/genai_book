"""Model access in one place, so examples can swap models.

RAG_LLM=local  (default) small open model on CPU. Free, weak, good enough to show the mechanics.
RAG_LLM=claude Claude API. Needs credentials (ANTHROPIC_API_KEY or `ant auth login`).
"""
import os
from functools import lru_cache

EMBED_MODEL = "BAAI/bge-small-en-v1.5"
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L6-v2"
LOCAL_LLM = "Qwen/Qwen2.5-1.5B-Instruct"
CLAUDE_MODEL = "claude-opus-5-6"
# bge models expect this prefix on the query (not on documents).
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@lru_cache
def embedder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(EMBED_MODEL)


def embed_docs(texts):
    return embedder().encode(list(texts), normalize_embeddings=True)


def embed_query(text):
    return embedder().encode([QUERY_PREFIX + text], normalize_embeddings=True)[0]


@lru_cache
def reranker():
    from sentence_transformers import CrossEncoder
    return CrossEncoder(RERANK_MODEL)


@lru_cache
def _local():
    from transformers import AutoModelForCausalLM, AutoTokenizer
    return AutoTokenizer.from_pretrained(LOCAL_LLM), AutoModelForCausalLM.from_pretrained(LOCAL_LLM)


def llm(prompt, system="You are a careful assistant. Be brief.", max_tokens=120):
    if os.getenv("RAG_LLM", "local") == "claude":
        import anthropic
        response = anthropic.Anthropic().beta.messages.create(
            model=CLAUDE_MODEL, max_tokens=16000, system=system,
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            messages=[{"role": "user", "content": prompt}])
        if response.stop_reason == "refusal":
            raise RuntimeError("model refused")
        return "".join(b.text for b in response.content if b.type == "text").strip()
    tok, model = _local()
    messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    inputs = tok.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt", return_dict=True)
    out = model.generate(**inputs, max_new_tokens=max_tokens, do_sample=False, pad_token_id=tok.eos_token_id)
    return tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()
