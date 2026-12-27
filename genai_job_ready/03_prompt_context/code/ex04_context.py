"""Token budget, ordering, tool-result trimming and two ways to shrink history."""
import json
import re

from common import chat, count_tokens


def budget(window, output_reserve, parts):
    """Keep parts by priority (lower number = more important) until the input budget is full."""
    room, kept, dropped = window - output_reserve, [], []
    for name, priority, text in sorted(parts, key=lambda p: p[1]):
        size = count_tokens(text)
        if size <= room:
            room -= size
            kept.append(name)
        elif priority == 0:
            raise ValueError(f"required part {name!r} does not fit")
        else:
            dropped.append(name)
    return kept, dropped, window - output_reserve - room


def edges_first(chunks):
    """Best-ranked chunks at the start and end, weakest in the middle."""
    return chunks[::2] + chunks[1::2][::-1]


def trim_tool_result(rows, keep_fields, max_rows=3):
    shown = [{k: r[k] for k in keep_fields} for r in rows[:max_rows]]
    note = f" ({len(rows) - max_rows} more rows not shown)" if len(rows) > max_rows else ""
    return json.dumps(shown) + note


FACTS = {"order number": "A-55812", "city": "Pune", "refund amount": "1,480", "email": "ravi@example.com",
         "deadline": "14 January", "replacement colour": "green"}
TURNS = [
    "Hi, my order number is A-55812 and the lamp arrived cracked.",
    "I live in Pune, so please do not suggest visiting your Delhi store.",
    "Honestly the packaging was poor and I am quite annoyed about it.",
    "The amount I expect back is 1,480 rupees if you cannot replace it.",
    "Send everything to ravi@example.com, not to my old address.",
    "I also want to say the delivery person was polite.",
    "I need this solved before 14 January because it is a gift.",
    "If you replace it, I would like the green one this time.",
    "By the way your app crashed twice while I was writing this.",
    "Okay, what happens next?",
]


def kept_facts(text):
    return [k for k, v in FACTS.items() if v.lower() in text.lower()]


def summarise(turns, max_new_tokens=110):
    prompt = ("Summarise this customer's messages for the next agent. Keep every number, name, date, place, "
              "email and preference exactly as written. Use short bullets.\n\n" + "\n".join(turns))
    return chat([{"role": "user", "content": prompt}], max_new_tokens)


def extract_state(turns):
    """Structured state built by code patterns: cheap and exact, but only for what you planned."""
    text = " ".join(turns)
    patterns = {"order number": r"\b[A-Z]-\d{5}\b", "email": r"[\w.]+@[\w.]+\w",
                "deadline": r"\b\d{1,2} (?:January|February|March)\b", "refund amount": r"\b[\d,]+(?= rupees)"}
    return {k: m.group(0) for k, p in patterns.items() if (m := re.search(p, text))}


if __name__ == "__main__":
    parts = [("system", 0, "You are a support assistant. " * 10), ("question", 0, "Where is my refund?"),
             ("policy chunk 1", 1, "Refunds take five working days. " * 30),
             ("old history", 3, "Earlier chat line. " * 200), ("policy chunk 2", 2, "Gift cards differ. " * 30)]
    print("budget:", budget(window=700, output_reserve=150, parts=parts))
    print("order:", edges_first(["c1", "c2", "c3", "c4", "c5"]))

    rows = [{"id": i, "status": "shipped", "amount": 100 + i, "internal_note": "x" * 80, "warehouse": "W7"}
            for i in range(20)]
    full, small = json.dumps(rows), trim_tool_result(rows, ["id", "status", "amount"])
    print(f"tool result: {count_tokens(full)} -> {count_tokens(small)} tokens")

    history = "\n".join(TURNS)
    last3 = "\n".join(TURNS[-3:])
    summary = summarise(TURNS[:-3])
    state = extract_state(TURNS[:-3])
    for name, text in [("full history", history), ("last 3 turns only", last3),
                       ("summary + last 3", summary + "\n" + last3),
                       ("code state + last 3", json.dumps(state) + "\n" + last3)]:
        kept = kept_facts(text)
        lost = sorted(set(FACTS) - set(kept))
        print(f"{name:20s} {count_tokens(text):4d} tokens, facts {len(kept)}/{len(FACTS)}, lost {lost}")
    print("--- summary written by the model\n" + summary)
