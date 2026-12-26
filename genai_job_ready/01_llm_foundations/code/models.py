"""Small open models used in this chapter. All run on a CPU."""
from functools import lru_cache

SMALL = "Qwen/Qwen2.5-0.5B-Instruct"
MEDIUM = "Qwen/Qwen2.5-1.5B-Instruct"
OTHER = "HuggingFaceTB/SmolLM2-360M-Instruct"
BASE = "HuggingFaceTB/SmolLM2-360M"          # same family as OTHER, pretrained only
EMBED = "BAAI/bge-small-en-v1.5"


@lru_cache
def load(name=SMALL):
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(name)
    model = AutoModelForCausalLM.from_pretrained(name, dtype="float32")
    # generate() silently uses the model's generation_config.json. Qwen2.5 ships a
    # repetition_penalty there, which changes even "greedy" output. Switch it off.
    model.generation_config.repetition_penalty = 1.0
    return tok, model.eval()


def chat_ids(tok, user, system="You are a helpful assistant. Answer briefly."):
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    return tok.apply_chat_template(messages, add_generation_prompt=True,
                                   return_tensors="pt", return_dict=True)
