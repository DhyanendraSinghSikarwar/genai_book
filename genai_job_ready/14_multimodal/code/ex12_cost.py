"""Cost arithmetic for images, documents and voice. Prices were read on 27 December 2026.

    python -B ex12_cost.py
Prices change. Treat every number as an input you must check, not a fact to remember.
"""
import math


def fit(width, height, max_edge, max_tokens, patch):
    """Scale an image down until both the edge limit and the patch budget hold."""
    scale = min(1.0, max_edge / max(width, height))
    while True:
        w, h = int(width * scale), int(height * scale)
        tokens = math.ceil(w / patch) * math.ceil(h / patch)
        if tokens <= max_tokens:
            return w, h, tokens
        scale *= 0.999


def claude_image_tokens(width, height):
    """28-pixel patches. High-resolution tier: 2576 px long edge, 4784 tokens."""
    return fit(width, height, 2576, 4784, 28)[2]


# USD per million input tokens: Claude pricing page, read 27 December 2026
CLAUDE_INPUT = {"claude-opus-5-6": 4.0, "claude-sonnet-5-6": 2.0, "claude-haiku-5-5": 0.10}
# USD per 1,000 pages: see the sources table in the chapter (some are search-only)
PAGE_SERVICE = {"Google Enterprise Document OCR": 1.50, "Google Layout Parser": 10.0,
                "Google Form Parser": 30.0, "AWS Textract tables": 15.0}


def voice_minute(user_share=0.5, stt_per_min=0.017, tts_per_million_chars=15.0,
                 chars_per_spoken_minute=900):
    """Cascaded pipeline, speech parts only. The LLM is extra.
    stt_per_min: gpt-live-transcribe list price. The TTS price is an example value."""
    stt = stt_per_min                                        # we pay for every minute we listen
    tts = (1 - user_share) * chars_per_spoken_minute * tts_per_million_chars / 1e6
    return stt, tts


if __name__ == "__main__":
    print("Claude image tokens and cost of 1,000 images")
    print(f"{'size':>11} {'tokens':>7}" + "".join(f"{m.replace('claude-', ''):>12}" for m in CLAUDE_INPUT))
    for w, h in [(200, 200), (1000, 1000), (1654, 2339), (3840, 2160)]:
        t = claude_image_tokens(w, h)
        print(f"{w:>5}x{h:<5} {t:7}" + "".join(f"{t * 1000 * p / 1e6:11.2f}$" for p in CLAUDE_INPUT.values()))

    pages = 100_000
    print(f"\n{pages:,} pages a month, input side only")
    for name, price in PAGE_SERVICE.items():
        print(f"  {name:32} {pages / 1000 * price:9.0f} $")
    tokens = claude_image_tokens(1654, 2339)                 # A4 page at 200 DPI
    for model, price in CLAUDE_INPUT.items():
        print(f"  page image to {model:18} {pages * tokens * price / 1e6:9.0f} $  (output tokens extra)")

    print("\nCascade: cheap tool first, send only doubtful pages to a large model")
    for escalate in (0.05, 0.2, 0.5):
        cost = pages / 1000 * 1.50 + escalate * pages * tokens * CLAUDE_INPUT["claude-sonnet-5-6"] / 1e6
        print(f"  {escalate:4.0%} escalated: {cost:7.0f} $")

    stt, tts = voice_minute()
    print(f"\nVoice, per call minute: speech to text {stt:.4f} $, speech output {tts:.4f} $, "
          f"total {stt + tts:.4f} $ before the LLM and telephony")
