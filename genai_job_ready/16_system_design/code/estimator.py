"""Capacity and cost estimator for system design answers.

A `Sheet` holds assumptions and calculation steps. Each step is one Python expression
over earlier names, so the arithmetic shown is the arithmetic that ran.
Standard library only.
"""
import math
import re

# USD per million tokens: (input, output, cache read, 5-minute cache write).
# platform.claude.com/docs/en/about-claude/pricing, read 27 December 2026.
CLAUDE = {
    "claude-opus-5-6": (4.00, 20.00, 0.20, 5.00),
    "claude-sonnet-5-6": (2.00, 10.00, 0.10, 2.50),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),  # prompts up to 100,000 tokens
}
# Start and Build tier (requests, input tokens, output tokens) per minute.
# platform.claude.com/docs/en/api/rate-limits, read 27 December 2026.
LIMITS = {
    "Start": (4_000, 2_000_000, 400_000),
    "Build": (10_000, 5_000_000, 1_000_000),
    "Scale": (13_000, 10_000_000, 2_000_000),
}
# Monthly API spend cap per tier, same page. Above the Scale cap you need Custom.
SPEND_CAP = {"Start": 500, "Build": 1_000, "Scale": 200_000}
# Other list prices. OpenAI: developers.openai.com/api/docs/pricing, read 27 December 2026.
EMBED_LARGE_PER_M = 0.13        # text-embedding-3-large
STT_LIVE_PER_MIN = 0.017        # gpt-live-transcribe
LIVE_SPEECH_PER_MIN = 0.05      # gpt-live-1.1, audio; backend model and tools are extra
# Amazon list prices, SEARCH ONLY (aws.amazon.com could not be opened).
STT_SPEAKERS_PER_MIN = 0.006    # Amazon Transcribe batch, speaker labels included
TTS_PER_M_CHARS = 16.00         # Amazon Polly neural voices
# platform.claude.com/docs/en/about-claude/pricing, read 27 December 2026.
WEB_SEARCH_USD = 10 / 1000      # Claude web search tool, per search
BATCH_FACTOR = 0.5              # Claude Message Batches


def llm_usd(model, fresh=0, output=0, cache_read=0, cache_write=0, batch=False):
    """List-price cost of one call. Thinking tokens are part of `output`."""
    p_in, p_out, p_read, p_write = CLAUDE[model]
    if model == "claude-haiku-5-5" and fresh + cache_read + cache_write > 100_000:
        raise ValueError("Haiku 5.5 has a higher price above 100,000 prompt tokens")
    usd = (fresh * p_in + output * p_out + cache_read * p_read + cache_write * p_write) / 1e6
    return usd * (BATCH_FACTOR if batch else 1)


def prefix_usd(model, prefix, fresh, output, hit_rate):
    """Average cost when a stable prefix is read from cache `hit_rate` of the time."""
    return llm_usd(model, fresh, output, cache_read=hit_rate * prefix,
                   cache_write=(1 - hit_rate) * prefix)


def agent_tokens(base, growth, steps):
    """Total input tokens of an agent loop that sends its whole history every step."""
    return steps * base + growth * steps * (steps - 1) // 2


def agent_usd(model, base, growth, output, steps, cached=True):
    """Cost of one agent run. With caching, step 1 writes `base`; each later step reads
    what the previous step sent and writes only the new `growth` tokens."""
    total_in = agent_tokens(base, growth, steps)
    largest = base + growth * (steps - 1)
    if model == "claude-haiku-5-5" and largest > 100_000:
        raise ValueError("Haiku 5.5 has a higher price above 100,000 prompt tokens")
    p_in, p_out, p_read, p_write = CLAUDE[model]
    if not cached:
        return (total_in * p_in + output * steps * p_out) / 1e6
    write = largest
    read = total_in - write
    return (read * p_read + write * p_write + output * steps * p_out) / 1e6


def tier_needed(rpm, itpm, otpm, month_usd=0):
    """Smallest published tier that covers a peak minute and a month's spend.
    Cache reads are not in ITPM. "Custom" means no published tier is enough."""
    for name, (r, i, o) in LIMITS.items():
        if rpm <= r and itpm <= i and otpm <= o and month_usd <= SPEND_CAP[name]:
            return name
    return "Custom"


def margin(p, n, z=1.96):
    """Half-width of a 95% interval for a proportion (normal approximation)."""
    return z * math.sqrt(p * (1 - p) / n)


def ab_sample(p_base, relative_lift, z_alpha=1.96, z_beta=0.8416):
    """Users per arm to detect a relative lift in a rate (two-sided 5%, 80% power)."""
    p2 = p_base * (1 + relative_lift)
    var = p_base * (1 - p_base) + p2 * (1 - p2)
    return math.ceil((z_alpha + z_beta) ** 2 * var / (p2 - p_base) ** 2)


def precision(prevalence, recall, false_positive_rate):
    tp = prevalence * recall
    return tp / (tp + (1 - prevalence) * false_positive_rate)


FUNCS = {
    "ceil": math.ceil, "max": max, "min": min, "sum": sum,
    "llm_usd": llm_usd, "prefix_usd": prefix_usd, "agent_tokens": agent_tokens,
    "agent_usd": agent_usd, "tier_needed": tier_needed, "margin": margin,
    "ab_sample": ab_sample, "precision": precision,
}


def fmt(value, spec):
    if isinstance(value, str):
        return value
    if spec == "usd":  # enough digits to see small per-request costs
        if abs(value) >= 1000:
            return f"USD {value:,.0f}"
        if abs(value) >= 1:
            return f"USD {value:,.2f}"
        return f"USD {value:.4f}" if abs(value) >= 0.001 else f"USD {value:.6f}"
    if spec == "pct":
        return f"{value * 100:.1f}%"
    if spec is None:
        if abs(value - round(value)) < 1e-6:
            return f"{round(value):,}"
        if abs(value) >= 10:
            return f"{value:,.2f}"
        # enough digits that a reader can redo the next step from the shown numbers
        return f"{value:.4g}" if abs(value) >= 1 else f"{value:.6g}"
    return format(value, spec)


class Sheet:
    def __init__(self, key, title):
        self.key, self.title = key, title
        self.values = {}
        self.assumptions = []  # (label, shown value)
        self.steps = []        # (label, shown arithmetic, shown result)

    def given(self, name, value, label, spec=None):
        """An input: an EXAMPLE assumption unless the label says it is a list price."""
        self.values[name] = value
        self.assumptions.append((label, fmt(value, spec)))
        return self

    def calc(self, name, expression, label, spec=None):
        value = eval(expression, {"__builtins__": {}, **FUNCS}, self.values)

        def show(match):
            word = match.group(0)
            if word in self.values:
                v = self.values[word]
                return f"'{v}'" if isinstance(v, str) else fmt(v, None)
            return word

        shown = re.sub(r"(?<![\w'\"-])[A-Za-z_]\w*(?![\w'\"(=-])", show, expression)
        shown = shown.replace(" * ", " × ").replace(" / ", " ÷ ")
        self.values[name] = value
        self.steps.append((label, shown, fmt(value, spec)))
        return self

    def __getitem__(self, name):
        return self.values[name]

    def markdown(self):
        out = []
        if self.assumptions:
            out += ["| Example assumption | Value |", "|---|---|"]
            out += [f"| {a} | {v} |" for a, v in self.assumptions] + [""]
        out += ["| Step | Arithmetic | Result |", "|---|---|---|"]
        out += [f"| {a} | `{b}` | {c} |" for a, b, c in self.steps]
        return "\n".join(out)
