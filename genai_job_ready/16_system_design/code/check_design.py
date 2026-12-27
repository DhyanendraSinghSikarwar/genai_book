"""Structural checks for a project P16 design document. It cannot judge whether the
design is good; use the rubric in project_P16.md for that.

    python check_design.py path/to/design.md
"""
import re
import sys
from pathlib import Path

SECTIONS = ["Requirements", "Out of scope", "Assumptions", "Data", "Success metrics",
            "Evaluation", "Capacity and cost", "Architecture", "Model choice", "Retrieval",
            "Agents", "Guardrails", "Latency budget", "Failure modes", "Rollout",
            "Monitoring", "Alternatives rejected", "Open questions"]


def sections(text):
    parts = re.split(r"^##\s+(?:\d+\.?\s+)?(.+?)\s*$", text, flags=re.M)
    return {name.lower(): body for name, body in zip(parts[1::2], parts[2::2])}


def problems(text):
    found = sections(text)
    out = [f"missing or empty section: {s}" for s in SECTIONS if not found.get(s.lower(), "").strip()]

    def body(name):
        return found.get(name.lower(), "")

    if "```mermaid" not in body("Architecture"):
        out.append("Architecture needs a mermaid diagram")
    if "p95" not in body("Latency budget"):
        out.append("Latency budget needs a p95 target")
    if not re.search(r"\d", body("Capacity and cost")) or "|" not in body("Capacity and cost"):
        out.append("Capacity and cost needs a table with numbers")
    if not re.search(r"roll\s?back", body("Rollout"), re.I) or not re.search(r"\d", body("Rollout")):
        out.append("Rollout needs a rollback rule with a number")
    if body("Failure modes").count("\n|") < 7:  # header, rule, at least five rows
        out.append("Failure modes needs a table with at least 5 rows")
    return out


if __name__ == "__main__":
    issues = problems(Path(sys.argv[1]).read_text())
    print("\n".join(issues) or "structure OK")
    sys.exit(1 if issues else 0)
