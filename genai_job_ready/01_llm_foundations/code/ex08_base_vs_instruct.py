"""Same model family before and after instruction tuning."""
import torch

from models import BASE, OTHER, chat_ids, load


def reply(name, text, chat):
    tok, model = load(name)
    ids = chat_ids(tok, text) if chat else tok(text, return_tensors="pt")
    with torch.no_grad():
        out = model.generate(**ids, max_new_tokens=40, do_sample=False, pad_token_id=tok.eos_token_id)
    return tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)


for prompt in ["List three fruits.", "How do I reset my password?"]:
    print("PROMPT:", prompt)
    print("  base     :", repr(reply(BASE, prompt, chat=False)))
    print("  instruct :", repr(reply(OTHER, prompt, chat=True)))
