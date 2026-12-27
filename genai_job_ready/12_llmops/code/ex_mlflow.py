"""MLflow: track an eval run, version prompts with aliases, register a model, record a trace.

Start a server first:  mlflow server --backend-store-uri sqlite:///mlflow.db --port 5012
"""
import os

import mlflow
from mlflow.entities import SpanType

from app import llm, pipeline, versioning
from app.corpus import DOCS

mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5012"))
mlflow.set_experiment("policy-assistant")

# 1. Prompt registry: immutable versions, movable aliases.
NAME = "policy_answer"
v1 = mlflow.genai.register_prompt(name=NAME, template=versioning.load_prompt(NAME, "v1"), commit_message="strict")
v2 = mlflow.genai.register_prompt(name=NAME, template=versioning.load_prompt(NAME, "v2"), commit_message="chatty")
mlflow.genai.set_prompt_alias(NAME, alias="production", version=v1.version)
prompt = mlflow.genai.load_prompt(f"prompts:/{NAME}@production")
print("production prompt version:", prompt.version)


# 2. Tracing with a decorator.
@mlflow.trace(span_type=SpanType.RETRIEVER)
def retrieve(question):
    return [(d, DOCS[d]) for d, _ in pipeline.INDEX.search(question, 2)]


@mlflow.trace(span_type=SpanType.CHAIN)
def answer(question):
    return llm.fake(prompt.template, question, retrieve(question), {}).text


# 3. Experiment tracking: which versions gave which score. (The fake model ignores the prompt.)
CASES = [("How many days of paid annual leave?", "24"), ("How often are passwords rotated?", "180"),
         ("How many sick leave days per year?", "10"), ("What is the parking policy?", "I do not know")]
with mlflow.start_run(run_name="golden-set") as run:
    release = versioning.load_release("r1")
    mlflow.log_params({"release": "r1", "prompt_version": prompt.version, "model": release["model"],
                       "index_version": release["index"]["version"], "cases": len(CASES)})
    passed = [expected in answer(q) for q, expected in CASES]
    mlflow.log_metric("pass_rate", sum(passed) / len(passed))
    mlflow.log_dict(release, "release.json")
trace_id = mlflow.get_last_active_trace_id()
mlflow.flush_trace_async_logging()
mlflow.log_feedback(trace_id=trace_id, name="user_feedback", value=False)
print("run:", run.info.run_id[:8], "pass_rate:", mlflow.get_run(run.info.run_id).data.metrics["pass_rate"])
print("spans:", [s.name for s in mlflow.get_trace(trace_id).data.spans])


# 4. Model registry: the app logic as a versioned model, released by alias.
# "Models from code": MLflow stores the source file, not a pickled object.
with mlflow.start_run(run_name="package"):
    info = mlflow.pyfunc.log_model(name="assistant", python_model="assistant_model.py",
                                   registered_model_name="policy-assistant")
client = mlflow.MlflowClient()
client.set_registered_model_alias("policy-assistant", "champion", info.registered_model_version)
model = mlflow.pyfunc.load_model("models:/policy-assistant@champion")
print("champion version:", info.registered_model_version, model.predict(["hi"]))
