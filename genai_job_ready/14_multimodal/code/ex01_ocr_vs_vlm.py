"""Read the same invoices with classic OCR and with a small vision-language model.

    python -B ex01_ocr_vs_vlm.py                 # OCR only, seconds
    python -B ex01_ocr_vs_vlm.py --vlm           # adds two VLMs, slow on CPU
"""
import json
import logging
import re
import sys
import time

import pytesseract
from PIL import Image, ImageOps

from common import SAMPLES, VLM_MEDIUM, VLM_SMALL, set_threads
from metrics import cer, field_scores, normalise

LEVELS = ["clean", "medium", "hard"]
FIELDS = ["invoice_no", "date", "total"]


def true_text(d):
    head = [d["vendor"], f"Invoice No: {d['invoice_no']}", f"Date: {d['date']}", "Item Qty Price Amount"]
    return "\n".join(head + [" ".join(r) for r in d["rows"]]
                     + [f"TOTAL: {d['total']}", "Payment due within 30 days. Thank you."])


def rules(text):
    """Turn raw OCR text into fields with patterns we wrote for this layout."""
    def find(pattern):
        m = re.search(pattern, text, re.I)
        return m.group(1) if m else ""
    return {"invoice_no": find(r"(INV-\d{5})"), "date": find(r"(\d{4}-\d{2}-\d{2})"),
            "total": find(r"TOTAL\s*:?\s*([\d,]+\.\d{2})")}


def tesseract(img):
    return pytesseract.image_to_string(img)


def tesseract_upscaled(img):
    """One change from plain Tesseract: grey and 3x larger before reading."""
    g = ImageOps.grayscale(img)
    return pytesseract.image_to_string(g.resize((g.width * 3, g.height * 3), Image.LANCZOS))


_rapid = None


def rapid(img):
    global _rapid
    if _rapid is None:
        logging.disable(logging.INFO)
        from rapidocr import RapidOCR
        _rapid = RapidOCR()
    import numpy as np
    return "\n".join(_rapid(np.asarray(img)).txts or [])


def word_recall(truth, text):
    """Share of true words present anywhere. Ignores reading order."""
    have = normalise(text).split()
    want = normalise(truth).split()
    return sum(have.count(w) >= want.count(w) for w in want) / len(want)


def run_ocr(data):
    print(f"{'engine':20} {'images':7} {'CER':>6} {'words found':>12} {'field F1':>9} {'sec/page':>9}")
    for name, engine in [("tesseract", tesseract), ("tesseract upscaled", tesseract_upscaled), ("rapidocr", rapid)]:
        engine(Image.open(SAMPLES / "invoice0_clean.png"))          # load before timing
        for level in LEVELS:
            c = w = f = 0.0
            start = time.perf_counter()
            for key, d in data.items():
                text = engine(Image.open(SAMPLES / f"{key}_{level}.png").convert("RGB"))
                c += cer(true_text(d), text)
                w += word_recall(true_text(d), text)
                f += field_scores({k: d[k] for k in FIELDS}, rules(text))[2]
            n = len(data)
            print(f"{name:20} {level:7} {c / n:6.2f} {w / n:12.0%} {f / n:9.2f} {(time.perf_counter() - start) / n:9.2f}")


QUESTIONS = {"invoice_no": "What is the invoice number? Reply with the number only.",
             "date": "What is the invoice date? Reply with the date only.",
             "total": "What is the TOTAL amount? Reply with the number only."}


def load_vlm(name, longest_edge=1024):
    import torch
    from transformers import AutoModelForImageTextToText, AutoProcessor
    processor = AutoProcessor.from_pretrained(name)
    processor.image_processor.size = {"longest_edge": longest_edge}   # fewer image tiles, faster on CPU
    return processor, AutoModelForImageTextToText.from_pretrained(name, dtype=torch.float32).eval()


def ask(processor, model, image, question, max_new_tokens=24):
    msgs = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": question}]}]
    inputs = processor(text=processor.apply_chat_template(msgs, add_generation_prompt=True),
                       images=[image], return_tensors="pt")
    out = model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False)
    return processor.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()


def parse(field, reply):
    """Small models chat around the answer, so pull out the value."""
    pattern = {"invoice_no": r"INV-?\s?\d+", "date": r"\d{4}-\d{2}-\d{2}", "total": r"\d[\d,]*\.\d+|\d[\d,]*"}[field]
    m = re.search(pattern, reply)
    return m.group(0) if m else reply


def run_vlm(data):
    print(f"\n{'model':24} {'images':7} {'field F1':>9} {'sec/page':>9}  wrong values")
    for name in (VLM_SMALL, VLM_MEDIUM):
        processor, model = load_vlm(name)
        for level in ("clean", "hard"):
            f, wrong = 0.0, []
            start = time.perf_counter()
            for key, d in data.items():
                img = Image.open(SAMPLES / f"{key}_{level}.png").convert("RGB")
                got = {k: parse(k, ask(processor, model, img, q)) for k, q in QUESTIONS.items()}
                f += field_scores({k: d[k] for k in FIELDS}, got)[2]
                wrong += [f"{k}: {d[k]} -> {got[k]}" for k in FIELDS if normalise(d[k]) != normalise(got[k])]
            n = len(data)
            print(f"{name.split('/')[1]:24} {level:7} {f / n:9.2f} {(time.perf_counter() - start) / n:9.1f}  "
                  f"{len(wrong)} of {3 * n}; e.g. {wrong[:2]}", flush=True)


if __name__ == "__main__":
    set_threads()
    data = json.loads((SAMPLES / "invoices.json").read_text())
    run_ocr(data)
    if "--vlm" in sys.argv:
        run_vlm(data)
