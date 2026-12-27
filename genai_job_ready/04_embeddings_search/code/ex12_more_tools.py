"""Four more tools that work without a server or account. Run in the requirements-tools.txt environment.

ScaNN and Unstructured do real work. Vespa only builds the schema (no server). Textract answers from a
stub, so it checks the request and the parsing code, not the service. Set CH04_CACHE as for ex02.
"""
import os

os.environ.setdefault("DO_NOT_TRACK", "true")          # stops the usage ping some libraries send

import numpy as np

from data import cached


def missing():
    raise SystemExit("run ex02_dense_hybrid.py first")


def unit(v):
    return (v / np.linalg.norm(v, axis=1, keepdims=True)).astype("float32")


def scann_demo():
    """Tree (partition), then compressed scoring, then exact reorder: IVF + PQ + rescoring in one builder."""
    import scann
    D = unit(cached("scifact_bge_docs_raw", missing))
    Q = unit(cached("scifact_bge_q_test_raw", missing))
    truth = np.argsort(-(Q @ D.T), axis=1)[:, :10]
    index = (scann.scann_ops_pybind.builder(D, 10, "dot_product")
             .tree(num_leaves=70, num_leaves_to_search=10, training_sample_size=len(D))
             .score_ah(2, anisotropic_quantization_threshold=0.2)
             .reorder(100)
             .build())
    for leaves in (2, 10, 70):
        found, _ = index.search_batched(Q, leaves_to_search=leaves)
        recall = np.mean([len(set(f) & set(t)) / 10 for f, t in zip(found, truth)])
        print(f"ScaNN, search {leaves:>2} of 70 leaves: recall@10 {recall:.3f} against exact search")


def unstructured_demo():
    """Typed elements instead of one string, so headings can become chunk metadata."""
    from unstructured.partition.html import partition_html
    html = "<h1>Leave policy</h1><p>Every employee gets 24 days of annual leave.</p><ul><li>Apply early.</li></ul>"
    for element in partition_html(text=html):
        print(f"Unstructured: {element.category:14} {element.text}")


def vespa_schema():
    """Vespa keeps BM25, vectors and the ranking formula in one application package."""
    from vespa.package import HNSW, ApplicationPackage, Field, RankProfile
    app = ApplicationPackage(name="claims")
    app.schema.add_fields(
        Field(name="text", type="string", indexing=["index", "summary"], index="enable-bm25"),
        Field(name="embedding", type="tensor<float>(x[384])", indexing=["attribute", "index"],
              ann=HNSW(distance_metric="angular", max_links_per_node=16, neighbors_to_explore_at_insert=200)),
    )
    app.schema.add_rank_profile(RankProfile(
        name="hybrid", inputs=[("query(q)", "tensor<float>(x[384])")],
        first_phase="bm25(text) + 10 * closeness(field, embedding)"))   # the weight 10 is an example
    print(app.schema.schema_to_text)


def textract_stubbed():
    """OCR for a scanned page. The stub replaces AWS; boto3 still validates the parameter names."""
    import boto3
    from botocore.stub import Stubber
    client = boto3.client("textract", region_name="ap-south-1",
                          aws_access_key_id="test", aws_secret_access_key="test")
    image = {"Bytes": b"not a real image"}
    with Stubber(client) as stub:
        stub.add_response("detect_document_text",
                          {"Blocks": [{"BlockType": "LINE", "Text": "Hotel cap INR 7000", "Confidence": 99.0}]},
                          {"Document": image})
        response = client.detect_document_text(Document=image)
    lines = [b["Text"] for b in response["Blocks"] if b["BlockType"] == "LINE"]
    print("Textract (stubbed) lines:", lines)


if __name__ == "__main__":
    scann_demo()
    unstructured_demo()
    vespa_schema()
    textract_stubbed()
