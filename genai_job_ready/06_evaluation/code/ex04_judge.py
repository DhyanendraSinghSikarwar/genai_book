"""LLM-as-judge: a narrow pass/fail rubric, then calibration against human labels."""
import json
import re

import shared  # noqa: F401

SOURCE = ("Employees get 24 days of paid annual leave each calendar year. Unused annual leave of up to "
          "10 days carries forward. Sick leave is 12 days. A medical certificate is needed for sick leave "
          "longer than 2 days.")

# (answer, human label: is every claim supported by SOURCE?)  Labels written by the author.
LABELLED = [
    ("You get 24 days of annual leave.", True),
    ("Up to 10 unused days carry forward.", True),
    ("Sick leave is 12 days a year.", True),
    ("A certificate is needed if sick leave is longer than 2 days.", True),
    ("Annual leave is 24 days and sick leave is 12 days.", True),
    ("For 3 days of sick leave you need a medical certificate.", True),
    ("Leave that is not used can partly be carried forward.", True),
    ("You get 30 days of annual leave.", False),
    ("All unused leave carries forward.", False),
    ("Sick leave is 24 days.", False),
    ("A certificate is needed for any sick leave.", False),
    ("You get 24 days of annual leave and can encash the rest.", False),
    ("Maternity leave is 26 weeks.", False),
    ("Unused leave of up to 10 days is paid out in cash.", False),
]

PROMPTS = {
    "plain": "Source: {source}\nAnswer: {answer}\nIs every claim in the answer supported by the source? "
             "Reply yes or no.",
    "rubric": "You check answers against a source.\nSource: {source}\nAnswer: {answer}\n"
              "Fail the answer if any number, condition or fact is missing from the source or differs from it.\n"
              'Reply with JSON only: {{"reason": "<short>", "pass": true or false}}',
}


def parse_verdict(reply):
    """Returns True, False, or None when the reply cannot be read. Never guess on None."""
    match = re.search(r"\{.*\}", reply, re.S)
    if match:
        try:
            value = json.loads(match.group()).get("pass")
            return value if isinstance(value, bool) else None
        except json.JSONDecodeError:
            return None
    word = re.sub(r"[^a-z]", "", reply.lower())          # the whole reply must be yes or no
    return True if word == "yes" else False if word == "no" else None


def judge(llm, answer, prompt="rubric", source=SOURCE):
    return parse_verdict(llm(PROMPTS[prompt].format(source=source, answer=answer), max_tokens=60))


def agreement(human, machine):
    """Positive = 'supported'. TNR is the share of bad answers the judge catches."""
    pairs = [(h, m) for h, m in zip(human, machine) if m is not None]
    tp = sum(h and m for h, m in pairs)
    tn = sum(not h and not m for h, m in pairs)
    fp = sum(not h and m for h, m in pairs)
    fn = sum(h and not m for h, m in pairs)
    n = len(pairs)
    if n == 0:
        return {"n": 0, "unreadable": len(human), "coverage": 0.0}
    po = (tp + tn) / n
    pe = ((tp + fp) * (tp + fn) + (tn + fn) * (tn + fp)) / n**2
    return {"n": n, "unreadable": len(human) - n, "coverage": round(n / len(human), 3), "accuracy": round(po, 3),
            "tpr": round(tp / (tp + fn), 3) if tp + fn else None,
            "tnr": round(tn / (tn + fp), 3) if tn + fp else None,
            "kappa": round((po - pe) / (1 - pe), 3) if pe != 1 else None}


def corrected_pass_rate(observed, tpr, tnr):
    """Estimate the true pass rate from a biased judge (Rogan-Gladen correction)."""
    if tpr + tnr <= 1:
        raise ValueError("judge is no better than chance")
    return min(max((observed + tnr - 1) / (tpr + tnr - 1), 0.0), 1.0)


def parse_choice(reply):
    """'1' or '2' if exactly one of them appears, else None. Models write 'Answer 2', not '2'."""
    found = set(re.findall(r"\b[12]\b", reply))
    return found.pop() if len(found) == 1 else None


def compare(llm, question, a, b):
    """Pairwise judging in both orders. 'tie' = the choice followed the position, not the content."""
    ask = lambda x, y: parse_choice(llm(f"Question: {question}\nAnswer 1: {x}\nAnswer 2: {y}\n"
                                        "Which answer is better? Reply 1 or 2.", max_tokens=10))
    first, second = ask(a, b), ask(b, a)
    if first is None or second is None:
        return "unreadable"
    if (first, second) == ("1", "2"):
        return "A"
    if (first, second) == ("2", "1"):
        return "B"
    return "tie"


if __name__ == "__main__":
    from models import llm
    human = [label for _, label in LABELLED]
    for name in PROMPTS:
        machine = [judge(llm, a, name) for a, _ in LABELLED]
        print(name, agreement(human, machine))
    print("always-yes judge", agreement(human, [True] * len(human)))
    print("corrected pass rate, observed 0.80, tpr 0.9, tnr 0.7:", round(corrected_pass_rate(0.8, 0.9, 0.7), 3))
    print("pairwise close:", compare(llm, "How much sick leave?", "12 days.", "Sick leave is 12 days a year."))
    print("pairwise clear:", compare(llm, "How much sick leave?", "Sick leave is 12 days a year.", "99 days."))
