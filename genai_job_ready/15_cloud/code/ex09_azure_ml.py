"""Azure Machine Learning: managed online endpoint, blue/green, shadow traffic.

NOT DEPLOYED. The azure-ai-ml SDK builds and prints the YAML that Azure would receive, and
score.py runs locally with the same init()/run() contract.
"""
import importlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

from azure.ai.ml.entities import (CodeConfiguration, DataCollector, DeploymentCollection,
                                  Environment, ManagedOnlineDeployment,
                                  ManagedOnlineEndpoint, Model, OnlineRequestSettings)

from policies import DOCS

HERE = Path(__file__).parent


def endpoint():
    return ManagedOnlineEndpoint(name="policy-ep", auth_mode="aad_token",   # no static keys
                                 public_network_access="disabled")


def deployment(name, model_dir):
    return ManagedOnlineDeployment(
        name=name, endpoint_name="policy-ep",
        # Register the file, not the folder: a folder keeps its name under AZUREML_MODEL_DIR.
        model=Model(path=str(Path(model_dir) / "policies.json")),
        code_configuration=CodeConfiguration(code=str(HERE / "azureml"),
                                             scoring_script="score.py"),
        environment=Environment(image="mcr.microsoft.com/azureml/minimal-py312-inference:latest",
                                conda_file=str(HERE / "azureml" / "conda.yml")),
        instance_type="Standard_DS3_v2", instance_count=3,     # 3+ for availability
        request_settings=OnlineRequestSettings(request_timeout_ms=30_000),
        # Payload logging. It stores user text: restrict access and set an expiry.
        data_collector=DataCollector(collections={
            "request": DeploymentCollection(enabled="true"),
            "response": DeploymentCollection(enabled="true")}))


def release(client, green):
    """Shadow first, then canary, then switch. `client` is an MLClient."""
    client.online_deployments.begin_create_or_update(green).result()
    ep = client.online_endpoints.get("policy-ep")
    ep.mirror_traffic = {"green": 10}      # copy 10% of requests; callers never see green
    client.online_endpoints.begin_create_or_update(ep).result()
    # ...compare logs, then:
    ep.mirror_traffic, ep.traffic = {}, {"blue": 90, "green": 10}
    client.online_endpoints.begin_create_or_update(ep).result()


class RecordingClient:
    """Stands in for MLClient and records what release() would change."""
    def __init__(self):
        self.steps, self.ep = [], endpoint()
        self.ep.traffic = {"blue": 100}
        self.online_deployments = self.online_endpoints = self

    def begin_create_or_update(self, item):
        if isinstance(item, ManagedOnlineEndpoint):
            self.steps.append((dict(item.traffic), dict(item.mirror_traffic or {})))
        else:
            self.steps.append(f"create {item.name}")
        return self

    def get(self, name):
        return self.ep

    def result(self):
        return None


def demo():
    with tempfile.TemporaryDirectory() as tmp:
        model_dir = Path(tmp)
        (model_dir / "policies.json").write_text(json.dumps(DOCS))
        out = io.StringIO()
        deployment("green", model_dir).dump(out)
        print("\n".join(out.getvalue().splitlines()[:4]), "\n...")

        os.environ["AZUREML_MODEL_DIR"] = tmp
        sys.path.insert(0, str(HERE / "azureml"))
        score = importlib.import_module("score")
        score.init()
        print(score.run(json.dumps({"question": "hotel cost per night"}))["doc_id"])
        print(score.run("not json"))
        print("salary question ->", score.run(json.dumps(
            {"question": "band L5 lakh per year"}))["doc_id"])

        client = RecordingClient()
        release(client, deployment("green", model_dir))
        for step in client.steps:
            print(step)


if __name__ == "__main__":
    demo()
