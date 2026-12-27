"""Short-term memory (a window), long-term memory (a store), then LangGraph and Mem0."""
import os
import sqlite3
import tempfile
import time

import numpy as np

os.environ.setdefault("MEM0_TELEMETRY", "False")
EMBED = "BAAI/bge-small-en-v1.5"


class LongTermMemory:
    """Facts per user, with a source and a time, searchable by meaning. A new value replaces the old one."""

    def __init__(self, path=":memory:"):
        from sentence_transformers import SentenceTransformer
        self.encoder = SentenceTransformer(EMBED)
        self.db = sqlite3.connect(path)
        self.db.execute("create table if not exists memory(user text, key text, value text, source text, "
                        "at real, vector blob, primary key(user, key))")

    def write(self, user, key, value, source):
        vector = self.encoder.encode(f"{key}: {value}", normalize_embeddings=True).astype("float32")
        self.db.execute("insert or replace into memory values(?,?,?,?,?,?)",
                        (user, key, value, source, time.time(), vector.tobytes()))
        self.db.commit()  # without this a file database loses the write when the program ends

    def search(self, user, query, k=2):
        rows = self.db.execute("select key, value, vector from memory where user=?", (user,)).fetchall()
        q = self.encoder.encode(query, normalize_embeddings=True)
        scored = sorted(((float(np.frombuffer(v, "float32") @ q), key, value) for key, value, v in rows), reverse=True)
        return [(key, value, round(score, 2)) for score, key, value in scored[:k]]

    def forget(self, user):
        deleted = self.db.execute("delete from memory where user=?", (user,)).rowcount
        self.db.commit()
        return deleted


def window(messages, keep=4):
    """Short-term memory: the system message plus the latest `keep` messages."""
    return messages[:1] + messages[1:][-keep:]


def demo_own_store():
    memory = LongTermMemory()
    memory.write("u1", "city", "Pune", "chat 1")
    memory.write("u1", "preferred colour", "blue", "chat 1")
    memory.write("u1", "preferred colour", "green", "chat 4")  # the newer value wins
    memory.write("u2", "city", "Chennai", "chat 2")
    print("own store:", memory.search("u1", "which colour should the replacement be?"))
    print("other user sees:", memory.search("u2", "which colour should the replacement be?"))
    print("deleted rows for u1:", memory.forget("u1"), "->", memory.search("u1", "city"))


def demo_langgraph():
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.graph import START, MessagesState, StateGraph
    from langgraph.store.memory import InMemoryStore

    def echo(state):
        return {"messages": [("ai", f"I have {len(state['messages'])} messages in this thread.")]}

    graph = StateGraph(MessagesState)
    graph.add_node("echo", echo)
    graph.add_edge(START, "echo")
    app = graph.compile(checkpointer=InMemorySaver())  # short-term: saved per thread
    for thread, text in [("t1", "hello"), ("t1", "again"), ("t2", "new chat")]:
        out = app.invoke({"messages": [("user", text)]}, {"configurable": {"thread_id": thread}})
        print("langgraph", thread, "->", out["messages"][-1].content)

    store = InMemoryStore()  # long-term: shared across threads, organised by namespace
    store.put(("users", "u1"), "city", {"value": "Pune"})
    print("langgraph store:", store.get(("users", "u1"), "city").value, "| u2:", store.get(("users", "u2"), "city"))


def demo_mem0():
    """infer=False stores the text as given, so no language model is called."""
    from mem0 import Memory
    folder = tempfile.mkdtemp()
    os.environ.setdefault("OPENAI_API_KEY", "dummy-not-used")
    memory = Memory.from_config({
        "embedder": {"provider": "huggingface", "config": {"model": EMBED, "embedding_dims": 384}},
        "vector_store": {"provider": "qdrant", "config": {"path": folder, "embedding_model_dims": 384,
                                                          "on_disk": True}},
        "llm": {"provider": "openai", "config": {"model": "unused"}},
        "history_db_path": os.path.join(folder, "history.db")})
    memory.add("Prefers green for replacements", user_id="u1", infer=False)
    memory.add("Lives in Chennai", user_id="u2", infer=False)
    found = memory.search("which colour?", filters={"user_id": "u1"})
    print("mem0:", [r["memory"] for r in found["results"]])


if __name__ == "__main__":
    chat_log = [{"role": "system", "content": "s"}] + [{"role": "user", "content": str(i)} for i in range(10)]
    print("window keeps:", [m["content"] for m in window(chat_log)])
    demo_own_store()
    demo_langgraph()
    demo_mem0()
