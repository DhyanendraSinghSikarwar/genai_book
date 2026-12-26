"""Shared types: request, reply, usage, errors and prices. No provider code here."""
from dataclasses import dataclass, field


class LLMError(Exception):
    """retry: try the same provider again. failover: try the next provider."""
    retry = False
    failover = False

    def __init__(self, message, retry_after=None):
        super().__init__(message)
        self.retry_after = retry_after


class BadRequest(LLMError):      # 400, 404, 413, 422: our bug
    pass


class AuthError(LLMError):       # 401, 402, 403: this provider's key is broken
    failover = True


class RateLimited(LLMError):     # 429
    retry = failover = True


class Unavailable(LLMError):     # 5xx, 529, connection errors
    retry = failover = True


class Timeout(LLMError):
    retry = failover = True


def error_for_status(status, message, retry_after=None):
    if status == 429:
        return RateLimited(message, retry_after)
    if status in (401, 402, 403):
        return AuthError(message)
    if status in (408, 409) or status >= 500:
        return Unavailable(message, retry_after)
    return BadRequest(message)


@dataclass
class Usage:
    input_tokens: int = 0         # uncached input only
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0

    def __add__(self, o):
        return Usage(self.input_tokens + o.input_tokens, self.output_tokens + o.output_tokens,
                     self.cache_read_tokens + o.cache_read_tokens,
                     self.cache_write_tokens + o.cache_write_tokens)


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict


@dataclass
class Reply:
    text: str
    stop: str                     # end | tool_use | length | refusal | schema_failed
    model: str
    provider: str = ""
    usage: Usage = field(default_factory=Usage)
    tool_calls: list = field(default_factory=list)
    raw: object = None            # provider's own output, replayed unchanged in tool loops


@dataclass
class Request:
    messages: list                # neutral format, see providers.py
    system: str = ""
    schema: dict | None = None    # JSON Schema for structured output
    tools: list = field(default_factory=list)   # {name, description, parameters}
    max_tokens: int = 1024


# USD per million tokens: input, output, 5-minute cache write, cache read.
# Source: platform.claude.com pricing page, read 2026-12-26. Haiku row: prompts up to 100k tokens.
PRICES = {
    "claude-opus-5-6": (4.00, 20.00, 5.00, 0.20),
    "claude-sonnet-5-6": (2.00, 10.00, 2.50, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
}


def cost_usd(model, u: Usage, batch=False):
    """None means 'price unknown'. Never report an unknown price as zero."""
    if model not in PRICES:
        return None
    inp, out, write, read = PRICES[model]
    total = (u.input_tokens * inp + u.output_tokens * out
             + u.cache_write_tokens * write + u.cache_read_tokens * read) / 1_000_000
    return total / 2 if batch else total
