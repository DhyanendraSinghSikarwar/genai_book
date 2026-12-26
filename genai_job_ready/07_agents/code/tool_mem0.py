"""Mem0 as the memory layer, without an LLM: `infer=False` stores the text as given.

With `infer=True` (the default) Mem0 asks a model to extract and merge facts; NOT RUN here.
"""
import os
import tempfile

os.environ.setdefault("MEM0_TELEMETRY", "False")
os.environ.setdefault("MEM0_DIR", tempfile.mkdtemp())

from mem0 import Memory

config = {
    "embedder": {"provider": "huggingface", "config": {"model": "BAAI/bge-small-en-v1.5", "embedding_dims": 384}},
    "vector_store": {"provider": "qdrant", "config": {"path": tempfile.mkdtemp(), "embedding_model_dims": 384,
                                                      "on_disk": False}},
    "llm": {"provider": "openai", "config": {"api_key": "unused"}},      # never called with infer=False
    "history_db_path": os.path.join(tempfile.mkdtemp(), "history.db"),
}

memory = Memory.from_config(config)
memory.add("Prefers email, not phone calls.", user_id="C1", infer=False)
memory.add("Delivery address is in Pune.", user_id="C1", infer=False)
memory.add("Prefers phone calls.", user_id="C2", infer=False)

for hit in memory.search("How should we contact this customer?", filters={"user_id": "C1"}, top_k=2)["results"]:
    print(f"{hit['score']:.3f} {hit['memory']}")
memory.delete_all(user_id="C1")
print("after delete:", memory.get_all(filters={"user_id": "C1"})["results"])
memory.vector_store.client.close()
