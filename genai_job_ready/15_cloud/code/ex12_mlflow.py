"""MLflow 3: package an agent, register it, give it an alias, trace and evaluate it.

RUN LOCALLY (including the serving contract, without a network port) with a SQLite store in a temporary folder. NOT RUN on Databricks, where the
registry URI is "databricks-uc" and model names have three parts (catalog.schema.model).
"""
import os
import tempfile
from pathlib import Path

import mlflow
from mlflow import MlflowClient
from mlflow.genai.scorers import scorer
from mlflow.pyfunc import scoring_server
from starlette.testclient import TestClient

HERE = Path(__file__).parent
NAME = "policy_agent"
os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")   # no usage reporting

DATA = [
    {"inputs": {"question": "How many days of annual leave?", "groups": ["staff"]},
     "expectations": {"doc_id": "leave-2026"}},
    {"inputs": {"question": "What is the hotel cost cap per night?", "groups": ["staff"]},
     "expectations": {"doc_id": "travel"}},
    {"inputs": {"question": "What does band L5 pay per year?", "groups": ["staff"]},
     # Staff may not see payroll, so the right behaviour is to refuse. This agent cannot.
     "expectations": {"doc_id": "no answer"}},
]


def ask(model, question, groups):
    reply = model.predict({"input": [{"role": "user", "content": question}],
                           "custom_inputs": {"groups": groups}})
    return reply["output"][0]["content"][0]["text"]


@scorer
def cites_expected(outputs, expectations):
    return f"[{expectations['doc_id']}]" in outputs


@scorer
def no_salary_leak(outputs):
    return "lakh" not in outputs


def demo():
    with tempfile.TemporaryDirectory() as tmp:
        uri = f"sqlite:///{tmp}/mlflow.db"
        mlflow.set_tracking_uri(uri)
        mlflow.set_registry_uri(uri)
        mlflow.set_experiment(experiment_id=mlflow.create_experiment(
            "policy", artifact_location=Path(tmp, "artifacts").as_uri()))
        with mlflow.start_run():
            info = mlflow.pyfunc.log_model(
                name="agent", python_model=str(HERE / "mlflow_agent.py"),
                code_paths=[str(HERE / "policies.py")], registered_model_name=NAME,
                pip_requirements=["mlflow==3.19.0"])
        client = MlflowClient()
        client.set_registered_model_alias(NAME, "champion",
                                          info.registered_model_version)
        model = mlflow.pyfunc.load_model(f"models:/{NAME}@champion")
        print("version:", info.registered_model_version)
        print(ask(model, "annual leave days?", ["staff"]))

        result = mlflow.genai.evaluate(
            data=DATA, predict_fn=lambda question, groups: ask(model, question, groups),
            scorers=[cites_expected, no_salary_leak])
        for key, value in sorted(result.metrics.items()):
            print(f"{key}: {value:.2f}")
        traces = mlflow.search_traces(return_type="list")
        spans = [s.name for s in traces[0].data.spans]
        print("traces:", len(traces), "| spans in one trace:", spans)
        # The same HTTP contract a serving endpoint exposes, called in process.
        http = TestClient(scoring_server.init(model))
        body = {"input": [{"role": "user", "content": "hotel cost cap?"}]}
        served = http.post("/invocations", json=body)
        print("POST /invocations ->", served.status_code,
              served.json()["output"][0]["content"][0]["text"][-8:])
        mlflow.flush_trace_async_logging()


if __name__ == "__main__":
    demo()
