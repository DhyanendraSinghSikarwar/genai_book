"""Speculative decoding (greedy) on CPU: by hand, then with the transformers options.

Draft: SmolLM2-135M-Instruct. Target: SmolLM2-360M-Instruct (same tokenizer).
"""
import time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, DynamicCache

torch.set_num_threads(2)  # more threads than free cores makes CPU timings far worse
TARGET, DRAFT = "HuggingFaceTB/SmolLM2-360M-Instruct", "HuggingFaceTB/SmolLM2-135M-Instruct"
tok = AutoTokenizer.from_pretrained(TARGET)
target = AutoModelForCausalLM.from_pretrained(TARGET, dtype=torch.float32).eval()
draft = AutoModelForCausalLM.from_pretrained(DRAFT, dtype=torch.float32).eval()
for m in (target, draft):  # greedy, and no early stop, so every run does the same work
    m.generation_config.do_sample = False

PROMPTS = {
    "open question": "Explain why the sky is blue.",
    "copying task": "Repeat this text exactly: The invoice number is INV-2291, the amount is "
                    "4,500 rupees, the due date is 15 January, and the vendor is Acme Office Supplies.",
}


def keep_only(cache, length):
    """crop takes a negative count of tokens to remove from the end."""
    extra = cache.get_seq_length() - length
    if extra > 0:
        cache.crop(-extra)


def pick(logits):
    """Greedy choice with end-of-text banned, the same rule as min_new_tokens below."""
    logits[..., tok.eos_token_id] = float("-inf")
    return logits.argmax(-1)


@torch.inference_mode()
def speculate(ids, new_tokens, k):
    """Draft proposes k tokens; the target checks all of them in one forward pass."""
    t_cache, d_cache = DynamicCache(config=target.config), DynamicCache(config=draft.config)
    start_len, proposed, accepted, passes = ids.shape[1], 0, 0, 0
    while ids.shape[1] - start_len < new_tokens:
        base = ids.shape[1]
        guess = ids
        for _ in range(k):  # the draft guesses k tokens, one at a time
            logits = draft(guess[:, d_cache.get_seq_length():], past_key_values=d_cache).logits
            guess = torch.cat([guess, pick(logits[:, -1:])], dim=1)
        fed = t_cache.get_seq_length()
        logits = target(guess[:, fed:], past_key_values=t_cache).logits
        passes += 1
        # choices[i] is the target's own token for position base + i
        choices = pick(logits[0, base - 1 - fed:])
        n = 0
        while n < k and choices[n] == guess[0, base + n]:
            n += 1
        proposed, accepted = proposed + k, accepted + n
        # keep the accepted guesses plus one token from the target (a fix, or a free bonus)
        ids = torch.cat([guess[:, : base + n], choices[n].view(1, 1)], dim=1)
        keep_only(t_cache, base + n)  # throw away the rejected positions
        keep_only(d_cache, base + n)
    return ids[0, start_len:start_len + new_tokens], passes, accepted / proposed


def timed(fn):
    start = time.perf_counter()
    result = fn()
    return result, time.perf_counter() - start


def generate(ids, n, **kw):
    return target.generate(ids, attention_mask=torch.ones_like(ids), max_new_tokens=n,
                           min_new_tokens=n, pad_token_id=tok.eos_token_id, **kw)[0, ids.shape[1]:]


if __name__ == "__main__":
    n = 48
    for label, prompt in PROMPTS.items():
        ids = tok.apply_chat_template([{"role": "user", "content": prompt}], add_generation_prompt=True,
                                      return_tensors="pt", return_dict=True).input_ids
        generate(ids, 4)  # warm-up
        plain, t_plain = timed(lambda: generate(ids, n))
        print(f"\n== {label}: {n} tokens")
        print(f"   {'plain greedy':<34} {t_plain:5.2f} s, target passes {n}")
        for k in (2, 4):
            (out, passes, rate), t = timed(lambda: speculate(ids, n, k))
            print(f"   {f'by hand, draft model, k={k}':<34} {t:5.2f} s, target passes {passes:>2},"
                  f" accepted {rate:4.0%}, same text {torch.equal(out, plain)}")
        for name, kw in (("transformers assistant_model", {"assistant_model": draft}),
                         ("transformers prompt lookup", {"prompt_lookup_num_tokens": 8})):
            out, t = timed(lambda: generate(ids, n, **kw))
            print(f"   {name:<34} {t:5.2f} s, same text {torch.equal(out, plain)}")
