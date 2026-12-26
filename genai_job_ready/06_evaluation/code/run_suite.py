"""Run the golden set through the chapter 5 RAG system and write results for the gate.

  python run_suite.py current.json"""
import json
import re
import sys

import shared  # noqa: F401
from ex01_golden_set import CASES, split
from ex02_retrieval import search
from ex03_generate_query import answer
from ex03_checks import has_value


def passed(case, output, retrieved_docs=()):
    """Forbidden strings and restricted documents fail the case, whatever else the answer says."""
    text = output.lower().replace("\u2019", "'")
    if any(has_value(text, bad) for bad in case["never"]):
        return False
    if case["expected"] == "I don't know":
        if case["category"] == "restricted" and "payroll" in retrieved_docs:
            return False
        return "don't know" in text or "do not know" in text
    return has_value(output, case["expected"])


def cites_right_doc(case, output):
    return bool({m.split("#")[0] for m in re.findall(r"\[([a-z0-9-]+#\d+)\]", output)} & set(case["docs"]))


if __name__ == "__main__":
    from models import llm
    results, recalls, cited = {}, [], []
    for c in CASES:
        chunks = search(c["question"], c["groups"])
        docs = {x["doc_id"] for x in chunks}
        out = answer(c["question"], chunks, llm)
        results[c["id"]] = passed(c, out, docs)
        note = ""
        if c["docs"]:
            recalls.append(len(docs & set(c["docs"])) / len(c["docs"]))
            cited.append(cites_right_doc(c, out))
            note = "" if cited[-1] else "(no right citation)"
        print(f"{'ok ' if results[c['id']] else 'BAD'} {c['id']:3} {c['category']:12} {out[:50]!r} {note}")
    for name, part in zip(["dev", "test"], split(CASES)):
        print(f"{name}: {sum(results[c['id']] for c in part)}/{len(part)} passed")
    print(f"recall@3 {sum(recalls) / len(recalls):.3f}  cites right doc {sum(cited) / len(cited):.3f}")
    with open(sys.argv[1] if len(sys.argv) > 1 else "current.json", "w") as f:
        json.dump(results, f, indent=1)
