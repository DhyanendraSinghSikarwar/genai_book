"""NOT RUN (no API key). Claude Message Batches: half price, results within 24 hours."""
import time

import anthropic
from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
from anthropic.types.messages.batch_create_params import Request

TICKETS = {"t1": "I was charged twice.", "t2": "The reset link has expired."}


def main():
    client = anthropic.Anthropic()
    batch = client.messages.batches.create(requests=[
        Request(custom_id=key, params=MessageCreateParamsNonStreaming(
            model="claude-haiku-5-5", max_tokens=1000,
            messages=[{"role": "user", "content": f"One-word category for: {text}"}]))
        for key, text in TICKETS.items()])
    while client.messages.batches.retrieve(batch.id).processing_status != "ended":
        time.sleep(60)
    for item in client.messages.batches.results(batch.id):  # any order: match on custom_id
        if item.result.type == "succeeded":
            message = item.result.message
            print(item.custom_id, "".join(b.text for b in message.content if b.type == "text"))
        else:
            print(item.custom_id, item.result.type)  # errored, canceled or expired: resubmit


if __name__ == "__main__":
    main()
