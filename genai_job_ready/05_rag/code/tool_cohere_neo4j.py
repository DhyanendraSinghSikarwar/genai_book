"""Hosted reranking (Cohere) and a graph store (Neo4j) for chapter 5. Needs: cohere, neo4j.

The Cohere call runs against a fake server (request shape only). Neo4j is NOT RUN (no server).
"""
import json

import cohere
import httpx


def hosted_rerank(client, query, chunks, k=3):
    """Same job as the local cross-encoder in ex02. The text leaves your network."""
    out = client.rerank(model="rerank-v5.0-pro", query=query, documents=chunks, top_n=k)
    return [(chunks[r.index], r.relevance_score) for r in out.results]


# Permissions are part of the query: facts from hidden documents are never walked.
NEIGHBOURS = """
MATCH (a:Entity {name: $name})-[r:REL*1..2]-(b:Entity)
WHERE all(x IN r WHERE x.group IN $groups)
RETURN [x IN r | [startNode(x).name, x.verb, endNode(x).name]] AS facts
LIMIT 20
"""


def neighbourhood(uri, user, password, name, groups):
    """Graph RAG retrieval: the facts within two steps of one entity. NOT RUN."""
    from neo4j import GraphDatabase
    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        records, _, _ = driver.execute_query(NEIGHBOURS, name=name, groups=groups,
                                             database_="neo4j")
        return {tuple(fact) for row in records for fact in row["facts"]}


def fake(request):
    n = len(json.loads(request.content)["documents"])
    body = {"id": "x", "results": [{"index": n - 1, "relevance_score": 0.9},
                                   {"index": 0, "relevance_score": 0.1}]}
    return httpx.Response(200, json=body)


if __name__ == "__main__":
    client = cohere.ClientV2(api_key="test",
                             httpx_client=httpx.Client(transport=httpx.MockTransport(fake)))
    print(hosted_rerank(client, "lost laptop", ["VPN setup", "Report lost devices"], k=2))
