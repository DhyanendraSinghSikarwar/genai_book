"""Deterministic checks. Cheap, repeatable, and the first thing to write."""
import json
import re
from collections import Counter


def normalise(text):
    return re.sub(r"[^a-z0-9 ]", " ", text.lower()).split()


def token_f1(output, reference):
    a, b = Counter(normalise(output)), Counter(normalise(reference))
    same = sum((a & b).values())
    if not same:
        return 0.0
    p, r = same / sum(a.values()), same / sum(b.values())
    return 2 * p * r / (p + r)


def has_value(output, value):
    """Whole-word match: '24' must not match '2024'."""
    return re.search(rf"\b{re.escape(value.lower())}\b", output.lower()) is not None


def valid_json(output, required):
    try:
        data = json.loads(output)
    except json.JSONDecodeError:
        return False
    return isinstance(data, dict) and all(isinstance(data.get(k), t) for k, t in required.items())


def citations_exist(output, retrieved_ids):
    cited = re.findall(r"\[([a-z0-9-]+#\d+)\]", output)
    return bool(cited) and set(cited) <= set(retrieved_ids)


if __name__ == "__main__":
    good = "Employees get 24 days of leave [leave-2026#0]."
    bad = "The 2024 policy gives 18 days [leave-1999#4]."
    ref = "Employees get 24 days of annual leave."
    for name, out in [("good", good), ("bad", bad)]:
        print(name, "f1", round(token_f1(out, ref), 2), "value", has_value(out, "24"),
              "citation", citations_exist(out, ["leave-2026#0"]))
    print("json", valid_json('{"answer": "yes", "score": 1}', {"answer": str, "score": int}),
          valid_json("Sure! {}", {"answer": str}))
