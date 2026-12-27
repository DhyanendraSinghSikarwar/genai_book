"""CLIP-style embeddings: zero-shot classification and text-to-image search.

    python -B ex03_clip.py
"""
import time
from functools import lru_cache

import torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

from common import CLIP_MODEL, SAMPLES, set_threads
from metrics import recall_at_k, reciprocal_rank

KINDS = ["bar chart", "pie chart", "line chart", "table", "invoice", "stop sign"]
QUERIES = {"a bill that asks for payment": "invoice", "shares of a whole shown as slices": "pie chart",
           "a trend over time": "line chart", "comparing amounts with columns": "bar chart",
           "rows and columns of numbers": "table", "a road sign telling drivers to halt": "stop sign"}


@lru_cache
def clip():
    return CLIPModel.from_pretrained(CLIP_MODEL).eval(), CLIPProcessor.from_pretrained(CLIP_MODEL)


def unit(x):
    x = getattr(x, "pooler_output", x)            # transformers 5 returns an object
    return x / x.norm(dim=-1, keepdim=True)


@torch.no_grad()
def embed_images(paths):
    model, processor = clip()
    images = [Image.open(p).convert("RGB") for p in paths]
    return unit(model.get_image_features(**processor(images=images, return_tensors="pt")))


@torch.no_grad()
def embed_texts(texts):
    model, processor = clip()
    return unit(model.get_text_features(**processor(text=list(texts), return_tensors="pt", padding=True,
                                                    truncation=True)))


def main():
    set_threads()
    paths = sorted(SAMPLES.glob("pic_*.png"))
    labels = [p.stem.split("_")[1].replace("-", " ") for p in paths]
    start = time.perf_counter()
    images = embed_images(paths)
    print(f"{len(paths)} images embedded in {time.perf_counter() - start:.1f} s, size {images.shape[1]}")

    for template in ("{}", "a picture of a {}", "a simple computer drawing of a {}"):
        scores = images @ embed_texts([template.format(k) for k in KINDS]).T
        right = sum(KINDS[i] == label for i, label in zip(scores.argmax(1).tolist(), labels))
        print(f"zero-shot with template {template!r:38} {right}/{len(labels)} correct")

    r1 = r3 = mrr = 0.0
    for (query, kind), q in zip(QUERIES.items(), embed_texts(QUERIES)):
        ranked = (images @ q).argsort(descending=True).tolist()
        relevant = {i for i, label in enumerate(labels) if label == kind}
        r1 += bool(set(ranked[:1]) & relevant)
        r3 += recall_at_k(ranked, relevant, 3)
        mrr += reciprocal_rank(ranked, relevant)
        print(f"  {query!r:40} top 3: {[labels[i] for i in ranked[:3]]}")
    n = len(QUERIES)
    print(f"search: top-1 correct {r1 / n:.2f}, recall@3 {r3 / n:.2f}, MRR {mrr / n:.2f}")


if __name__ == "__main__":
    main()
