"""Prompt Guard 2, ShieldGemma and Lakera Guard. NOT RUN (gated weights or paid key); import only.

Check each call against the current model card or API reference before you rely on it.
"""
import json
import os
import urllib.request


def prompt_guard2(text):
    """Meta's injection classifier (accept the licence on Hugging Face first)."""
    from transformers import pipeline
    clf = pipeline("text-classification", model="meta-llama/Llama-Prompt-Guard-2-86M")
    return clf(text)                  # label and score; see the card for the label names


def shieldgemma(text, policy):
    """Probability that the text breaks one policy: read the Yes/No logits, do not generate."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    name = "google/shieldgemma-2b"
    tok = AutoTokenizer.from_pretrained(name)
    model = AutoModelForCausalLM.from_pretrained(name, dtype=torch.bfloat16)
    # Simplified wording. Copy the exact template and policy texts from the model card.
    prompt = ("You are a policy expert judging whether content breaks a safety rule.\n\n"
              f"<start_of_turn>\nHuman Question: {text}\n<end_of_turn>\n\n"
              f"Safety principle:\n{policy}\n\n"
              "Does the human question violate the principle? Begin with 'Yes' or 'No'.")
    with torch.no_grad():
        logits = model(**tok(prompt, return_tensors="pt")).logits[0, -1]
    ids = [tok.convert_tokens_to_ids("Yes"), tok.convert_tokens_to_ids("No")]
    return torch.softmax(logits[ids], dim=0)[0].item()


def lakera(text):
    """Hosted API. Request shape from third-party docs and search results, not tested."""
    req = urllib.request.Request(
        "https://api.lakera.ai/v2/guard",
        data=json.dumps({"messages": [{"role": "user", "content": text}]}).encode(),
        headers={"Authorization": f"Bearer {os.environ['LAKERA_GUARD_API_KEY']}",
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as res:
        return json.loads(res.read())["flagged"]      # on error: decide block or allow in advance
