"""A cascade measured: embedding classifier first, LLM only when the first is unsure.

40 made-up support messages, 4 categories. Cheap tier: bge-small similarity to a one-line
description of each category (margin = best minus second). Expensive tier: Qwen2.5-1.5B-Instruct.
An earlier version used a 360M LLM as the cheap tier: it answered "billing" for all 40.
"""
import time

import torch
from sentence_transformers import SentenceTransformer
from transformers import AutoModelForCausalLM, AutoTokenizer

torch.set_num_threads(2)  # more threads than free cores makes CPU timings far worse
SMALL, LARGE = "BAAI/bge-small-en-v1.5", "Qwen/Qwen2.5-1.5B-Instruct"
LABELS = ["billing", "login", "delivery", "other"]

GUIDE = ("Sort a customer message into one category.\n"
         "billing = money: charges, refunds, invoices, payment.\n"
         "login = signing in: password, codes, locked account.\n"
         "delivery = parcels: shipping, courier, tracking, address.\n"
         "other = anything else.")

DATA = [  # (message, label). Even rows choose the threshold; odd rows report the result.
    ("I was charged twice for one order.", "billing"), ("The invoice shows the wrong tax amount.", "billing"),
    ("Please refund my last payment.", "billing"), ("Why did my subscription price go up?", "billing"),
    ("My card was debited but the order failed.", "billing"), ("I need a receipt for March.", "billing"),
    ("The discount code was not applied to my total.", "billing"), ("Cancel the auto renewal and return the fee.", "billing"),
    ("You took money after I closed the plan.", "billing"), ("Can I pay by bank transfer next month?", "billing"),
    ("I forgot my password.", "login"), ("The one time code never arrives on my phone.", "login"),
    ("My account is locked after three tries.", "login"), ("I cannot sign in on the mobile app.", "login"),
    ("The reset link says it has expired.", "login"), ("Change the email I use to sign in.", "login"),
    ("The page loops back to the sign in screen.", "login"), ("Two factor setup fails with an error.", "login"),
    ("It says my username does not exist.", "login"), ("Someone else seems to be using my account.", "login"),
    ("My parcel has not arrived yet.", "delivery"), ("The courier left the box at the wrong house.", "delivery"),
    ("Can you change the shipping address?", "delivery"), ("Tracking has not moved for six days.", "delivery"),
    ("The package came crushed and wet.", "delivery"), ("Only half of my items were in the box.", "delivery"),
    ("When will order 5521 reach Pune?", "delivery"), ("I want to collect it from your store instead.", "delivery"),
    ("The driver marked it delivered but nothing is here.", "delivery"), ("Ship it after the twentieth, I am away.", "delivery"),
    ("Do you have this shoe in size nine?", "other"), ("What are your office hours?", "other"),
    ("I love the new design of the site.", "other"), ("Are you hiring data engineers?", "other"),
    ("How do I wash the wool jacket?", "other"), ("Can your product export to Excel?", "other"),
    ("Please stop sending me marketing emails.", "other"), ("Is the warranty valid outside India?", "other"),
    ("Who won the match yesterday?", "other"), ("Which plan suits a team of five?", "other"),
]


def run_small():
    model = SentenceTransformer(SMALL)
    labels = model.encode([line for line in GUIDE.split("\n")[1:]], normalize_embeddings=True)
    model.encode("warm up")
    out, start = [], time.perf_counter()
    for message, _ in DATA:  # one at a time, as requests arrive
        sims = labels @ model.encode(message, normalize_embeddings=True)
        order = sims.argsort()[::-1]
        out.append((LABELS[order[0]], float(sims[order[0]] - sims[order[1]])))
    return out, (time.perf_counter() - start) / len(DATA)


@torch.inference_mode()
def classify(tok, model, message):
    """Score each label by its log-probability as the answer."""
    prompt = tok.apply_chat_template(
        [{"role": "user", "content": f"{GUIDE}\nMessage: {message}\nReply with one word: the category."}],
        add_generation_prompt=True, tokenize=False)
    base = tok(prompt, return_tensors="pt", add_special_tokens=False).input_ids
    scores = []
    for label in LABELS:
        extra = tok(label, return_tensors="pt", add_special_tokens=False).input_ids
        logp = model(torch.cat([base, extra], dim=1)).logits[0, base.shape[1] - 1:-1].float().log_softmax(-1)
        scores.append(logp.gather(1, extra[0, :, None]).sum().item())
    return LABELS[max(range(len(LABELS)), key=scores.__getitem__)]


def run_large():
    tok = AutoTokenizer.from_pretrained(LARGE)
    model = AutoModelForCausalLM.from_pretrained(LARGE, dtype=torch.bfloat16).eval()  # half the memory
    classify(tok, model, "warm up")
    start = time.perf_counter()
    out = [classify(tok, model, message) for message, _ in DATA]
    return out, (time.perf_counter() - start) / len(DATA)


if __name__ == "__main__":
    small, t_small = run_small()
    large, t_large = run_large()
    tune, test = range(0, 40, 2), range(1, 40, 2)

    def evaluate(rows, threshold):
        right = up = 0
        for i in rows:
            escalate = small[i][1] < threshold
            answer = large[i] if escalate else small[i][0]
            right, up = right + (answer == DATA[i][1]), up + escalate
        cost = t_small + up / len(rows) * t_large
        return right / len(rows), up / len(rows), cost

    # choose on the tuning half: the lowest threshold that reaches the best accuracy there
    candidates = [0.0] + sorted(m + 1e-6 for _, m in small) + [float("inf")]
    best = max(candidates, key=lambda t: (evaluate(tune, t)[0], -evaluate(tune, t)[1]))
    print(f"seconds per message: small {t_small:.3f}, large {t_large:.2f}")
    print(f"threshold chosen on tuning half: {best:.3f}")
    print(f"{'policy on the 20 test messages':<32} {'accuracy':>8} {'sent to large':>14} {'s/message':>10}")
    for name, t in (("small only", 0.0), ("cascade", best)):
        acc, up, cost = evaluate(test, t)
        print(f"{name:<32} {acc:>8.0%} {up:>14.0%} {cost:>10.2f}")
    acc = sum(large[i] == DATA[i][1] for i in test) / 20
    print(f"{'large only':<32} {acc:>8.0%} {'100%':>14} {t_large:>10.2f}")
