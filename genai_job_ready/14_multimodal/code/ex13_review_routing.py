"""Which documents can be approved without a person? Two cheap readers that must agree.

    python -B ex13_review_routing.py
No model confidence score is used: two OCR engines and format checks decide.
"""
import datetime
import json

from PIL import Image

from common import SAMPLES
from ex01_ocr_vs_vlm import FIELDS, LEVELS, rapid, rules, tesseract
from metrics import normalise


def valid(fields):
    """Format checks that need no ground truth."""
    try:
        datetime.date.fromisoformat(fields["date"])
    except ValueError:
        return False
    return bool(fields["invoice_no"]) and bool(fields["total"])


def route(a, b):
    if not valid(a):
        return "review"
    if b is not None and any(normalise(a[k]) != normalise(b[k]) for k in FIELDS):
        return "review"
    return "approve"


def main():
    data = json.loads((SAMPLES / "invoices.json").read_text())
    results = {"one reader + format checks": [], "two readers must agree": []}
    for level in LEVELS:
        for key, d in data.items():
            image = Image.open(SAMPLES / f"{key}_{level}.png").convert("RGB")
            first, second = rules(rapid(image)), rules(tesseract(image))
            wrong = any(normalise(first[k]) != normalise(d[k]) for k in FIELDS)
            results["one reader + format checks"].append((route(first, None), wrong))
            results["two readers must agree"].append((route(first, second), wrong))
    print(f"{'rule':28} {'approved':>9} {'wrong among approved':>21} {'sent to review':>15}")
    for name, rows in results.items():
        approved = [wrong for decision, wrong in rows if decision == "approve"]
        print(f"{name:28} {len(approved):6}/{len(rows)} {sum(approved):21} {len(rows) - len(approved):15}")


if __name__ == "__main__":
    main()
