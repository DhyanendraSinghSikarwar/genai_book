"""Temperature, top-k, top-p and min-p written by hand, then applied to a real model."""
import numpy as np
import torch

from models import SMALL, chat_ids, load


def softmax(logits):
    e = np.exp(logits - logits.max())
    return e / e.sum()


def filter_probs(logits, temperature=1.0, top_k=None, top_p=None, min_p=None):
    """Return the probabilities that the next token is drawn from."""
    if temperature == 0:                               # greedy: always the top token
        p = np.zeros_like(logits)
        p[logits.argmax()] = 1.0
        return p
    p = softmax(logits / temperature)
    keep = np.ones(len(p), dtype=bool)
    order = np.argsort(-p, kind="stable")
    if top_k:
        keep[order[top_k:]] = False
    if top_p is not None:                              # smallest set whose mass reaches top_p
        left = np.where(keep, p, 0.0)                  # renormalise what top-k left
        left = left / left.sum()
        before = np.cumsum(left[order]) - left[order]
        keep[order[before >= top_p]] = False
    if min_p is not None:                              # drop tokens far below the best one
        keep &= p >= min_p * p.max()
    p = np.where(keep, p, 0.0)
    return p / p.sum()


def sample(logits, rng, **settings):
    p = filter_probs(logits, **settings)
    return int(rng.choice(len(p), p=p))


if __name__ == "__main__":
    toy = np.log(np.array([0.50, 0.25, 0.15, 0.07, 0.03]))
    for s in [dict(), dict(temperature=0.5), dict(temperature=2.0), dict(top_k=2),
              dict(top_p=0.8), dict(min_p=0.2)]:
        print(f"{str(s):22}", filter_probs(toy, **s).round(3))

    tok, model = load(SMALL)

    def next_logits(text):
        with torch.no_grad():
            return model(**chat_ids(tok, text)).logits[0, -1].numpy().astype(np.float64)

    print("\ntokens that survive each filter (real model):")
    for question in ["What is the capital of France? One word.", "Suggest a name for a pet cat. One word."]:
        lg = next_logits(question)
        print(" ", question)
        for s in [dict(), dict(top_k=50), dict(top_p=0.9), dict(min_p=0.1), dict(temperature=1.5, top_p=0.9)]:
            p = filter_probs(lg, **s)
            print(f"    {str(s):34} kept {int((p > 0).sum()):6d}, best token {p.max():.2f}")

    print("\n8 answers each to the cat question:")
    ids = chat_ids(tok, "Suggest a name for a pet cat. Reply with the name only.")
    for temperature in (0.0, 0.7, 1.5):
        answers = []
        for seed in range(8):
            torch.manual_seed(seed)
            kwargs = dict(do_sample=False) if temperature == 0 else dict(
                do_sample=True, temperature=temperature, top_p=1.0, top_k=0)
            out = model.generate(**ids, max_new_tokens=4, pad_token_id=tok.eos_token_id, **kwargs)
            answers.append(tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True).strip())
        print(f"  temperature {temperature}: {len(set(answers))} different: {answers}")
