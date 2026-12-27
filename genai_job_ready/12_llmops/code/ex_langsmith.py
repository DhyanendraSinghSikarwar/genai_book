"""LangSmith tracing and feedback. NOT RUN against LangSmith: it needs an account and key.

export LANGSMITH_TRACING=true LANGSMITH_API_KEY=... LANGSMITH_PROJECT=policy-assistant
Without LANGSMITH_TRACING the functions still run, and nothing is sent.
"""
import os

from langsmith import Client, traceable, uuid7

from app import llm, pipeline, versioning
from app.corpus import DOCS
from app.pii import redact


@traceable(run_type="retriever")
def retrieve(question: str):
    return [(d, DOCS[d]) for d, _ in pipeline.INDEX.search(question, 2)]


@traceable(run_type="chain", metadata={"release": "r1", "prompt_version": "v1"},
           process_inputs=lambda i: {"question": redact(i["question"])})
def answer(question: str) -> str:
    system = versioning.load_prompt("policy_answer", "v1")
    return llm.fake(system, question, retrieve(question), {}).text


if __name__ == "__main__":
    run_id = uuid7()
    print(answer("How often are passwords rotated?", langsmith_extra={"run_id": run_id}))
    if os.getenv("LANGSMITH_TRACING") == "true":
        Client().create_feedback(run_id=run_id, key="user_feedback", score=0, trace_id=run_id)
