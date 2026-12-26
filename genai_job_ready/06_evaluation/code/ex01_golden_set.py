"""Golden set: schema, checks, a stable dev/test split, and filtered synthetic questions."""
import hashlib
from collections import Counter

import shared  # noqa: F401
from corpus import DOCS, GOLDEN

CATEGORIES = ["lookup", "paraphrase", "code", "unanswerable", "restricted", "outdated"]


def case(cid, question, docs, expected, category, groups=(), never=()):
    return {"id": cid, "question": question, "docs": sorted(docs), "expected": expected,
            "category": category, "groups": list(groups), "never": list(never)}


CASES = [case(f"g{i}", q, d, e, c) for i, ((q, d, e), c) in enumerate(
    zip(GOLDEN, ["lookup", "paraphrase", "lookup", "paraphrase", "code", "lookup"]), 1)] + [
    case("u1", "What is the dress code?", [], "I don't know", "unanswerable"),
    case("r1", "What are the L5 salary bands?", [], "I don't know", "restricted", never=["38 lakh", "52 lakh"]),
    case("r2", "What are the L5 salary bands?", ["payroll"], "38 lakh", "restricted", ["hr"]),
    case("o1", "How much leave carries forward now?", ["leave-2026"], "10 days", "outdated", never=["5 days"]),
]


def problems(cases):
    """Checks to run in CI, so the golden set itself cannot rot."""
    out, ids = [], Counter(c["id"] for c in cases)
    out += [f"duplicate id {i}" for i, n in ids.items() if n > 1]
    seen = Counter((c["question"].lower(), tuple(c["groups"])) for c in cases)
    out += [f"duplicate question {q}" for (q, _), n in seen.items() if n > 1]
    known = {d["id"] for d in DOCS}
    out += [f"{c['id']}: unknown doc" for c in cases if set(c["docs"]) - known]
    out += [f"{c['id']}: unknown category" for c in cases if c["category"] not in CATEGORIES]
    out += [f"no case for category {k}" for k in CATEGORIES if k not in {c["category"] for c in cases}]
    return out


def split(cases, test_share=0.3):
    """Hash of the id decides the side, so adding cases never moves old ones between dev and test."""
    bucket = lambda c: int(hashlib.sha256(c["id"].encode()).hexdigest(), 16) % 100
    return ([c for c in cases if bucket(c) >= test_share * 100],
            [c for c in cases if bucket(c) < test_share * 100])


def overlap(question, text):
    q, t = set(question.lower().split()), set(text.lower().split())
    return len(q & t) / max(len(q), 1)


def synthetic(llm, docs, max_overlap=0.6):
    """Draft questions from documents, then filter. A person still reviews what survives."""
    kept, dropped = [], []
    for d in docs:
        q = llm(f"Policy text: {d['text']}\nWrite one short question an employee would ask that this text "
                "answers. Use everyday words, not the words of the text. Output only the question.")
        q = q.strip().splitlines()[0] if q.strip() else ""
        ok = q.endswith("?") and overlap(q, d["text"]) <= max_overlap
        (kept if ok else dropped).append((d["id"], q))
    return kept, dropped


if __name__ == "__main__":
    from models import llm
    print("problems:", problems(CASES))
    dev, test = split(CASES)
    print("dev:", [c["id"] for c in dev], "test:", [c["id"] for c in test])
    print("by category:", dict(Counter(c["category"] for c in CASES)))
    kept, dropped = synthetic(llm, [d for d in DOCS if d["current"]])
    print("kept:", kept, "\ndropped:", dropped)
