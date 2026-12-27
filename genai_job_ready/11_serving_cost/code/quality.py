"""A tiny fixed check against a running server: 20 questions with a known answer word,
and two generation tasks to read the draft statistics. Far too small to certify a model."""
import json
import sys

import httpx

QA = [("What is the capital of France?", "paris"), ("What is the capital of Japan?", "tokyo"),
      ("What is 7 plus 5?", "12"), ("What colour is a ripe banana?", "yellow"),
      ("How many days are in a week?", "7|seven"), ("What is the capital of India?", "delhi"),
      ("What gas do plants take in?", "carbon"), ("Which planet is known as the red planet?", "mars"),
      ("What is the opposite of hot?", "cold"), ("How many legs does a spider have?", "8|eight"),
      ("What is the capital of Italy?", "rome"), ("What is frozen water called?", "ice"),
      ("What is 9 times 3?", "27"), ("Who wrote Romeo and Juliet?", "shakespeare"),
      ("What is the largest ocean?", "pacific"), ("What language is spoken in Brazil?", "portuguese"),
      ("What is the capital of Egypt?", "cairo"), ("How many months are in a year?", "12|twelve"),
      ("What do bees make?", "honey"), ("What is the chemical symbol for water?", "h2o|h₂o")]
TASKS = {
    "open": "Explain why the sky is blue.",
    "copy": "Repeat this text exactly: The invoice number is INV-2291, the amount is 4,500 rupees, "
            "the due date is 15 January, and the vendor is Acme Office Supplies.",
}


def ask(client, text, max_tokens):
    r = client.post("/v1/chat/completions", json={
        "messages": [{"role": "user", "content": text}], "max_tokens": max_tokens,
        "temperature": 0, "cache_prompt": False})
    r.raise_for_status()
    return r.json()


if __name__ == "__main__":
    url, mode = sys.argv[1], sys.argv[2]
    with httpx.Client(base_url=url, timeout=300, trust_env=False) as client:
        if mode == "qa":
            right = sum(any(w in ask(client, q, 30)["choices"][0]["message"]["content"].lower()
                            for w in a.split("|")) for q, a in QA)
            print(json.dumps({"qa_correct": right, "of": len(QA)}))
        else:
            for name, text in TASKS.items():
                data = ask(client, text, 64)
                t = data["timings"]
                print(json.dumps({"task": name, "tokens": t["predicted_n"],
                                  "decode_ms": round(t["predicted_ms"]),
                                  "drafted": t.get("draft_n", 0), "accepted": t.get("draft_n_accepted", 0)}))
