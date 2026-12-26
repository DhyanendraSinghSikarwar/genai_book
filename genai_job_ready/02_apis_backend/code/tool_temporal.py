"""Temporal: durable workflow. Import-checked only; NOT RUN (needs a Temporal server).

Start a server, then run a Worker that registers ExtractReceipt and call_model.
"""
from datetime import timedelta

from temporalio import activity, workflow
from temporalio.common import RetryPolicy


@activity.defn
async def call_model(text: str) -> str:
    return text.upper()            # the model call goes here; activities may do I/O


@workflow.defn
class ExtractReceipt:
    @workflow.run
    async def run(self, text: str) -> str:     # workflow code must be deterministic: no I/O here
        return await workflow.execute_activity(
            call_model, text, start_to_close_timeout=timedelta(seconds=60),
            retry_policy=RetryPolicy(maximum_attempts=3))
