"""Multimodal RAG over eight report pages (tables and charts).

Retrieval: (a) OCR text + text embeddings, (b) CLIP page image, (c) ColSmol
late interaction on the page image. Then the same questions are answered from
(1) OCR text with a small text model and (2) the page image with a small VLM.

    python -B ex04_multimodal_rag.py             # retrieval
    python -B ex04_multimodal_rag.py --answer    # adds answering, slow on CPU
"""
import json
import re
import sys
import time

import pytesseract
import torch
from PIL import Image

from common import COLSMOL, EMBED_MODEL, LOCAL_LLM, SAMPLES, VLM_MEDIUM, set_threads
from ex01_ocr_vs_vlm import ask, load_vlm
from ex03_clip import embed_images, embed_texts
from metrics import normalise, recall_at_k, reciprocal_rank

QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
KINDS = ["table", "chart with labels", "bar height only"]


def pages():
    return sorted(SAMPLES.glob("page*.png"), key=lambda p: int(p.stem[4:]))


def rank_text(texts, questions):
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(EMBED_MODEL, device="cpu")
    docs = model.encode(texts, normalize_embeddings=True)
    queries = model.encode([QUERY_PREFIX + q for q in questions], normalize_embeddings=True)
    return [(-(docs @ q)).argsort().tolist() for q in queries]


def rank_clip(questions):
    images = embed_images(pages())
    return [(images @ q).argsort(descending=True).tolist() for q in embed_texts(questions)]


@torch.no_grad()
def rank_late(questions):
    """Many vectors per page and per question, scored with MaxSim."""
    from colpali_engine.models import ColIdefics3, ColIdefics3Processor
    model = ColIdefics3.from_pretrained(COLSMOL, torch_dtype=torch.float32).eval()
    processor = ColIdefics3Processor.from_pretrained(COLSMOL)
    start = time.perf_counter()
    docs = []
    for path in pages():
        batch = processor.process_images([Image.open(path).convert("RGB")])
        docs.append(model(**batch)[0])
    print(f"   late interaction: {docs[0].shape[0]} vectors of size {docs[0].shape[1]} per page, "
          f"{(time.perf_counter() - start) / len(docs):.1f} s per page to index")
    queries = [model(**processor.process_queries([q]))[0] for q in questions]
    scores = processor.score_multi_vector(queries, docs)
    return [row.argsort(descending=True).tolist() for row in scores]


def rrf(*rankings, k=60):
    """Reciprocal rank fusion: add 1 / (k + rank) from each list."""
    fused = []
    for lists in zip(*rankings):
        score = {}
        for ranked in lists:
            for i, page in enumerate(ranked, 1):
                score[page] = score.get(page, 0) + 1 / (k + i)
        fused.append(sorted(score, key=score.get, reverse=True))
    return fused


def report(name, ranked, qa):
    print(f"{name:22}", end="")
    for kind in KINDS + [None]:
        rows = [(r, page) for r, (_, page, _, k) in zip(ranked, qa) if kind in (None, k)]
        r1 = sum(recall_at_k(r, {p}, 1) for r, p in rows) / len(rows)
        print(f"{r1:>{len(kind or 'all') + 3}.2f}", end="")
    print(f"{sum(reciprocal_rank(r, {p}) for r, (_, p, _, _) in zip(ranked, qa)) / len(qa):7.2f}")


SHORT = {"september": "sep", "july": "jul", "august": "aug", "october": "oct"}
CHOICES = [{"north", "south", "east", "west"}, {"jul", "aug", "sep", "oct"}, {"atlas", "beacon", "comet", "delta"}]


def correct(expected, reply):
    """The reply must give the expected value and no rival one. A reply that
    lists every label contains the right answer, but it does not answer."""
    text = " ".join(SHORT.get(w, w) for w in normalise(reply).split())
    if expected.isdigit():
        return set(re.findall(r"\b\d+(?:\.\d+)?\b", text)) == {expected}
    group = next(g for g in CHOICES if expected in g)
    return set(text.split()) & group == {expected}


def answer_from_text(texts, qa):
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(LOCAL_LLM)
    model = AutoModelForCausalLM.from_pretrained(LOCAL_LLM, dtype=torch.float32).eval()
    replies = []
    for question, page, _, _ in qa:
        msgs = [{"role": "system", "content": "Answer only from the page. Reply with the answer only."},
                {"role": "user", "content": f"Page:\n{texts[page]}\n\nQuestion: {question}"}]
        inputs = tok.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt", return_dict=True)
        out = model.generate(**inputs, max_new_tokens=30, do_sample=False, pad_token_id=tok.eos_token_id)
        replies.append(tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip())
    return replies


def answer_from_image(qa):
    processor, model = load_vlm(VLM_MEDIUM)
    return [ask(processor, model, Image.open(pages()[page]).convert("RGB"),
                q + " Reply with the answer only.") for q, page, _, _ in qa]


def main():
    set_threads()
    qa = json.loads((SAMPLES / "report_qa.json").read_text())
    questions = [row[0] for row in qa]
    start = time.perf_counter()
    texts = [pytesseract.image_to_string(Image.open(p)) for p in pages()]
    print(f"OCR of {len(texts)} pages: {(time.perf_counter() - start) / len(texts):.1f} s per page")
    text_rank = rank_text(texts, questions)
    clip_rank = rank_clip(questions)
    late_rank = rank_late(questions)
    print(f"\n{'retriever, recall@1':22}" + "".join(f"{k:>{len(k) + 3}}" for k in KINDS) + "   all    MRR")
    report("OCR text + bge", text_rank, qa)
    report("CLIP page image", clip_rank, qa)
    report("ColSmol late inter.", late_rank, qa)
    report("RRF text + late", rrf(text_rank, late_rank), qa)

    if "--answer" in sys.argv:
        print("\nAnswering with the correct page given (tests reading, not retrieval)")
        for name, replies in [("OCR text + Qwen2.5-0.5B", answer_from_text(texts, qa)),
                              ("page image + SmolVLM-500M", answer_from_image(qa))]:
            marks = [correct(a, r) for r, (_, _, a, _) in zip(replies, qa)]
            by_kind = ", ".join(f"{k} {sum(m for m, row in zip(marks, qa) if row[3] == k)}/"
                                f"{sum(row[3] == k for row in qa)}" for k in KINDS)
            print(f"{name:28} {sum(marks)}/{len(qa)}  ({by_kind})")
            for r, (q, _, a, _), m in zip(replies, qa, marks):
                if not m:
                    print(f"     miss: {q} expected {a!r}, got {r[:60]!r}")


if __name__ == "__main__":
    assert correct("comet", "Comet.") and not correct("comet", "Atlas Beacon Comet Delta")
    assert correct("sep", "September") and correct("18800", "18,800 kWh") and not correct("6000", "4500 6000")
    main()
