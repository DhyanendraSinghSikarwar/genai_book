"""A small "did we break something else?" check: general questions and ordinary English."""
import re

import torch

import common as c

GENERAL = [
    ("What is the capital of France?", "paris"), ("What is the capital of Japan?", "tokyo"),
    ("What is 7 plus 5?", "12"), ("What colour is a clear daytime sky?", "blue"),
    ("How many days are in a week?", "7|seven"), ("What is the opposite of hot?", "cold"),
    ("Which planet do we live on?", "earth"), ("What do bees make?", "honey"),
    ("What is frozen water called?", "ice"), ("How many legs does a spider have?", "8|eight"),
    ("What language is mostly spoken in Brazil?", "portuguese"), ("What is 9 times 3?", "27"),
]
PARAGRAPHS = [
    "The library opens at nine in the morning. Visitors can borrow up to five books for three weeks, "
    "and a small fee is charged when a book comes back late.",
    "Rain is expected across the north of the country tomorrow, while the south stays dry and warm. "
    "Drivers are advised to allow extra time for their journeys.",
    "To make the soup, fry the onion until soft, add the vegetables and water, and let everything "
    "simmer for half an hour before blending.",
]


@torch.no_grad()
def general_questions(model):
    replies = c.generate(model, [[{"role": "user", "content": q}] for q, _ in GENERAL], max_new_tokens=30)
    # Whole words only: plain substring matching would accept "ice" inside "service" or "8" inside "18".
    right = sum(bool(re.search(rf"\b(?:{answer})\b", r.lower())) for r, (_, answer) in zip(replies, GENERAL))
    return right, replies


@torch.no_grad()
def perplexity(model, texts):
    """exp(average loss per predicted token). Lower means the model finds the text less surprising."""
    model.eval()
    tok, total, count = c.tokenizer(), 0.0, 0
    for text in texts:
        ids = torch.tensor([tok(text)["input_ids"]])
        total += model(input_ids=ids, labels=ids, use_cache=False).loss.item() * (ids.shape[1] - 1)
        count += ids.shape[1] - 1
    return float(torch.exp(torch.tensor(total / count)))
