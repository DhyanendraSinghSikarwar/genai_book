"""Azure AI Search (Foundry IQ): index schema, hybrid query, security filter.

NOT RUN against Azure. The real azure-search-documents SDK builds the requests; a fake
HTTP adapter records them and returns canned replies.
"""
import io
import json
import re

import requests
from azure.core.credentials import AzureKeyCredential
from azure.core.pipeline.transport import RequestsTransport
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration, SearchField, SearchIndex, SemanticConfiguration,
    SemanticField, SemanticPrioritizedFields, SemanticSearch, VectorSearch,
    VectorSearchProfile)
from azure.search.documents.models import VectorizedQuery

from policies import allowed_groups

ENDPOINT = "https://acme.search.windows.net"
INDEX = SearchIndex(
    name="policies",
    fields=[
        SearchField(name="id", type="Edm.String", key=True),
        SearchField(name="content", type="Edm.String", searchable=True),
        SearchField(name="current", type="Edm.Boolean", filterable=True),
        SearchField(name="group_ids", type="Collection(Edm.String)", filterable=True,
                    retrievable=False),     # used in filters, never returned to callers
        SearchField(name="vector", type="Collection(Edm.Single)", searchable=True,
                    vector_search_dimensions=1024, vector_search_profile_name="p")],
    vector_search=VectorSearch(
        algorithms=[HnswAlgorithmConfiguration(name="hnsw")],
        profiles=[VectorSearchProfile(name="p", algorithm_configuration_name="hnsw")]),
    semantic_search=SemanticSearch(configurations=[SemanticConfiguration(
        name="sem", prioritized_fields=SemanticPrioritizedFields(
            content_fields=[SemanticField(field_name="content")]))]))


def security_filter(groups):
    """OData filter. Validate names so nobody can inject filter syntax."""
    names = allowed_groups(groups)
    if not all(re.fullmatch(r"[A-Za-z0-9_-]+", n) for n in names):
        raise ValueError("bad group name")
    return f"current eq true and group_ids/any(g: search.in(g, '{','.join(names)}', ','))"


def hybrid_search(client, question, vector, groups, top=5):
    results = client.search(
        search_text=question,                                        # keyword (BM25)
        vector_queries=[VectorizedQuery(vector=vector, k_nearest_neighbors=50,
                                        fields="vector")],           # vector
        filter=security_filter(groups), vector_filter_mode="preFilter",
        query_type="semantic", semantic_configuration_name="sem",    # rerank
        select=["id", "content"], top=top)
    return [(r["id"], r["@search.score"]) for r in results]


class FakeAdapter(requests.adapters.BaseAdapter):
    def __init__(self):
        super().__init__()
        self.sent = []

    def send(self, request, **kwargs):
        body = json.loads(request.body) if request.body else {}
        self.sent.append((request.method, request.url, body))
        payload = ({"value": [{"@search.score": 0.03, "id": "travel", "content": "..."}]}
                   if "docs/search" in request.url else body)
        response = requests.Response()
        response.status_code, response.url, response.request = 200, request.url, request
        response.headers["content-type"] = "application/json"
        response.raw = io.BytesIO(json.dumps(payload).encode())
        return response

    def close(self):
        pass


def demo():
    adapter = FakeAdapter()
    session = requests.Session()
    session.mount("https://", adapter)
    options = {"transport": RequestsTransport(session=session)}
    key = AzureKeyCredential("fake")        # in Azure use DefaultAzureCredential and roles
    SearchIndexClient(ENDPOINT, key, **options).create_or_update_index(INDEX)
    client = SearchClient(ENDPOINT, "policies", key, **options)
    print("hits:", hybrid_search(client, "hotel cap", [0.1] * 1024, ["staff"]))
    for method, url, body in adapter.sent:
        print(method, url.split("?")[0].replace(ENDPOINT, ""))
    print("filter sent:", adapter.sent[-1][2]["filter"])
    try:
        security_filter(["hr') or true or ('"])
    except ValueError as error:
        print("rejected:", error)


if __name__ == "__main__":
    demo()
