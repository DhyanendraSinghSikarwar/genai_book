"""Direct answer, step by step, self-consistency and a chain that leaves arithmetic to code."""
import json
import random
import re
from collections import Counter

from common import chat_batch, count_tokens

SYSTEM = "You are a careful billing assistant."
ROOM = 600  # token cap for a worked answer; our first run used 200 and cut most replies off
CUT_OFF = Counter()  # replies that hit their cap, per cap


def make_problems(n=20, seed=7):
    rng, problems = random.Random(seed), []
    for _ in range(n):
        price, qty = rng.randrange(20, 90), rng.randrange(3, 9)
        back, fee = rng.randrange(1, qty), rng.randrange(5, 15)
        text = (f"A customer bought {qty} items at {price} rupees each and returns {back} of them. "
                f"A restocking fee of {fee} rupees is charged once. How many rupees are refunded?")
        problems.append((text, price * back - fee))
    return problems


def last_number(reply):
    numbers = re.findall(r"-?\d+", reply.replace(",", ""))
    return int(numbers[-1]) if numbers else None


def ask(questions, max_new_tokens, **kw):
    conversations = [[{"role": "system", "content": SYSTEM}, {"role": "user", "content": q}] for q in questions]
    replies = chat_batch(conversations, max_new_tokens, **kw)
    CUT_OFF[max_new_tokens] += sum(count_tokens(r) >= max_new_tokens - 1 for r in replies)
    return replies


def direct(questions):
    return [last_number(r) for r in ask([q + " Reply with the number only." for q in questions], 12)]


def plain(questions):
    """The question alone, with room to answer."""
    return [last_number(r) for r in ask(questions, ROOM)]


def step_by_step(questions, **kw):
    replies = ask([q + " Think step by step, then end with 'Answer: <number>'." for q in questions], ROOM, **kw)
    answers = []
    for reply in replies:
        found = re.findall(r"Answer:\D*?(\d+)", reply.replace(",", ""))
        answers.append(int(found[-1]) if found else last_number(reply))
    return answers


def self_consistency(questions, k=5):
    runs = [step_by_step(questions, temperature=0.7, seed=i) for i in range(k)]
    return [Counter(votes).most_common(1)[0][0] for votes in zip(*runs)]


def chain(questions):
    """Step 1: the model only extracts values. Step 2: code checks and computes."""
    replies = ask([q + ' Extract the values as JSON with keys "price", "returned", "fee". JSON only.'
                   for q in questions], 60)
    answers = []
    for reply in replies:
        try:
            values = json.loads(re.search(r"\{.*?\}", reply, re.S).group(0))
            answers.append(int(values["price"]) * int(values["returned"]) - int(values["fee"]))
        except (AttributeError, KeyError, ValueError, TypeError):
            answers.append(None)
    return answers


if __name__ == "__main__":
    problems = make_problems()
    questions = [q for q, _ in problems]
    print("example:", questions[0], "| correct:", problems[0][1])
    print("its direct reply:", ask(questions[:1], 12)[0])
    for name, solve in [("number only, 12 tokens", direct), ("plain question", plain), ("step by step", step_by_step),
                        ("self-consistency k=5", self_consistency), ("chain + code", chain)]:
        CUT_OFF.clear()
        right = sum(got == answer for got, (_, answer) in zip(solve(questions), problems))
        print(f"{name:22s} {right}/{len(problems)}  replies cut off: {sum(CUT_OFF.values())}", flush=True)
