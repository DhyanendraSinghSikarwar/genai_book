"""NOT RUN: these need a server, an account or a package that does not install on this setup.

Class, method and parameter names were read from the installed or downloaded packages (redis 8.2.1,
pymongo 4.20.3, turbopuffer 3.5.1, pylate 1.6.0, ragatouille 0.0.9, llama_cloud 2.21.0,
azure-ai-documentintelligence 1.0.2, diskannpy 0.7.0, apache-airflow-task-sdk 1.4.1).
Behaviour was not checked. Read the vendor documentation before use.
"""
import os


def redis_vector(vector_bytes):
    """Needs Redis 8 or a server with the search module; Redis 7 alone has no vector search."""
    import redis
    from redis.commands.search.field import TagField, TextField, VectorField
    from redis.commands.search.index_definition import IndexDefinition, IndexType
    from redis.commands.search.query import Query
    r = redis.Redis()
    index = r.ft("claims")
    index.create_index(
        [TextField("text"), TagField("tenant"),
         VectorField("embedding", "HNSW", {"TYPE": "FLOAT32", "DIM": 384, "DISTANCE_METRIC": "COSINE"})],
        definition=IndexDefinition(prefix=["doc:"], index_type=IndexType.HASH))
    query = (Query("(@tenant:{acme})=>[KNN 10 @embedding $v AS dist]")
             .sort_by("dist").return_fields("text", "dist").dialect(2))
    return index.search(query, query_params={"v": vector_bytes})


def mongodb_atlas(vector):
    """Atlas Vector Search: a search index, then an aggregation stage."""
    from pymongo import MongoClient
    from pymongo.operations import SearchIndexModel
    docs = MongoClient(os.environ["MONGODB_URI"]).app.claims
    docs.create_search_index(SearchIndexModel(name="vec", type="vectorSearch", definition={"fields": [
        {"type": "vector", "path": "embedding", "numDimensions": 384, "similarity": "cosine"},
        {"type": "filter", "path": "tenant"}]}))
    return list(docs.aggregate([{"$vectorSearch": {
        "index": "vec", "path": "embedding", "queryVector": vector, "numCandidates": 100, "limit": 10,
        "filter": {"tenant": "acme"}}}]))


def turbopuffer_search(vector):
    """Vectors kept in object storage; one namespace per tenant is the usual pattern."""
    from turbopuffer import Turbopuffer
    ns = Turbopuffer(api_key=os.environ["TURBOPUFFER_API_KEY"], region=os.environ["TPUF_REGION"]).namespace("acme")
    ns.write(upsert_rows=[{"id": 1, "vector": vector, "text": "example"}], distance_metric="cosine_distance")
    return ns.query(rank_by=("vector", "ANN", vector), top_k=10, include_attributes=["text"])


def pylate_colbert(docs, ids, queries):
    """ColBERT with an index, instead of the hand-written loop in ex05."""
    from pylate import indexes, models, retrieve
    model = models.ColBERT(model_name_or_path="colbert-ir/colbertv2.0")
    index = indexes.PLAID(index_folder="plaid", index_name="claims", override=True)
    index.add_documents(documents_ids=ids, documents_embeddings=model.encode(docs, is_query=False))
    return retrieve.ColBERT(index=index).retrieve(queries_embeddings=model.encode(queries, is_query=True), k=10)


def ragatouille_colbert(docs, question):
    """A shorter wrapper around ColBERT. Check that it still installs with your other versions."""
    from ragatouille import RAGPretrainedModel
    rag = RAGPretrainedModel.from_pretrained("colbert-ir/colbertv2.0")
    rag.index(collection=docs, index_name="claims")
    return rag.search(question, k=10)


def diskann_memory(vectors):
    """diskannpy has no build for this Python (3.13). build_disk_index is the SSD version."""
    import diskannpy
    diskannpy.build_memory_index(data=vectors, distance_metric="l2", index_directory="dann",
                                 complexity=64, graph_degree=32, num_threads=4)
    index = diskannpy.StaticMemoryIndex(index_directory="dann", num_threads=4, initial_search_complexity=64)
    return index.search(vectors[0], k_neighbors=10, complexity=64)


def llamaparse(path):
    """Hosted parser that returns Markdown. Your file leaves your systems."""
    from llama_cloud import LlamaCloud
    client = LlamaCloud(api_key=os.environ["LLAMA_CLOUD_API_KEY"])
    with open(path, "rb") as f:
        return client.parsing.parse(upload_file=f, tier="agentic", version="latest", expand=["markdown"])


def azure_document_intelligence(path):
    from azure.ai.documentintelligence import DocumentIntelligenceClient
    from azure.core.credentials import AzureKeyCredential
    client = DocumentIntelligenceClient(os.environ["DI_ENDPOINT"], AzureKeyCredential(os.environ["DI_KEY"]))
    with open(path, "rb") as f:
        return client.begin_analyze_document("prebuilt-layout", f, output_content_format="markdown").result()


def airflow_ingestion_dag(list_changed, embed_and_store, delete_missing):
    """Put this in a DAG file. Airflow schedules the steps and retries them; your functions do the work."""
    from airflow.sdk import dag, task

    @dag(schedule="@hourly", catchup=False)
    def sync_search_index():
        @task(retries=3)
        def changed():
            return list_changed()

        @task(retries=3)
        def embed(source_ids):
            embed_and_store(source_ids)

        @task
        def delete():
            delete_missing()

        embed(changed()) >> delete()

    return sync_search_index()
