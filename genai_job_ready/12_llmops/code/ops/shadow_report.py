"""Compare what users saw with what the shadow release would have said."""
from app import ledger

SQL = """SELECT s.release AS shadow_release, v.question, v.outcome AS served, s.outcome AS shadow,
 v.answer AS served_answer, s.answer AS shadow_answer, v.output_tokens AS served_out,
 s.output_tokens AS shadow_out, v.latency_ms AS served_ms, s.latency_ms AS shadow_ms
FROM requests s JOIN requests v ON s.question = v.question AND s.user_hash = v.user_hash
 AND s.route='shadow' AND v.route!='shadow' AND ABS(s.ts - v.ts) < 600
GROUP BY s.request_id"""


def main():
    pairs = ledger.rows(SQL)
    if not pairs:
        print("no shadow traffic")
        return
    n = len(pairs)
    diff = [p for p in pairs if p["served_answer"] != p["shadow_answer"]]
    print(f"pairs={n} different_answers={len(diff)}")
    for key in ("served", "shadow"):
        out = [p[key] for p in pairs]
        print(f"{key}: " + ", ".join(f"{o}={out.count(o)}" for o in sorted(set(out)))
              + f"; mean output tokens={sum(p[key + '_out'] for p in pairs) / n:.1f}"
              + f"; mean ms={sum(p[key + '_ms'] for p in pairs) / n:.0f}")
    for p in diff[:2]:
        print("\nQ:", p["question"], "\n served:", p["served_answer"], "\n shadow:", p["shadow_answer"])


if __name__ == "__main__":
    main()
