"""Regression gate: compare this run with the last accepted run, case by case.

  python ex07_regression.py baseline.json current.json
Each file: {"case_id": true/false, ...}. Exit code 1 blocks the merge."""
import json
import sys

MUST_PASS = {"r1", "u1"}          # permission and refusal cases: one failure blocks, whatever the average


def gate(baseline, current, max_broken=0, approved=()):
    """Case by case. A fix elsewhere never cancels a break. `approved` = reviewed, accepted breaks."""
    reasons = []
    missing = set(baseline) - set(current)
    if missing:
        reasons.append(f"cases disappeared: {sorted(missing)}")
    critical = sorted(c for c in MUST_PASS if not current.get(c, False))
    if critical:
        reasons.append(f"critical cases failed: {critical}")
    broke = sorted(c for c in baseline if baseline[c] and c in current and not current[c] and c not in approved)
    if len(broke) > max_broken:
        fixed = sum(1 for c in baseline if not baseline[c] and current.get(c))
        reasons.append(f"newly broken: {broke} (fixed elsewhere: {fixed})")
    new_failing = sorted(c for c in current if c not in baseline and not current[c])
    if new_failing:
        reasons.append(f"new cases failing: {new_failing}")
    return reasons


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: ex07_regression.py baseline.json current.json")
    with open(sys.argv[1]) as a, open(sys.argv[2]) as b:
        reasons = gate(json.load(a), json.load(b))
    print("\n".join(reasons) or "PASS")
    sys.exit(1 if reasons else 0)
