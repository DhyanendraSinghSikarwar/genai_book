"""LLMLingua-2: drop low-information tokens before sending. Check what was lost."""
from llmlingua import PromptCompressor

from ex04_context import TURNS, kept_facts

if __name__ == "__main__":
    compressor = PromptCompressor(model_name="microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank",
                                  use_llmlingua2=True, device_map="cpu")
    text = " ".join(TURNS[:-3])
    for rate in (0.7, 0.5):
        out = compressor.compress_prompt(text, rate=rate, force_tokens=["\n", "?", "."])
        print(f"rate {rate}: {out['origin_tokens']} -> {out['compressed_tokens']} tokens, facts {kept_facts(out['compressed_prompt'])}")
        print("  ", out["compressed_prompt"])
