"""Batch jobs: build the requests, submit, poll, join results by custom_id.

Run only against fake_vendor.py, never against a real provider.
"""
import asyncio
import json

from core import Request
from extract import SYSTEM, strict_schema


async def claude_batch(provider, items, poll_s=30.0):
    """items: {custom_id: Request}. Returns {custom_id: Reply or None}. Re-send the None ones."""
    client = provider.client
    batch = await client.messages.batches.create(
        requests=[{"custom_id": k, "params": provider.params(r)} for k, r in items.items()])
    while batch.processing_status != "ended":      # in production: save batch.id, poll from a job
        await asyncio.sleep(poll_s)
        batch = await client.messages.batches.retrieve(batch.id)
    out = dict.fromkeys(items)
    async for row in await client.messages.batches.results(batch.id):
        if row.result.type == "succeeded":
            out[row.custom_id] = provider.reply(row.result.message)
    return out


def openai_batch_lines(provider, items):
    """The JSONL input file for the OpenAI Batch API (Responses endpoint)."""
    return "".join(json.dumps({"custom_id": k, "method": "POST", "url": "/v1/responses",
                               "body": provider.params(r)}) + "\n" for k, r in items.items())


def requests_for(texts):
    return {f"rcpt-{i}": Request([{"role": "user", "content": t}], system=SYSTEM, schema=strict_schema())
            for i, t in enumerate(texts)}
