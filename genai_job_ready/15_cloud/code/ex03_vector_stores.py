"""Two AWS vector stores with a permission filter: S3 Vectors and OpenSearch Serverless.

NOT RUN against AWS. S3 Vectors calls are checked with botocore Stubber. OpenSearch
requests go through the real opensearch-py client into a fake connection that records them.
"""
import io
import json

import boto3
from botocore.response import StreamingBody
from botocore.stub import Stubber
from opensearchpy import AWSV4SignerAuth, Connection, OpenSearch, RequestsHttpConnection

from policies import allowed_groups

REGION = "ap-south-1"
EMBED_MODEL = "amazon.titan-embed-text-v2:0"       # served inside ap-south-1
DIM = 1024


def embed(bedrock, text):
    reply = bedrock.invoke_model(modelId=EMBED_MODEL, body=json.dumps(
        {"inputText": text, "dimensions": DIM, "normalize": True}))
    return json.loads(reply["body"].read())["embedding"]


def s3_put(s3v, bucket, index, docs, vectors):
    s3v.put_vectors(vectorBucketName=bucket, indexName=index, vectors=[
        {"key": d["id"], "data": {"float32": v},
         "metadata": {"groups": d["groups"], "current": d["current"], "text": d["text"]}}
        for d, v in zip(docs, vectors)])


def s3_query(s3v, bucket, index, vector, groups, k=3):
    # {"groups": "hr"} matches when the stored list contains "hr".
    where = {"$and": [{"current": True},
                      {"$or": [{"groups": g} for g in allowed_groups(groups)]}]}
    return s3v.query_vectors(vectorBucketName=bucket, indexName=index, topK=k,
                             queryVector={"float32": vector}, filter=where,
                             returnMetadata=True, returnDistance=True)["vectors"]


INDEX_BODY = {"settings": {"index.knn": True}, "mappings": {"properties": {
    "vector": {"type": "knn_vector", "dimension": DIM, "space_type": "cosinesimil",
               "method": {"name": "hnsw"}},
    "text": {"type": "text"}, "groups": {"type": "keyword"},
    "current": {"type": "boolean"}}}}


def knn_query(vector, groups, k=3):
    # The filter sits INSIDE knn, so it is applied during the search, not after it.
    return {"size": k, "_source": ["text"], "query": {"knn": {"vector": {
        "vector": vector, "k": k, "filter": {"bool": {"must": [
            {"term": {"current": True}},
            {"terms": {"groups": allowed_groups(groups)}}]}}}}}}


def opensearch_client(host):
    """The real client for a serverless collection. The service name is "aoss"."""
    auth = AWSV4SignerAuth(boto3.Session().get_credentials(), REGION, "aoss")
    return OpenSearch(hosts=[{"host": host, "port": 443}], http_auth=auth, use_ssl=True,
                      verify_certs=True, connection_class=RequestsHttpConnection)


class Recording(Connection):
    """Offline stand-in for the network layer."""
    sent = []

    def perform_request(self, method, url, params=None, body=None, **kwargs):
        Recording.sent.append((method, url, json.loads(body) if body else None))
        return 200, {}, json.dumps({"hits": {"hits": []}, "acknowledged": True})


def demo():
    fake = dict(region_name=REGION, aws_access_key_id="x", aws_secret_access_key="x")
    bedrock = boto3.client("bedrock-runtime", **fake)
    data = json.dumps({"embedding": [0.1] * DIM, "inputTextTokenCount": 3}).encode()
    with Stubber(bedrock) as stub:
        stub.add_response("invoke_model", {"contentType": "application/json",
                          "body": StreamingBody(io.BytesIO(data), len(data))})
        vector = embed(bedrock, "annual leave")
    print("embedding length:", len(vector))

    s3v = boto3.client("s3vectors", **fake)
    doc = {"id": "travel", "groups": ["all"], "current": True, "text": "Hotel cap..."}
    with Stubber(s3v) as stub:
        stub.add_response("put_vectors", {})
        stub.add_response("query_vectors", {"distanceMetric": "cosine", "vectors": [
            {"key": "travel", "distance": 0.12, "metadata": {"text": "Hotel cap..."}}]})
        s3_put(s3v, "acme-vectors", "policies", [doc], [vector])
        hits = s3_query(s3v, "acme-vectors", "policies", vector, ["staff"])
    print("s3 vectors hit:", hits[0]["key"], hits[0]["distance"])

    client = OpenSearch(hosts=[{"host": "example"}], connection_class=Recording)
    client.indices.create(index="policies", body=INDEX_BODY)
    client.search(index="policies", body=knn_query([0.0] * DIM, ["hr"]))
    for method, url, body in Recording.sent:
        print("opensearch:", method, url)
    print("filter:", Recording.sent[-1][2]["query"]["knn"]["vector"]["filter"]["bool"]["must"][1])


if __name__ == "__main__":
    demo()
