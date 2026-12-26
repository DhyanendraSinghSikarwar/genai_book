"""Fit a conversation into a context window, then test where a fact is easiest to find."""
import torch

from models import SMALL, chat_ids, load

tok, model = load(SMALL)


def count(messages):
    return len(tok.apply_chat_template(messages, add_generation_prompt=True, return_dict=True)["input_ids"])


def fit(system, history, question, window, reserve_output):
    """Keep the system prompt and question; drop the oldest turns until the rest fits."""
    budget = window - reserve_output
    kept = list(history)
    while True:
        messages = [system, *kept, question]
        if count(messages) <= budget:
            return messages, len(history) - len(kept)
        if not kept:
            raise ValueError("system prompt and question alone exceed the budget")
        kept = kept[2:]                                # remove one user+assistant pair


system = {"role": "system", "content": "You are an HR assistant."}
history = []
for i in range(20):
    history += [{"role": "user", "content": f"Question {i} about the travel policy?"},
                {"role": "assistant", "content": f"Answer {i}: claims are filed within 30 days."}]
question = {"role": "user", "content": "And for international travel?"}
messages, dropped = fit(system, history, question, window=300, reserve_output=100)
print(f"full history {count([system, *history, question])} tokens; after trimming "
      f"{count(messages)} tokens, dropped {dropped} old messages")

# Position test: one fact hidden among filler lines.
codes = ["ZX41", "QM87", "LP23", "TR65", "BN19", "KD52"]
filler = [f"Room {i} is cleaned every week by the facilities team." for i in range(150)]
print("\nfact position -> correct answers out of", len(codes))
for label, place in [("start", 0), ("middle", 75), ("end", 150)]:
    right = 0
    for code in codes:
        lines = filler.copy()
        lines.insert(place, f"The access code for the server room is {code}.")
        ids = chat_ids(tok, "\n".join(lines) + "\n\nWhat is the access code for the server room?")
        with torch.no_grad():
            out = model.generate(**ids, max_new_tokens=20, do_sample=False, pad_token_id=tok.eos_token_id)
        right += code in tok.decode(out[0][ids["input_ids"].shape[1]:])
    print(f"  {label:6} {right}/{len(codes)}   (prompt {ids['input_ids'].shape[1]} tokens)")
