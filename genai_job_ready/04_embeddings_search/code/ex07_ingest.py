"""Ingestion: parse, chunk, incremental sync with deletes, and migration to a new embedding model.

Uses its own database (CH04_DSN) and drops the tables documents, chunks_a, chunks_b and view live_chunks.
"""
import hashlib
import os
import re
import time
from collections import Counter
from html.parser import HTMLParser
from multiprocessing import Pool

import psycopg
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

from data import corpus

DSN = os.getenv("CH04_DSN", "postgresql://postgres:postgres@localhost:5432/ch04")
MODELS = {"a": "BAAI/bge-small-en-v1.5", "b": "sentence-transformers/all-MiniLM-L6-v2"}   # both 384 dims
PIPELINE = "parser1-chunk60"          # change it whenever parsing or chunking changes


class Blocks(HTMLParser):
    """HTML -> (heading, text) blocks. Real projects use a parsing library; the idea is the same."""

    def __init__(self):
        super().__init__()
        self.blocks, self.tag, self.heading = [], None, ""

    def handle_starttag(self, tag, attrs):
        if tag in ("h1", "h2", "p", "li", "footer"):
            self.tag = tag

    def handle_endtag(self, tag):
        if tag == self.tag:          # </b> or </a> inside a paragraph must not end the paragraph
            self.tag = None

    def handle_data(self, data):
        text = " ".join(data.split())
        if text and self.tag in ("h1", "h2"):
            self.heading = text
        elif text and self.tag:
            self.blocks.append((self.heading, text))


def parse(html):
    p = Blocks()
    p.feed(html)
    return p.blocks


def boilerplate(pages, share=0.6):
    """Lines that repeat on most pages are headers or footers, whatever they say."""
    seen = Counter(text for blocks in pages for text in {t for _, t in blocks})
    return {t for t, n in seen.items() if len(pages) >= 3 and n / len(pages) >= share}


def chunk(blocks, max_words=60, skip=frozenset()):
    """Pack whole sentences under the same heading, never crossing a heading."""
    out, heading, current = [], None, []
    for head, text in blocks:
        if text in skip:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            full = sum(len(s.split()) for s in current) + len(sentence.split()) > max_words
            if current and (head != heading or full):
                out.append((heading, " ".join(current)))
                current = []
            heading = head
            current.append(sentence)
    if current:
        out.append((heading, " ".join(current)))
    return out


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def setup(con):
    con.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(con)
    con.execute("DROP VIEW IF EXISTS live_chunks")
    con.execute("DROP TABLE IF EXISTS chunks_a, chunks_b, documents")
    con.execute("CREATE TABLE documents(source_id text PRIMARY KEY, content_hash text NOT NULL)")
    for v in MODELS:
        con.execute(f"""CREATE TABLE chunks_{v}(source_id text REFERENCES documents ON DELETE CASCADE,
            ord int, heading text, body text, chunk_hash text, embedding vector(384) NOT NULL,
            PRIMARY KEY (source_id, ord))""")
    con.execute("CREATE VIEW live_chunks AS SELECT * FROM chunks_a")


def sync(con, sources, encoder, allow_mass_delete=False):
    """Make the index match `sources` (source_id -> html). Safe to run again at any time."""
    stats = Counter()
    known = dict(con.execute("SELECT source_id, content_hash FROM documents").fetchall())
    gone = set(known) - set(sources)
    if known and len(gone) > len(known) / 2 and not allow_mass_delete:
        raise RuntimeError(f"refusing to delete {len(gone)} of {len(known)} documents; is the source list broken?")
    skip = boilerplate([parse(h) for h in sources.values()])
    for sid, html in sources.items():
        digest = sha(PIPELINE + html + "".join(sorted(skip)))
        if known.get(sid) == digest:
            stats["docs unchanged"] += 1
            continue
        pieces = chunk(parse(html), skip=skip)
        with con.transaction():                               # readers see old or new, never half
            old = dict(con.execute("SELECT chunk_hash, embedding FROM chunks_a WHERE source_id=%s", (sid,)).fetchall())
            texts = [f"{h}. {b}" for h, b in pieces]
            new = [t for t in texts if sha(t) not in old]
            vectors = dict(zip(map(sha, new), encoder.encode(new, normalize_embeddings=True))) if new else {}
            con.execute("INSERT INTO documents VALUES (%s,%s) ON CONFLICT (source_id) "
                        "DO UPDATE SET content_hash = EXCLUDED.content_hash", (sid, digest))
            con.execute("DELETE FROM chunks_a WHERE source_id=%s", (sid,))
            for i, ((h, b), t) in enumerate(zip(pieces, texts)):
                vec = vectors[sha(t)] if sha(t) in vectors else old[sha(t)]
                con.execute("INSERT INTO chunks_a VALUES (%s,%s,%s,%s,%s,%s)", (sid, i, h, b, sha(t), vec))
        stats["docs written"] += 1
        stats["chunks embedded"] += len(new)
        stats["chunks reused"] += len(texts) - len(new)
    for sid in gone:
        con.execute("DELETE FROM documents WHERE source_id=%s", (sid,))     # chunks cascade
        stats["docs deleted"] += 1
    return dict(stats)


def backfill(con, encoder, batch=2, max_batches=None):
    """Fill chunks_b in small batches. Restartable: it only takes rows that are not there yet."""
    done = 0
    while max_batches is None or done < max_batches:
        rows = con.execute("""SELECT a.source_id, a.ord, a.heading, a.body, a.chunk_hash FROM chunks_a a
            LEFT JOIN chunks_b b USING (source_id, ord) WHERE b.ord IS NULL LIMIT %s""", (batch,)).fetchall()
        if not rows:
            break
        vectors = encoder.encode([f"{r[2]}. {r[3]}" for r in rows], normalize_embeddings=True)
        for r, v in zip(rows, vectors):
            con.execute("INSERT INTO chunks_b VALUES (%s,%s,%s,%s,%s,%s)", (*r, v))
        done += 1
    return con.execute("SELECT count(*) FROM chunks_b").fetchone()[0]


def page(title, *paragraphs):
    body = "".join(f"<h2>{p[3:]}</h2>" if p.startswith("## ") else f"<p>{p}</p>" for p in paragraphs)
    return f"<h1>{title}</h1>{body}<footer>Acme India. Internal use only.</footer>"


PAGES = {
    "leave": page("Leave policy", "Every employee gets 24 days of annual leave. Up to 10 days carry forward."),
    "travel": page("Travel policy", "## Flights", "Economy class is required for domestic flights.",
                   "## Hotels", "Hotel cap in metro cities is INR 7000."),
    "laptop": page("Lost devices", "Report a lost or stolen laptop to IT within 2 hours."),
    "password": page("Password rules", "Passwords need at least 14 characters."),
}


def main():
    ea, eb = (SentenceTransformer(MODELS[v], device="cpu") for v in "ab")
    with psycopg.connect(DSN, autocommit=True) as con:
        setup(con)
        sources = dict(PAGES)
        print("first run     ", sync(con, sources, ea))
        print("same again    ", sync(con, sources, ea))
        sources["travel"] = page("Travel policy", "## Flights", "Economy class is required for domestic flights.",
                                 "## Hotels", "Hotel cap in metro cities is INR 8000.")
        del sources["password"]
        print("edit + delete ", sync(con, sources, ea))
        print("footer chunks in index:", con.execute(
            "SELECT count(*) FROM chunks_a WHERE body LIKE '%%Internal use only%%'").fetchone()[0])
        try:
            sync(con, {}, ea)
        except RuntimeError as err:
            print("empty source list:", err)

        print("\nmigration to model b")
        print("backfilled after an interrupted first pass:", backfill(con, eb, max_batches=1))
        print("backfilled after restart:", backfill(con, eb))
        questions = ["My notebook computer was stolen", "How many holidays can I keep for next year?",
                     "What can I spend on a room in Mumbai?"]
        for q in questions:                                   # shadow test: ask both, serve only a
            top = []
            for table, enc in (("chunks_a", ea), ("chunks_b", eb)):
                v = enc.encode(q, normalize_embeddings=True)
                top.append(con.execute(f"SELECT source_id FROM {table} ORDER BY embedding <=> %s LIMIT 1", (v,)).fetchone()[0])
            print(f"  {q!r}: live={top[0]} shadow={top[1]}")
        con.execute("CREATE OR REPLACE VIEW live_chunks AS SELECT * FROM chunks_b")    # the switch
        print("live now reads b; rollback = point the view back at chunks_a")
        print("note: sync() above writes only chunks_a; during a real migration, write to both")

    docs = corpus()[1]
    pages = [[("", d)] for d in docs] * 4
    for workers in (1, 4):
        start = time.perf_counter()
        if workers == 1:
            n = sum(len(chunk(p)) for p in pages)
        else:
            with Pool(workers) as pool:
                n = sum(map(len, pool.map(chunk, pages, chunksize=200)))
        print(f"chunking {len(pages)} documents, {workers} process(es): {n} chunks in {time.perf_counter() - start:.1f}s")


if __name__ == "__main__":
    main()
