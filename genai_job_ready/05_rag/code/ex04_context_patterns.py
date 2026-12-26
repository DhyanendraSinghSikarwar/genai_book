"""Parent-document, sentence-window, contextual retrieval, late chunking, hierarchical."""
import numpy as np

from corpus import DOCS, visible
from ex01_chunking import build_chunks, sentences
from models import embed_docs, embed_query, embedder

BY_ID = {d["id"]: d for d in DOCS}


def best(query, texts, k=2):
    scores = embed_docs(texts) @ embed_query(query)
    return [int(i) for i in np.argsort(-scores)[:k]]


def parent_document(query, k=2):
    """Match small chunks, return the whole parent document."""
    chunks = visible(build_chunks(max_words=12), ())
    parents = [chunks[i]["doc_id"] for i in best(query, [c["text"] for c in chunks], k)]
    return [BY_ID[p] for p in dict.fromkeys(parents)]


def sentence_window(query, window=1):
    """Match one sentence, return it with its neighbours."""
    rows = [(d["id"], i, sentences(d["text"])) for d in visible(DOCS, ()) for i in range(len(sentences(d["text"])))]
    doc_id, i, sents = rows[best(query, [s[i] for _, i, s in rows], 1)[0]]
    return doc_id, " ".join(sents[max(i - window, 0): i + window + 1])


def contextualize(chunks, llm=None):
    """Add one line of context to each chunk BEFORE indexing.
    With no llm, the title and date are the context (free). With an llm, it writes the line."""
    out = []
    for c in chunks:
        d = BY_ID[c["doc_id"]]
        line = (llm(f"Document: {d['text']}\nChunk: {c['text']}\n"
                    "In one sentence, say what this chunk is about within the document.")
                if llm else f"From {d['title']}, dated {d['date']}.")
        out.append({**c, "indexed_text": f"{line} {c['text']}"})
    return out


def late_chunk_vectors(doc_text):
    """Embed the whole document once, then pool token vectors per sentence.
    Each sentence vector so carries context from the rest of the document.
    Works only while the document fits the model's limit (512 tokens for this model)."""
    import torch
    model = embedder()
    tok, encoder = model.tokenizer, model[0].auto_model
    enc = tok(doc_text, return_tensors="pt", return_offsets_mapping=True, truncation=True)
    offsets = enc.pop("offset_mapping")[0].tolist()
    with torch.no_grad():
        hidden = encoder(**enc).last_hidden_state[0]
    spans, start = [], 0
    for s in sentences(doc_text):
        start = doc_text.index(s, start)
        spans.append((s, start, start + len(s)))
        start += len(s)
    out = []
    for s, a, b in spans:
        idx = [i for i, (x, y) in enumerate(offsets) if y > x and x >= a and y <= b]
        v = hidden[idx].mean(dim=0)
        out.append((s, (v / v.norm()).numpy()))
    return out


def mean_vector(text):
    """Mean of token vectors for a text on its own, so the comparison with late chunking is fair."""
    import torch
    model = embedder()
    enc = model.tokenizer(text, return_tensors="pt", return_special_tokens_mask=True, truncation=True)
    special = enc.pop("special_tokens_mask")[0].bool()
    with torch.no_grad():
        v = model[0].auto_model(**enc).last_hidden_state[0][~special].mean(dim=0)
    return (v / v.norm()).numpy()


def top_docs(query, chunks, field, k=2):
    return [chunks[i]["id"] for i in best(query, [c[field] for c in chunks], k)]


def hierarchical(query, llm, groups=()):
    """Search document summaries first, then chunks inside the best document."""
    docs = visible(DOCS, groups)
    summaries = [llm(f"Summarise in one sentence, keep key terms:\n{d['text']}") for d in docs]
    doc = docs[best(query, summaries, 1)[0]]
    chunks = build_chunks([doc])
    return doc["id"], chunks[best(query, [c["text"] for c in chunks], 1)[0]]["text"]


if __name__ == "__main__":
    from models import llm
    q = "How much leave carries forward?"
    print("PARENT:", [d["id"] for d in parent_document(q)])
    print("WINDOW:", sentence_window(q))
    all_chunks = contextualize(build_chunks())            # includes the old 2025 policy
    print("CONTEXTUAL (free):", all_chunks[1]["indexed_text"])
    q2 = "Under the 2025 leave policy, how many days carry forward?"
    print("  plain index     ->", top_docs(q2, all_chunks, "text"))
    print("  with context    ->", top_docs(q2, all_chunks, "indexed_text"))
    print("CONTEXTUAL (llm):", contextualize(build_chunks([DOCS[1]]), llm)[1]["indexed_text"])
    text = DOCS[1]["text"]
    late = late_chunk_vectors(text)
    qv = embed_query("leave for illness")
    plain = [mean_vector(s) for s, _ in late]
    for (s, v), p in zip(late, plain):
        print(f"LATE {float(v @ qv):.3f}  PLAIN {float(p @ qv):.3f}  {s}")
    print("HIERARCHICAL:", hierarchical("limit for hotels", llm))
