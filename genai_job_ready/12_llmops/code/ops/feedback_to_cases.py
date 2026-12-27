"""Turn thumbs-down requests into review cases in chapter 6's golden-set shape."""
import json
import sys

from app import ledger

SQL = """SELECT r.request_id, r.trace_id, r.release, r.question, r.answer, f.reason
FROM feedback f JOIN requests r USING(request_id) WHERE f.rating < 0 ORDER BY f.ts"""


def candidates():
    seen, out = set(), []
    for r in ledger.rows(SQL):
        key = r["question"].lower().strip()
        if key in seen:
            continue
        seen.add(key)
        out.append({"id": "fb-" + r["request_id"][:8], "question": r["question"], "expected": None,
                    "tags": ["from-feedback"], "status": "needs_review",
                    "observed": {"answer": r["answer"], "release": r["release"],
                                 "trace_id": r["trace_id"], "reason": r["reason"]}})
    return out


if __name__ == "__main__":
    for case in candidates():
        sys.stdout.write(json.dumps(case) + "\n")
