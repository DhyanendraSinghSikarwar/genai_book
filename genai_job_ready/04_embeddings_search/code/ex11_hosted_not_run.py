"""NOT RUN: no API keys or servers were available. Each function was checked only for importable
SDKs and parameter names (cohere 7.4.0, voyageai 0.6.1, pinecone 11.1.0, elasticsearch 9.6.2,
google-genai 3.12.0, openai 3.76.1, weaviate-client 4.25.1). Read the vendor docs before use.
"""
import os


def openai_embed(texts):
    from openai import OpenAI
    r = OpenAI().embeddings.create(model="text-embedding-3-small", input=texts, dimensions=512)
    return [d.embedding for d in r.data]


def cohere_embed(texts, input_type="search_document"):        # use "search_query" for queries
    import cohere
    r = cohere.ClientV2().embed(model="embed-v5.0-fast", texts=texts, input_type=input_type,
                                output_dimension=1024, embedding_types=["int8"])
    return r.embeddings.int8


def voyage_embed(texts, input_type="document"):               # use "query" for queries
    import voyageai
    return voyageai.Client().embed(texts, model="voyage-4", input_type=input_type,
                                   output_dimension=512).embeddings


def gemini_embed(texts, is_query=False):
    """gemini-embedding-2 returns ONE combined vector when you pass several inputs in one call, so call it
    once per text (or use the Batch API). It has no task_type: the task goes into the text itself."""
    from google import genai
    from google.genai import types
    client = genai.Client()
    out = []
    for t in texts:
        prompt = f"task: search result | query: {t}" if is_query else f"title: none | text: {t}"
        r = client.models.embed_content(model="gemini-embedding-2", contents=prompt,
                                        config=types.EmbedContentConfig(output_dimensionality=768))
        out.append(r.embeddings[0].values)
    return out


def pinecone_search(vector, tenant):
    from pinecone import Pinecone
    index = Pinecone(api_key=os.environ["PINECONE_API_KEY"]).Index("docs")
    return index.query(vector=vector, top_k=10, namespace=tenant, filter={"year": {"$eq": 2026}},
                       include_metadata=True)


def weaviate_hybrid(text, vector):
    import weaviate
    with weaviate.connect_to_local() as client:
        docs = client.collections.get("Docs")
        return docs.query.hybrid(query=text, vector=vector, alpha=0.5, limit=10)   # alpha 1 = dense only


def elasticsearch_hybrid(text, vector):
    """Also the shape for OpenSearch in spirit, but OpenSearch uses a different query language."""
    from elasticsearch import Elasticsearch
    es = Elasticsearch(os.environ["ES_URL"])
    return es.search(index="docs", retriever={"rrf": {"retrievers": [
        {"standard": {"query": {"match": {"text": text}}}},
        {"knn": {"field": "embedding", "query_vector": vector, "k": 10, "num_candidates": 100}},
    ]}}, size=10)
