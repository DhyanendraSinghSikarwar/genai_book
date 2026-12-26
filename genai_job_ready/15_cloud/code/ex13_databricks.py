"""Databricks: serve a registered model with a canary, and query AI Search with a filter.

NOT RUN on Databricks. The real databricks-sdk and databricks-ai-search packages build
the requests; a patched HTTP adapter records them and answers with canned JSON.
"""
import io
import json
import os
from contextlib import contextmanager
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")

import requests
import yaml
from databricks.ai_search.client import AISearchClient
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.serving import (AiGatewayConfig, AiGatewayInferenceTableConfig,
                                            EndpointCoreConfigInput, Route,
                                            ServedEntityInput, TrafficConfig)

from policies import allowed_groups

HOST = "https://adb-1111111111111111.11.azuredatabricks.net"
MODEL = "main.rag.policy_agent"              # catalog.schema.model in Unity Catalog
INDEX = "main.rag.policy_chunks_index"


@contextmanager
def fake_workspace(sent):
    """Replace the network for this block only."""
    real = requests.adapters.HTTPAdapter.send

    def send(self, request, **kwargs):
        sent.append((request.method, request.url.replace(HOST, ""),
                     json.loads(request.body) if request.body else None))
        payload = {"name": "policy-agent",
                   "result": {"data_array": [["travel#0", "Hotel cap...", 0.8]]},
                   "manifest": {"columns": [{"name": "chunk_id"}, {"name": "chunk"}]}}
        response = requests.Response()
        response.status_code, response.url, response.request = 200, request.url, request
        response.headers["content-type"] = "application/json"
        response.raw = io.BytesIO(json.dumps(payload).encode())
        return response

    requests.adapters.HTTPAdapter.send = send
    try:
        yield
    finally:
        requests.adapters.HTTPAdapter.send = real


def served(name, version):
    return ServedEntityInput(name=name, entity_name=MODEL, entity_version=version,
                             workload_size="Small",
                             scale_to_zero_enabled=False)    # no cold starts in production


def create_endpoint(workspace):
    workspace.serving_endpoints.create(
        name="policy-agent",
        config=EndpointCoreConfigInput(
            name="policy-agent",
            served_entities=[served("current", "1"), served("candidate", "2")],
            traffic_config=TrafficConfig(routes=[
                Route(served_entity_name="current", traffic_percentage=90),
                Route(served_entity_name="candidate", traffic_percentage=10)])),
        ai_gateway=AiGatewayConfig(inference_table_config=AiGatewayInferenceTableConfig(
            catalog_name="main", schema_name="rag", enabled=True)))


def create_index(search):
    search.create_delta_sync_index(
        endpoint_name="rag-search", index_name=INDEX,
        # One row per chunk AND group (explode ex11's "groups"), so the key is both.
        primary_key="row_id",                         # for example "travel#0|all"
        source_table_name="main.rag.policy_chunks",   # needs delta.enableChangeDataFeed
        pipeline_type="TRIGGERED", embedding_source_column="chunk",
        embedding_model_endpoint_name="databricks-qwen3-embedding-0-6b")


def query(search, question, groups):
    index = search.get_index(endpoint_name="rag-search", index_name=INDEX)
    # Standard endpoint: a filter dictionary, and a list means "any of these".
    reply = index.similarity_search(
        query_text=question, columns=["chunk_id", "chunk"], query_type="hybrid",
        filters={"acl_group": allowed_groups(groups)}, num_results=10, disable_notice=True)
    # A chunk that two of the user's groups may read comes back twice: keep one.
    unique = {row[0]: row for row in reply["result"]["data_array"]}
    return list(unique.values())[:5]


def demo():
    sent = []
    with fake_workspace(sent):
        workspace = WorkspaceClient(host=HOST, token="fake", auth_type="pat")
        search = AISearchClient(workspace_url=HOST, personal_access_token="fake",
                                disable_notice=True)
        create_endpoint(workspace)
        create_index(search)
        result = query(search, "hotel cap", ["staff"])
    print("row:", result[0][0])
    for method, url, _ in sent:
        if "/api/" in url:
            print(method, url)
    body = next(b for m, u, b in sent if m == "POST" and u.endswith("serving-endpoints"))
    print("traffic:", [r["traffic_percentage"] for r in
                       body["config"]["traffic_config"]["routes"]])
    print("filter:", sent[-1][2].get("filters_json"))
    bundle = yaml.safe_load(Path(__file__).with_name("databricks.yml").read_text())
    print("bundle jobs:", list(bundle["resources"]["jobs"]), "targets:", list(bundle["targets"]))


if __name__ == "__main__":
    demo()
