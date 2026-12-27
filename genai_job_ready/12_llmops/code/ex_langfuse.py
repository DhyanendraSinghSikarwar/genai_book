"""Langfuse SDK: prompt versions with labels, a traced call, a score and a dataset item.

Needs LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_BASE_URL (self-hosted or cloud).
"""
from langfuse import get_client, propagate_attributes

from app import llm, versioning
from app.corpus import DOCS
from app.pii import redact

lf = get_client()
assert lf.auth_check(), "check the keys and the URL"

# 1. Prompt registry. Each create makes a new version; a label says which one is live.
NAME = "policy_answer"
v1 = lf.create_prompt(name=NAME, prompt=versioning.load_prompt(NAME, "v1"), labels=["production"])
v2 = lf.create_prompt(name=NAME, prompt=versioning.load_prompt(NAME, "v2"), labels=["staging"])
lf.update_prompt(name=NAME, version=v2.version, new_labels=["production"])   # release
live = lf.get_prompt(NAME, label="production", cache_ttl_seconds=0)
print("live after release:", live.version == v2.version)
lf.update_prompt(name=NAME, version=v1.version, new_labels=["production"])   # rollback
live = lf.get_prompt(NAME, label="production", cache_ttl_seconds=0)
print("live after rollback:", live.version == v1.version)

# 2. A trace with a retriever step and a generation linked to the prompt version.
question = "How often are passwords rotated? I am ravi@example.com"
context = [("it-01", DOCS["it-01"])]
with lf.start_as_current_observation(name="ask", as_type="span", input=redact(question)) as root:
    with propagate_attributes(user_id="hashed-user-1", session_id="chat-1", tags=["local"]):
        with lf.start_as_current_observation(name="retrieval", as_type="retriever") as r:
            r.update(output=[d for d, _ in context])
        with lf.start_as_current_observation(name="chat", as_type="generation",
                                             model="fake-1", prompt=live) as g:
            out = llm.fake(live.prompt, question, context, {})
            g.update(input=redact(question), output=out.text,
                     usage_details={"input": out.input_tokens, "output": out.output_tokens},
                     cost_details={"total": (2 * out.input_tokens + 10 * out.output_tokens) / 1e6})
    root.update(output=out.text)
    trace_id = lf.get_current_trace_id()

# 3. Feedback becomes a score on the trace; a bad case goes to a dataset for chapter 6's gate.
lf.create_score(trace_id=trace_id, name="user_feedback", value=0, data_type="BOOLEAN", comment="too short")
lf.create_dataset(name="from-feedback")
lf.create_dataset_item(dataset_name="from-feedback", input=redact(question), source_trace_id=trace_id,
                       metadata={"status": "needs_review"})
lf.flush()
print("trace:", trace_id, "url:", lf.get_trace_url(trace_id=trace_id))
