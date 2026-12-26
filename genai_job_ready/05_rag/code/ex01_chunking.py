"""Chunking: fixed size with overlap, and sentence-aware."""
import re
from corpus import DOCS


def fixed_chunks(text, size=25, overlap=5):
    """Word windows. Real systems count tokens with the embedding model's tokenizer."""
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    words = text.split()
    step = size - overlap
    return [" ".join(words[i:i + size]) for i in range(0, max(len(words) - overlap, 1), step)]


def sentences(text):
    return [s for s in re.split(r"(?<=[.?!])\s+", text.strip()) if s]


def sentence_chunks(text, max_words=25):
    """Never cut a sentence. A single long sentence becomes its own chunk."""
    chunks, current = [], []
    for s in sentences(text):
        if current and len(" ".join(current + [s]).split()) > max_words:
            chunks.append(" ".join(current))
            current = []
        current.append(s)
    if current:
        chunks.append(" ".join(current))
    return chunks


def build_chunks(docs=DOCS, max_words=25):
    """Every chunk keeps its parent id, permissions and date."""
    return [{"id": f"{d['id']}#{i}", "doc_id": d["id"], "title": d["title"], "groups": d["groups"],
             "current": d["current"], "text": c}
            for d in docs for i, c in enumerate(sentence_chunks(d["text"], max_words))]


if __name__ == "__main__":
    text = DOCS[1]["text"]
    print("FIXED");    [print(" -", c) for c in fixed_chunks(text)]
    print("SENTENCE"); [print(" -", c) for c in sentence_chunks(text)]
