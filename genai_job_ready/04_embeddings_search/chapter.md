# Chapter 4: Embeddings and Search

Checked on 26 December 2026. Code: [code/](code/). Project: [project_P4.md](project_P4.md). Voice version: [spoken.md](spoken.md).

**Search** means: given a question, put the most useful items at the top of a list. This chapter is the engine under RAG ([chapter 5](../05_rag/chapter.md)), and also under product search, support search, recommendations and code search.

## 0. Chapter plan
- You will be able to: explain embeddings, BM25 and ANN indexes from first principles; measure a search system; choose a vector store and defend it; run ingestion and change models safely.
- Order: problem, theory, steps, variations and tools, production, code and results, failures, interview, exercises, sources.
- Time: about 2 weeks at 10 hours a week, including project P4.
- Already covered in chapter 5, so only linked here: [hybrid search and RRF](../05_rag/chapter.md#42-hybrid-search), [reranking](../05_rag/chapter.md#43-reranking), [chunking-related patterns](../05_rag/chapter.md#47-parent-document-and-sentence-window), [access control](../05_rag/chapter.md#419-access-control).

## 1. The business problem

Acme Research (a made-up company) has thousands of paper abstracts. A scientist types a claim, such as "drug X lowers blood pressure", and needs the papers that support or contradict it.

| Approach | What goes wrong |
|---|---|
| Database `LIKE '%drug X%'` | No ranking; misses other wordings; slow on large tables |
| Keyword search only | "heart attack" does not find "myocardial infarction" |
| Embedding search only | Can miss an exact gene name, code or number |
| Ask a language model | It does not have your papers, and may invent one |

Success is measurable: **the relevant paper is in the top 10** (recall), **near the top** (ranking), **fast**, **cheap**, and **up to date**.

## 2. Theory

### 2.1 The map

```mermaid
flowchart LR
  subgraph Offline
    F[Files] --> P[Parse] --> C[Chunk] --> E[Embed] --> I[(Inverted index + vector index + metadata)]
  end
  subgraph Online
    Q[Query] --> QE[Tokenise / embed] --> S[Candidates from BM25 and ANN] --> U[Fuse] --> R[Rerank] --> T[Top results]
  end
  I --> S
```

### 2.2 Words you need

| Term | Meaning |
|---|---|
| Embedding | A list of numbers for a text; texts with similar meaning get nearby lists |
| Dense vector | Every position has a value, for example 384 of them |
| Sparse vector | Very long (one position per word), almost all zeros |
| Inverted index | For each word, the list of documents that contain it |
| Bi-encoder | Encodes query and document separately |
| Cross-encoder | Reads query and document together; accurate and slow |
| Late interaction | One vector per token, compared at query time |
| Exact search | Compare the query with every vector |
| ANN | Approximate nearest neighbour: skips most vectors, may miss some |
| Recall@k | Share of the relevant items found in the top k |
| ANN recall | Share of the exact top k that the approximate index also returns |
| Quantisation | Storing each number, or group of numbers, in fewer bits |
| Selectivity | The share of rows that pass a filter |

### 2.3 Embeddings

A **tokenizer** splits text into pieces (chapter 1). An encoder (a transformer) produces one vector per token. **Pooling** turns them into one vector: take the first token (**CLS pooling**, used by the BGE models) or average them (**mean pooling**). Use what the model was trained with.

Picture a library that shelves passages by what they are about, not by title. The embedding is the shelf position. Search means walking to the query's position and taking the nearest books.

Rules that follow:
- Index and query with the **same model and version**. Vectors from two models are not comparable, even with the same length. (Exception: a vendor states that a model family shares one space.)
- Many models are **asymmetric**: the query gets a prefix or an `input_type`, the document does not. Read the model card.
- Text longer than the model's limit is cut off silently by many libraries.

### 2.4 How embedding models are trained: contrastive learning

Training uses pairs that belong together: (question, answering passage). **Contrastive learning** pulls each pair together and pushes other texts away.

```mermaid
flowchart LR
  Q1[query 1] -- pull --> D1[its passage]
  Q1 -. push .-> D2[other passages in the batch]
  Q1 -. push harder .-> H[hard negative: similar words, wrong answer]
```

For a batch of N pairs, build the N x N table of similarities. Row i should pick column i. The loss is ordinary cross-entropy over the row, called **InfoNCE**:

`loss_i = -log( exp(sim(q_i, d_i)/t) / sum_j exp(sim(q_i, d_j)/t) )`

| Idea | Meaning | Why it matters |
|---|---|---|
| In-batch negatives | Other pairs' passages are the wrong answers | Free negatives; larger batches usually help |
| Temperature `t` | Divides similarities before softmax | Small `t` punishes near misses strongly |
| Hard negatives | Wrong passages that look right (often BM25 results) | Teaches fine differences |
| False negative | A "negative" that is actually correct | Hurts training; mask or filter it |
| Distillation | Learn to copy scores of a stronger model | How many small retrievers get good |

This is why a general model can fail on your data: it never saw your pairs. Section 6.8 fine-tunes one.

### 2.5 Similarity measures

| Measure | Formula | Note |
|---|---|---|
| Dot product | `a . b` | Affected by length of the vectors |
| Cosine | `a . b / (len a x len b)` | Direction only |
| Euclidean (L2) | `len(a - b)` | Smaller is nearer |
| Hamming | number of differing bits | For binary vectors |

For vectors of length 1 (**normalised**): `L2² = 2 - 2 x cosine`, so cosine, dot and L2 give the same order. Normalise once at write time, and tell the index which measure you use. A score such as 0.82 is **not** a probability and is not comparable across models.

### 2.6 Matryoshka: vectors you can cut

**Matryoshka representation learning** (named after nested dolls) applies the training loss to the first 64, 128, 256 ... numbers as well as to the whole vector. So a prefix of the vector is itself a usable embedding. You cut, **normalise again**, and store less. Cutting a model that was not trained this way usually loses more (6.4 shows where this held and where it did not). A common pattern: search with short vectors, rescore the top hits with full ones.

### 2.7 Making each number smaller

| Format | Bytes for 768 dims | How | Typical use |
|---|---|---|---|
| float32 | 3,072 | original | default |
| float16 ("half") | 1,536 | fewer bits per number | almost free saving |
| int8 (scalar) | 768 | map each dimension's range to 256 steps | large corpora |
| binary | 96 | keep only the sign | first pass, then **rescore** |
| PQ | e.g. 48 | split into pieces, store the id of the nearest learned centre | very large corpora |

**Rescoring**: fetch, say, 100 candidates with the small codes, then order them with full vectors kept on disk.

### 2.8 BM25: keyword ranking from first principles

Start with counting matching words, then fix three problems.

1. Rare words say more than common ones: **IDF** (inverse document frequency).
2. The tenth repeat of a word adds little: **saturation**, set by `k1`.
3. Long documents contain more words by chance: **length correction**, set by `b`.

```
score(q, d) = sum over query words w of
              IDF(w) * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(d) / average_len))
IDF(w) = ln(1 + (N - df + 0.5) / (df + 0.5))
```
`tf` = times w appears in d; `df` = documents containing w; `N` = all documents. Usual start: `k1` between 1.2 and 2, `b` = 0.75. The **tokenizer** (lowercasing, stemming, stop words, how codes like `SEC-4012` are split) often matters as much as the formula. **BM25F** adds different weights for fields such as title and body.

The **inverted index** makes it fast: only documents containing a query word are scored.

### 2.9 Dense, sparse, learned sparse, late interaction

```mermaid
flowchart TB
  subgraph Sparse
    A[BM25: counts of the words present]
    B[SPLADE: a network chooses words and weights, including words not in the text]
  end
  subgraph Dense
    C[Bi-encoder: one vector per text]
    D[ColBERT: one vector per token, MaxSim at query time]
    E[Cross-encoder: reads the pair, no precomputed vector]
  end
```

- **SPLADE** (sparse lexical and expansion model): a transformer outputs a weight for every vocabulary word; a penalty keeps most at zero. It stays usable with an inverted index and adds related words (**expansion**).
- **ColBERT**: keeps a small vector for every token. Score = for each query token, take its best match in the document, then add these up (**MaxSim**). It can see which word matched which, at the price of much more storage.

### 2.10 ANN indexes

Exact search costs `vectors x dimensions` per query. It is the right answer for small sets and the yardstick for all indexes.

```mermaid
flowchart TD
  subgraph HNSW
    T[Top layer: few nodes, long jumps] --> M[Middle layer] --> B[Bottom layer: every vector, short links]
  end
  subgraph IVF
    Q[Query] --> N[Find the nearest cluster centres] --> L[Scan only those lists]
  end
```

| Index | Idea | Knobs | Strength | Weakness |
|---|---|---|---|---|
| Flat | compare all | none | exact | slow at scale |
| **HNSW** (Hierarchical Navigable Small World) | layered graph; walk greedily toward the query | `M` links per node, `efConstruction` build effort, `efSearch` query effort | high recall at low latency, supports adds | memory, slow build, deletes leave holes |
| **IVF** (inverted file) | k-means clusters; scan a few | `nlist` clusters, `nprobe` clusters scanned | little extra memory, simple | needs training data; drifts when data changes; needs more scanning than HNSW for the same recall |
| **PQ** | compress vectors | bytes per vector | tiny memory | lower recall without rescoring |
| IVF-PQ | both | all of them | billions of vectors | tuning |
| DiskANN family | graph kept mostly on SSD | beam width | huge sets, little RAM | disk latency |

Everything is a trade between **recall, latency, memory, build time and update cost**. There is no best index.

### 2.11 Filtering

"Top 10, but only documents from 2026 that this user may read."

| Way | How | Risk |
|---|---|---|
| Post-filter | search, then drop rows | returns too few, sometimes none |
| Pre-filter, exact | select rows, compare all of them | slow when many rows pass; perfect when few pass |
| Filter-aware ANN | check the filter while walking the graph | depends on the engine |
| Iterative scan | keep scanning until k rows pass | more latency |
| Partition or namespace | one index per tenant or year | many small indexes to manage |

Permissions are a filter that must never be skipped: see [chapter 5, access control](../05_rag/chapter.md#419-access-control).

### 2.12 Ranking metrics

| Metric | Question it answers | Use when |
|---|---|---|
| recall@k | Did we find the relevant items? | first-stage retrieval |
| precision@k | How much of the top k is relevant? | user reads all k |
| MRR | How high is the first relevant item? | one right answer |
| nDCG@k | Are relevant items near the top, more relevant ones first? | graded relevance, the usual search metric |
| MAP | Precision at the position of each relevant item, averaged, then averaged over queries | many relevant items |
| Hit rate | Any relevant item in the top k? | simple reporting |

`DCG = sum of gain / log2(position + 1)`; `nDCG = DCG / best possible DCG`. Online you also watch click-through, rewrites of the same query and "no result" rate. Clicks are biased toward the top positions. See [chapter 6](../06_evaluation/chapter.md).

## 3. How it works, step by step

| Step | Do | Common mistake |
|---|---|---|
| 1 Collect queries and labels | 100+ real questions with the right documents | judging by a few demos |
| 2 Parse | text, headings, tables out of files | silent empty output from scans |
| 3 Clean and chunk | remove headers and footers; split by structure | cutting tables and sentences |
| 4 BM25 baseline | with a sensible tokenizer | skipping the baseline |
| 5 Dense baseline, exact | one embedding model, no ANN yet | tuning ANN before quality |
| 6 Fuse, rerank | [chapter 5](../05_rag/chapter.md#42-hybrid-search) | gains inside the noise |
| 7 Add an ANN index | only when exact search is too slow | not measuring ANN recall |
| 8 Operate | incremental sync, deletes, monitoring, migration | no delete path |

## 4. Variations and tools

### 4.1 Retrieval methods

| Method | What | Use when | Not when | Example |
|---|---|---|---|---|
| BM25 | word ranking | IDs, names, codes; cheap baseline | questions use other words | error `SEC-4012` |
| Dense bi-encoder | one vector | paraphrases, other languages | exact strings matter most | "laptop stolen" finds "Lost devices" |
| Learned sparse (SPLADE) | weighted words with expansion | you run a search engine and want semantics | no GPU budget at index time | 6.6 |
| Late interaction (ColBERT, and ColPali for page images) | token vectors | hard ranking, detail matters | storage is tight | 6.6 |
| Cross-encoder rerank | rescore the top 20 to 200 | top-k is small | strict latency | 6.3 |
| Hybrid | fuse lists | business data | your test shows no gain | 6.3 |

### 4.2 Embedding models

| Family | Access | Notes (26 Dec 2026) | How checked |
|---|---|---|---|
| OpenAI `text-embedding-3-small` / `-large` | API | 1536 / 3072 dims, 8,192 tokens, `dimensions` shortens | official page opened |
| Cohere `embed-v5.0-pro` / `-fast` | API, cloud marketplaces | text and images; 256 to 2048 dims; float, int8, binary; the two share one space | search only |
| Voyage `voyage-4-large`, `voyage-4`, `voyage-4-lite` | API | 256 to 2048 dims; int8 and binary; family shares one space | search only |
| Google `gemini-embedding-2` | API | multimodal; 128 to 3072 dims; 8,192 tokens; several inputs in one call give **one** combined vector; the task goes in the text, not in `task_type` | search only |
| BGE (`bge-small-en-v1.5`, BGE-M3) | open weights | small English model used here; M3 is multilingual with dense, sparse and multi-vector outputs | small model run; M3 not run |
| Snowflake `arctic-embed-m-v1.5` | open, Apache-2.0 | trained for truncation | run |
| E5, Qwen3-Embedding, Jina | open weights and/or API | check licence per model | not run |

Choose by: quality on **your** queries, languages, maximum length, dimensions, licence, data residency, price, and re-embedding cost. Public leaderboards such as MTEB are only a shortlist. Run the hosted ones with [code/ex11_hosted_not_run.py](code/ex11_hosted_not_run.py) (**NOT RUN**: no keys).

### 4.3 Vector stores compared

Versions are the latest releases seen on 26 December 2026; licences are from each repository's licence file.

| Store | What it is | Licence | Choose when | Watch out |
|---|---|---|---|---|
| **pgvector** (1.0.0) | Postgres extension | PostgreSQL licence | you run Postgres; need SQL, joins, transactions, row security | one machine's limits; filtered ANN needs care |
| **Qdrant** (1.21.0) | dedicated server, also local mode | Apache-2.0 | strong filtering, self-host or cloud | a second system to run |
| **Milvus** (3.0.8, 2.6 line also updated); Zilliz Cloud | distributed server; Milvus Lite for laptops | Apache-2.0 | very large scale, many index types | more moving parts |
| **Weaviate** (1.41.3) | server with built-in hybrid and model modules | BSD-3 for much of it, some parts under its own licence | hybrid out of the box | read the licence |
| **Pinecone** | managed only | closed | no operations team | data leaves your systems; price; full-text search became generally available in 2026 (search only) |
| **Chroma** | embedded or server | Apache-2.0 | prototypes, small apps | prove it at your size first |
| **LanceDB** | embedded, files on disk or object storage | Apache-2.0 | data-science workflows, serverless, multimodal | younger ecosystem |
| **Elasticsearch** | search engine with vectors | mostly a choice of AGPLv3, SSPL or Elastic licence; some parts Apache-2.0 or Elastic-only | you already run it; rich text search | JVM operations |
| **OpenSearch** | fork of Elasticsearch | Apache-2.0 | same, open licence; offered on AWS | features differ from Elasticsearch |
| **Vespa** | search and ranking engine | Apache-2.0 | large ranking pipelines, tensors, ColBERT | steep learning |
| **Redis** (8+) | in-memory store with vector search | tri-licence | very low latency, already used | RAM cost |

**On the big clouds** (practicals in [chapter 15](../15_cloud/chapter.md)):

| Service | Choose when | Example |
|---|---|---|
| Amazon S3 Vectors | large, rarely queried, low cost | [ch. 15, ex03](../15_cloud/code/ex03_vector_stores.py) |
| Amazon OpenSearch Service or Serverless | hybrid search with filters on AWS | same file |
| Aurora PostgreSQL with pgvector | you already run Postgres on AWS | this chapter's pgvector code |
| Bedrock Knowledge Bases | managed ingestion and retrieval for RAG | [ch. 15, ex02](../15_cloud/code/ex02_bedrock_kb_guardrails.py) |
| Azure AI Search (Foundry IQ) | hybrid plus rerank and security filters on Azure | [ch. 15, ex08](../15_cloud/code/ex08_azure_search.py) |
| Google Vector Search | large vector sets on Google Cloud | [ch. 15, ex10](../15_cloud/code/ex10_google.py) |
| Databricks AI Search | your data already lives in Databricks | [ch. 15, ex13](../15_cloud/code/ex13_databricks.py) |

Also met: **MongoDB Atlas Vector Search** (your documents are already in MongoDB) and **turbopuffer** (vectors on object storage, many tenants). Code for both is in [code/ex13_more_tools_not_run.py](code/ex13_more_tools_not_run.py).

**Libraries are not databases.** **FAISS** and **hnswlib** give you the index only: no server, permissions, backups or replication. ScaNN (Google) and DiskANN (Microsoft) are further libraries.

### 4.4 Tools in this chapter

| Tool | Job | When to choose | Example |
|---|---|---|---|
| sentence-transformers | run embedding, sparse and reranker models | default in Python | ex02, ex05 (run) |
| transformers, torch | custom encoding and training | ColBERT by hand, fine-tuning | ex05, ex08 (run) |
| rank-bm25, bm25s | BM25 libraries | quick baseline; bm25s for speed | ex09 (bm25s run); [ch. 5 code](../05_rag/code/) (rank-bm25) |
| FAISS | ANN library | study and custom services | ex04 (run) |
| hnswlib | small HNSW library | embed in an app | ex09 (run) |
| ScaNN | Google's ANN library (partition, compress, rescore) | very large in-memory sets | ex12 (run) |
| DiskANN (`diskannpy`) | graph index on SSD | more vectors than RAM | ex13 **NOT RUN** (no build for Python 3.13) |
| pgvector | vectors in Postgres | already on Postgres | ex06, ex07 (run, 0.8.7) |
| Qdrant, Chroma, LanceDB, Milvus Lite | vector databases | see 4.3 | ex09 (run, embedded mode) |
| Pinecone, Weaviate, Elasticsearch | managed or server search | see 4.3 | ex11 **NOT RUN** |
| OpenSearch | search engine, open licence | existing stack, AWS | [ch. 15, ex03](../15_cloud/code/ex03_vector_stores.py) (run offline) |
| Vespa | search and multi-stage ranking engine | complex ranking at scale | ex12 (schema built; no server) |
| Redis, MongoDB Atlas, turbopuffer | vector search in other stores | you already use one; or cheap storage | ex13 **NOT RUN** |
| S3 Vectors, Bedrock KB, Azure AI Search, Google Vector Search, Databricks | cloud services | your cloud | chapter 15 (see 4.3) |
| ColBERT, PyLate, RAGatouille | late interaction | hard retrieval | ex05 (run); libraries in ex13 **NOT RUN** |
| SPLADE, neural sparse | learned sparse | search-engine stacks | ex05 (run) |
| pypdf, PyMuPDF | PDF text | digital PDFs | ex10 (run) |
| Unstructured | typed elements from many file types | mixed formats | ex12 (HTML run) |
| Docling | layout and tables | complex PDFs, self-hosted | [ch. 14, ex02](../14_multimodal/code/ex02_layout_tables.py) |
| LlamaParse, Azure Document Intelligence | hosted parsing | scans, complex tables | ex13 **NOT RUN** |
| Amazon Textract | OCR on AWS | scans, forms | ex12 (stubbed, no AWS call) |
| Airflow | schedule and retry ingestion | batch sync | ex13 **NOT RUN** |
| Kafka, change data capture | react to changes as events | large or fast-changing sources | [ch. 2 code](../02_apis_backend/code/tool_kafka.py) **NOT RUN** |
| OpenAI, Cohere, Voyage, Gemini APIs | hosted embeddings | no model operations wanted | ex11 **NOT RUN** |

PyMuPDF has its own licence terms (AGPL or commercial): check before shipping it.

### 4.5 Index choice

| Situation | Start with |
|---|---|
| Under about 100,000 vectors | exact search (measure first) |
| Up to a few million, RAM available | HNSW |
| Tens of millions, memory bound | HNSW or IVF with int8 or PQ, plus rescoring |
| Billions | partitioned IVF-PQ or a disk-based graph |
| Filters that keep under a few percent | partition, or exact search on the filtered rows |

The row counts are rules of thumb (examples), not limits.

### 4.6 Ingestion

```mermaid
flowchart LR
  S[Sources] --> D{hash changed?}
  D -- no --> X[skip]
  D -- yes --> P[parse] --> B[remove repeated headers and footers] --> C[chunk] --> E[embed only new chunks] --> W[("replace this document's chunks in one transaction")]
  G[gone from source] --> DEL[delete]
```

**Parsing**

| Input | Tool | Trap |
|---|---|---|
| Digital PDF | pypdf, PyMuPDF | reading order in columns; broken tables |
| Scanned PDF, images | OCR or a vision model | cost; errors look plausible |
| Office, HTML, email | Unstructured, Docling, an HTML parser | menus and signatures indexed as content |
| Complex tables | Docling, LlamaParse, cloud document services | always read the raw output |

On a tiny generated PDF ([code/ex10_parsers.py](code/ex10_parsers.py)), both libraries read the text; PyMuPDF also gave font sizes (useful to find headings), and its table detector added a **spurious empty column**. Parsing needs checking even on easy files. Raise an error when a page yields no text.

**Chunking** has variations (fixed size, recursive, structure-aware, semantic, parent-document, late chunking); see [chapter 5](../05_rag/chapter.md#47-parent-document-and-sentence-window). Start structure-aware, and measure.

**At scale**
- Metadata per chunk: source id, title, heading, page, position, language, date, version, permissions, content hash, parser version, **embedding model**.
- Stages connected by queues, so parsing and embedding scale separately. Retries with a dead-letter queue (a list of failed items to inspect).
- Batch the embedding calls. Throughput, not one-request latency, sets the backfill time.
- **Idempotent**: running twice changes nothing.

**Incremental updates and deletes**
- Compare a hash of content **and** pipeline version, so a new chunker re-processes everything.
- Reuse vectors of unchanged chunks.
- Delete by source id. Protect against a broken source list (our code refuses to delete more than half).
- HNSW deletes mark entries; heavy churn needs vacuum or rebuild. Also purge caches and, where law requires, backups on schedule.

### 4.7 Re-indexing and model migration

```mermaid
flowchart LR
  A[New table or collection] --> B[Dual write: new changes go to both]
  B --> C[Backfill old data, resumable]
  C --> D[Offline eval on golden set]
  D --> E[Shadow queries] --> F[Switch the alias] --> G[Keep old for rollback, then delete]
```

- Never mix two models in one index.
- The switch is one pointer: a view in Postgres, an alias in most vector databases.
- Budget: `chunks x tokens per chunk x price` or GPU hours, plus double storage for a while.
- Recalibrate anything that used a score threshold.

## 5. Production

### 5.1 Architecture

```mermaid
flowchart TB
  SRC[Sources] --> Q[Queue] --> W[Ingest workers] --> ST[(Store: text, vectors, inverted index, permissions)]
  U[User] --> API[Search API: auth, limits] --> ES[Embedding service] --> ST
  ST --> FU[Fuse] --> RR[Reranker service] --> API
  API --> L[(Query logs, clicks)] --> EV[Offline evaluation]
```

### 5.2 Sizing (example arithmetic)

| Item | Formula | Example: 10 million chunks, 1024 dims |
|---|---|---|
| float32 vectors | n x d x 4 | 41 GB |
| int8 | n x d | 10 GB |
| binary | n x d / 8 | 1.3 GB |
| HNSW links | about n x M x 2 x 4 bytes | M=16: about 1.3 GB |
| Text and metadata | measure | often larger than expected |
| Replicas | multiply by copies | x2 or x3 |

### 5.3 Scale
- **Shard** (split the data) for size; **replicate** for query load and failure.
- With shards, each returns its top k and a coordinator merges them. The slowest shard sets the latency.
- Separate ingestion from query machines, or backfills slow users.
- Partition by the filter you always use (tenant, date).

### 5.4 Cost
- Usually small: query embeddings. Usually large: RAM for vectors and graph, replicas, reranker compute, re-embedding.
- Levers in order: shorter or smaller vectors, rescoring, fewer replicas of cold data, smaller reranker or fewer candidates, cache frequent queries (key includes permissions).

### 5.5 Latency
Measure each stage separately: embed, lexical, vector, fuse, rerank. Report p50 and p95 with the hardware, concurrency and corpus size. In our CPU runs, reranking and query embedding dominated, not the vector index.

### 5.6 Monitoring

| Watch | Because |
|---|---|
| Zero-result and low-result rate | filters or ingestion broke |
| Recall on a golden set after each release | silent quality loss |
| ANN recall on a sample, against exact search | index drifts as data grows |
| Index age | promise of freshness |
| Count in store against count in source | missed updates and deletes |
| p95 per stage, memory | capacity |

### 5.7 Security
- Filter by permission inside the query ([chapter 5](../05_rag/chapter.md#419-access-control)).
- Pass values as **query parameters**. Some engines take the filter as a string (the `where` of LanceDB, a Milvus or Redis filter expression): never paste raw user input into it, or a user can widen the filter and read other people's data. Take the tenant from the login, not from the request, and check it against a strict pattern.
- Treat vectors as sensitive as the text: research has shown text can be partly recovered from embeddings.
- **Poisoning**: a planted document can be written to rank first for chosen queries. Control who can write; keep provenance.
- Deletion requests must reach the index, caches and logs.
- Sending text to a hosted embedding API is a data transfer: check contract and region.

## 6. Code and results

Setup: 4 CPU cores, no GPU, versions in [code/requirements.txt](code/requirements.txt). Data: **BEIR SciFact**, 5,183 abstracts, 300 test queries (277 have exactly one relevant abstract). The machine was **shared, sometimes heavily loaded**, so read latencies and timings as relative, not as benchmarks.

| File | Shows | Status (26 and 27 December 2026) |
|---|---|---|
| `data.py`, `metrics.py`, `dense.py` | loading, metrics with checks, dense retriever | run |
| `ex01_bm25.py` | BM25 from scratch, tokenizer ablation, tuning | run |
| `ex02_dense_hybrid.py` | similarity measures, hybrid, rerank | run |
| `ex03_compress.py` | Matryoshka, int8, binary | run |
| `ex04_ann.py` | FAISS recall against latency | run |
| `ex05_sparse_late.py` | learned sparse and ColBERT | run |
| `ex06_pgvector.py` | filtered HNSW, compressed indexes | run |
| `ex07_ingest.py` | ingestion and migration | run |
| `ex08_finetune.py` | contrastive fine-tuning | run |
| `ex09_vector_dbs.py` | embedded vector databases | run |
| `ex10_parsers.py` | PDF parsing | run |
| `ex11_hosted_not_run.py` | hosted APIs and server databases | **NOT RUN**; imports only |
| `ex12_more_tools.py` | ScaNN, Unstructured, Vespa schema, Textract stub | run |
| `ex13_more_tools_not_run.py` | Redis, MongoDB, turbopuffer, PyLate, DiskANN, parsers, Airflow | **NOT RUN**; names read from the packages |

### 6.1 BM25 from scratch
The core of [code/ex01_bm25.py](code/ex01_bm25.py):
```python
    def scores(self, query_tokens):
        out = np.zeros(self.n, np.float32)
        for term in query_tokens:
            if term not in self.postings:
                continue
            ids, tf = self.postings[term]                # only documents with the term are touched
            norm = self.k1 * (1 - self.b + self.b * self.length[ids] / self.avg)
            out[ids] += self.idf(term) * tf * (self.k1 + 1) / (tf + norm)
        return out
```

### 6.2 One change at a time (300 test queries)

| BM25 version | recall@10 | recall@100 | nDCG@10 |
|---|---|---|---|
| raw words | 0.784 | 0.883 | 0.662 |
| + stop word removal | 0.783 | 0.886 | 0.665 |
| + stemming | 0.811 | 0.921 | 0.686 |
| + `k1`=1.6, `b`=0.9 chosen on train | 0.817 | 0.918 | 0.692 |

- **Stemming** (cutting words to a root) helped: nDCG@10 +0.020, 95% interval 0.002 to 0.040.
- **Tuning** did not show a gain: +0.007, interval -0.002 to 0.016.
- Scoring is fast: index built in about 0.2 s, about 0.4 ms per query.

The **interval** comes from a bootstrap: resample the queries many times and see how much the difference moves. If it contains 0, you have not shown a difference.

### 6.3 Dense, hybrid, rerank

`bge-small-en-v1.5`; BM25 with `k1`=1.2, `b`=0.75; reciprocal rank fusion; reranker `ms-marco-MiniLM-L6-v2` on the top 50.

| System | recall@1 | recall@10 | recall@100 | MRR@10 | nDCG@10 |
|---|---|---|---|---|---|
| BM25 | 0.537 | 0.811 | 0.921 | 0.652 | 0.686 |
| Dense | 0.563 | 0.830 | 0.943 | 0.673 | 0.706 |
| **Hybrid (RRF)** | 0.571 | 0.855 | 0.967 | 0.691 | **0.725** |
| Hybrid + rerank | 0.545 | 0.821 | 0.967 | 0.656 | 0.689 |

| Difference in nDCG@10 | Mean | 95% interval |
|---|---|---|
| Dense minus BM25 | +0.020 | -0.012 to 0.053 |
| Hybrid minus dense | +0.020 | -0.003 to 0.042 |
| Rerank minus hybrid | **-0.036** | -0.065 to -0.009 |

- **The reranker made results worse.** A likely reason (not tested): it was trained on web search questions (MS MARCO), not scientific claims. "Add a reranker" is a hypothesis to test, not a rule.
- Dense against BM25, and hybrid against dense: the direction is positive but the intervals include 0. 300 queries cannot settle gaps this small.
- They fail differently: 17 queries had a top-10 hit only with BM25, 19 only with dense.
- Similarity: this model's library output is already length 1, so cosine, dot and L2 gave the same top 10 for all 300 queries.
- Cost on the shared CPU, **not a benchmark**: embed plus exact search had p50 38 ms in one run and 136 ms in a later, busier one. Reranking 50 pairs averaged 6 seconds per query, which is unusable and largely reflects the contention. Measure on your own hardware.

### 6.4 Shorter vectors and smaller numbers

[code/ex03_compress.py](code/ex03_compress.py), exact search, 300 test queries. `arctic-embed-m-v1.5` (texts cut at 256 tokens) was trained for truncation; `bge-small` was not.

| Vector | bytes per document | recall@10 | nDCG@10 |
|---|---|---|---|
| arctic, 768 dims | 3072 | 0.839 | 0.707 |
| arctic, first 512 | 2048 | 0.832 | 0.705 |
| arctic, first 256 | 1024 | 0.836 | 0.704 |
| arctic, first 128 | 512 | 0.747 | 0.632 |
| arctic, first 64 | 256 | 0.581 | 0.473 |
| bge-small, 384 dims | 1536 | 0.830 | 0.706 |
| bge-small, first 256 | 1024 | 0.816 | 0.686 |
| bge-small, first 128 | 512 | 0.752 | 0.628 |
| arctic 768, int8 | 768 | 0.839 | 0.707 |
| arctic 768, binary only | 96 | 0.752 | 0.641 |
| arctic 768, binary, rescore top 40 | 96 (+3072 on disk) | 0.835 | 0.704 |
| arctic 768, binary, rescore top 200 | 96 (+3072 on disk) | 0.843 | 0.708 |

- The truncation-trained model kept its quality at **a third** of the length (256) and then fell sharply. bge-small already lost 0.020 nDCG at two thirds. At 128 the two were about equal.
- "Matryoshka" does not mean any length is free.
- **int8 changed nothing** at three decimals, for a quarter of the memory.
- **Binary** alone lost a lot; rescoring recovered it.
- One small dataset and no intervals here: treat differences of 0.01 as noise.

### 6.5 ANN: recall against latency

100,000 real question embeddings (Quora, 384 dims), 1,000 queries, one query at a time on one thread ([code/ex04_ann.py](code/ex04_ann.py)). Recall is against exact search. MB is the index size, including vectors where the index holds them.

| Index | recall@10 | p50 ms | p95 ms | build s | MB |
|---|---|---|---|---|---|
| Flat (exact) | 1.000 | 10.4 | 12.5 | 0 | 154 |
| HNSW M=8, efSearch 10 | 0.843 | 0.03 | 0.06 | 8 | 162 |
| HNSW M=8, efSearch 40 | 0.944 | 0.07 | 0.11 | 8 | 162 |
| HNSW M=8, efSearch 160 | 0.975 | 0.24 | 0.30 | 8 | 162 |
| HNSW M=32, efSearch 10 | 0.959 | 0.06 | 0.09 | 17 | 181 |
| HNSW M=32, efSearch 40 | 0.987 | 0.15 | 0.21 | 17 | 181 |
| HNSW M=32, efSearch 160 | 0.996 | 0.43 | 0.58 | 17 | 181 |
| IVF1024, nprobe 1 | 0.583 | 0.05 | 0.08 | 41 | 156 |
| IVF1024, nprobe 8 | 0.869 | 0.16 | 0.21 | 41 | 156 |
| IVF1024, nprobe 32 | 0.952 | 0.40 | 0.50 | 41 | 156 |
| IVF1024, nprobe 128 | 0.989 | 1.18 | 1.40 | 41 | 156 |
| SQ8 (int8, scans all) | 0.994 | 1.93 | 2.15 | 0.1 | 38 |
| PQ 48 bytes (scans all) | 0.716 | 1.26 | 1.40 | 67 | 5 |
| IVF-PQ48, nprobe 32 | 0.729 | 0.14 | 0.18 | 78 | 8 |
| IVF-PQ48, nprobe 32, rescore 100 | 0.948 | 0.21 | 0.27 | 78 | 8 (+154 for full vectors) |

- HNSW gave the best recall for the time: 0.959 in 0.06 ms, where IVF needed 0.40 ms for 0.952 (one cluster count tried, on this data).
- int8 alone kept 0.994 recall at a quarter of the memory.
- PQ without rescoring lost a lot; rescoring recovered most of it.
- Times are from a shared machine; an earlier, busier run gave about twice the times and the same recall. Use the shape, not the milliseconds.

### 6.6 Learned sparse and ColBERT

[code/ex05_sparse_late.py](code/ex05_sparse_late.py): a learned sparse model of the SPLADE family (`opensearch-neural-sparse-encoding-v2-distill`) and **ColBERTv2** with MaxSim written by hand. All three systems cut documents at 256 tokens, so input length is not a hidden difference (the dense row is therefore not the one in 6.3, which used 512).

```python
def maxsim(q, D):
    """q: (query tokens, dim), D: (docs, doc tokens, dim) -> one score per document."""
    return torch.einsum("qd,ntd->nqt", q, D).amax(dim=2).sum(dim=1)
```

| System | recall@10 | recall@100 | MRR@10 | nDCG@10 |
|---|---|---|---|---|
| Dense bge-small | 0.816 | 0.947 | 0.674 | 0.703 |
| Learned sparse | 0.813 | 0.934 | 0.680 | 0.708 |
| ColBERTv2, all documents | 0.790 | 0.912 | 0.667 | 0.692 |

- **Neither clearly beat the small dense model.** nDCG@10 differences: sparse minus dense +0.004 (-0.023 to 0.030), ColBERT minus dense -0.012 (-0.043 to 0.018). Both intervals include 0.
- "Late interaction is more accurate" is a general tendency, not a promise. Both models learned from web search data, and the ColBERT code is our own, not checked against the official library.
- Cost of detail: 1,094,595 token vectors (211 per document), **280 MB** at float16 against 8 MB for bge-small. Scoring every document took about 0.2 s per query (real engines compress and prune first).
- Learned sparse used 239 non-zero terms per document and 139 per query, out of 30,522. For the query "0-dimensional biomaterials show inductive properties." the top terms included `zero`, a word not in the query: that is **expansion**.

### 6.7 Filtering in pgvector

100,000 rows in Postgres 16 with pgvector 0.8.7, a random column as the filter, HNSW with default build settings, 100 queries ([code/ex06_pgvector.py](code/ex06_pgvector.py)). The test forces the index (`enable_seqscan = off`).

| Rows passing filter | Settings | Rows returned (of 10) | recall@10 | p50 ms |
|---|---|---|---|---|
| all | ef_search 40 | 10.0 | 0.980 | 2.3 |
| 10% | ef_search 40, iterative off | **4.2** | 0.419 | 1.6 |
| 10% | ef_search 200, iterative off | 10.0 | 0.989 | 4.9 |
| 10% | iterative relaxed_order | 10.0 | 0.978 | 3.2 |
| 1% | ef_search 40, iterative off | **0.4** | 0.037 | 1.5 |
| 1% | ef_search 200, iterative off | 2.1 | 0.212 | 5.4 |
| 1% | iterative strict_order | 10.0 | 0.947 | 23.3 |
| 1% | iterative relaxed_order | 10.0 | 0.980 | 23.7 |
| 1% | b-tree on the column, then exact sort | 10.0 | 1.000 | **1.3** |

- The arithmetic shows: about 40 candidates x 10% = 4 rows survive.
- For a very selective filter, **exact search on the filtered rows** was both fastest and exact (`EXPLAIN` showed a bitmap scan on the b-tree, then a sort).
- pgvector **1.0.0** (8 December 2026) turns iterative scan on by default for HNSW. Older versions, including the one tested, do not: set it yourself.
- `relaxed_order` may return rows slightly out of order; sort again outside.

Compressed indexes on the same table (no filter), **all with `ef_search` = 100** so that only the storage differs:

| Index | Index size | recall@10 |
|---|---|---|
| HNSW on `vector` | 205 MB | 0.988 |
| HNSW on `halfvec` | 117 MB | 0.987 |
| HNSW on binary, rescore 10 | 35 MB | 0.649 |
| HNSW on binary, rescore 100 | 35 MB | 0.943 |

The table still stores the full vectors; the saving is in the index. This table is from a second run of the script; an HNSW build is partly random, so recall moves by a few thousandths between builds. Its latencies are not shown: the machine was too busy to compare them.

### 6.8 Fine-tuning the embedding model

[code/ex08_finetune.py](code/ex08_finetune.py): InfoNCE by hand, 804 training pairs, 3 epochs, batch 16, learning rate 2e-5, temperature 0.05, texts cut at 256 tokens. 100 training queries were held out to choose the epoch.

```python
def info_nce(q, d, positive_mask, temperature=TEMPERATURE):
    """q[i] must score d[i] above the other documents in the batch.
    positive_mask[i, j] is True if d[j] is ALSO relevant to q[i]; those are not used as negatives."""
    logits = q @ d.T / temperature
    diagonal = torch.eye(len(q), dtype=torch.bool)
    logits = logits.masked_fill(positive_mask & ~diagonal, float("-inf"))
    return F.cross_entropy(logits, torch.arange(len(q)))
```

All 300 test queries:

| | recall@10 | recall@100 | MRR@10 | nDCG@10 |
|---|---|---|---|---|
| bge-small before | 0.816 | 0.947 | 0.674 | 0.703 |
| after fine-tuning | 0.891 | 0.968 | 0.714 | 0.755 |

nDCG@10 +0.052, 95% interval 0.029 to 0.075. It looks like the best gain in the chapter. **Now split the test queries.** No test claim is in training, but many test claims are answered by an abstract that was also a training positive:

| Test queries | Count | nDCG@10 before | after | 95% interval of the gain | recall@10 before and after |
|---|---|---|---|---|---|
| a relevant abstract was a training positive | 174 | 0.708 | 0.790 | 0.047 to 0.118 | 0.814, 0.923 |
| no relevant abstract seen in training | 126 | 0.698 | 0.708 | **-0.014 to 0.033** | 0.819, 0.847 |

- Almost all of the gain is on abstracts the model was trained to find. For unseen abstracts, **no gain in nDCG@10 was shown**.
- This is a form of **leakage**: test information (which documents are answers) reached training. The headline number would be fair only if your future questions are mostly about documents you already have training pairs for.
- Split by document, not only by query, when new documents keep arriving. On your data, also test on fresh queries from logs.
- Each epoch took about 20 minutes on the loaded CPU.
- The "before" row differs slightly from 6.3 because texts are cut at 256 tokens here.

### 6.9 Ingestion and migration

[code/ex07_ingest.py](code/ex07_ingest.py) on four tiny HTML pages in Postgres:

| Run | Result |
|---|---|
| First | 4 documents written, 5 chunks embedded |
| Same input again | 4 unchanged, nothing written |
| One edit, one removal | 1 written (1 chunk embedded, 1 reused), 1 deleted |
| Empty source list | refused |
| Footer text in index | 0 chunks |

The migration filled a second table in small batches, resumed after a stop, compared answers (same top document for 3 of 3 questions) and switched a view. It does **not** dual-write, and the backfill only adds missing rows: a document edited during the migration would stay stale in the new table. That is exercise 5.

Chunking 20,732 documents was not faster with four processes than with one (1.3 s against 2.3 s in one run, 1.7 s against 2.0 s in another, on a shared machine): starting processes and copying data cost about as much as they saved, or more. Parallelise when each item is expensive (parsing, OCR, embedding).

### 6.10 Embedded vector databases

[code/ex09_vector_dbs.py](code/ex09_vector_dbs.py): 5,183 vectors, a filter keeping 20%, 100 queries, then delete one.

| Engine | filtered recall@10 | deleted id gone |
|---|---|---|
| Qdrant local mode | 1.000 | yes |
| Chroma | 1.000 | yes |
| LanceDB | 1.000 | yes |
| Milvus Lite | 1.000 | yes |
| hnswlib | 1.000 | yes (its count still includes the marked row) |

This shows the APIs work, and nothing more. The set is so small that every engine found the exact answer. The script also prints times, but they are **not a speed comparison** and are left out: the engines ran in different modes (Qdrant local mode searches exactly, in Python), with different settings, on a loaded machine. The `bm25s` library scored recall@10 0.819, close to our 0.811 (its tokenizer and stop word list differ).

### 6.11 ScaNN and three other tools

[code/ex12_more_tools.py](code/ex12_more_tools.py). ScaNN puts the ideas of 2.7 and 2.10 in one builder: partition (like IVF), score compressed codes (like PQ), then rescore. 5,183 SciFact vectors, 300 queries, recall against exact search:

| Leaves searched (of 70) | ScaNN recall@10 |
|---|---|
| 2 | 0.49 to 0.54 |
| 10 | 0.86 to 0.87 |
| 70 | 1.000 |

The ranges come from two runs: ScaNN's training is random, so the numbers move a little each time.

The same file also ran Unstructured on a small HTML text (it returned a title, a paragraph and a list item as separate typed elements), built a Vespa application schema with BM25 plus HNSW, and called Textract through a stub that checks parameter names without contacting AWS.

## 7. Failures and debugging

```mermaid
flowchart TD
  A[Expected document not shown] --> B{In the store, current version?}
  B -- no --> B1[Ingestion: parse, sync, delete]
  B -- yes --> C{Passes the filter?}
  C -- no --> C1[Metadata or permissions]
  C -- yes --> D{Exact search finds it in top k?}
  D -- no --> D1[Model, chunking, tokenizer, query wording]
  D -- yes --> E{ANN finds it?}
  E -- no --> E1[Raise efSearch or nprobe, rebuild]
  E -- yes --> F[Fusion or reranker pushed it down]
```

| Symptom | Likely cause | Check |
|---|---|---|
| Quality poor from day one | wrong pooling, missing query prefix, text cut off | compare with the model card example |
| Quality collapsed after a release | two models mixed; tokenizer differs between index and query | store model id per row |
| Scores look odd, order wrong | not normalised, or wrong distance operator | print vector lengths |
| Filtered users get few results | post-filtering by the ANN index | 6.7 |
| Index not used, queries slow | operator or cast does not match the index; no `LIMIT` | `EXPLAIN` |
| Recall fell as data grew | IVF centres are stale; `efSearch` too low | ANN recall sample, rebuild |
| Deleted content still appears | no delete path, cache | reconcile counts |
| Great offline, poor online | test queries unlike real ones | build the golden set from logs |

Always read 20 failed queries before changing anything.

## 8. Interview questions with model answers

### Conceptual
**Q1. How is an embedding model trained?** Contrastively: pairs that belong together are pulled close, others in the batch pushed away, with a softmax loss (InfoNCE) and a temperature. Hard negatives teach fine differences; false negatives hurt.

**Q2. Cosine, dot or L2?** Use what the model was trained for. On normalised vectors all three give the same order. Dot on unnormalised vectors also rewards length.

**Q3. Explain BM25.** Sum over query words of rarity (IDF) times a saturating term frequency, corrected for document length. `k1` sets saturation, `b` length correction.

**Q4. BM25 or embeddings?** BM25 for exact tokens; embeddings for meaning. Usually hybrid, but I check the gain on my data, including an interval, because it can be nil or negative.

**Q5. How does HNSW work, and what do M and efSearch do?** A layered proximity graph. Start at a sparse top layer, move greedily closer, drop down. `M` is links per node (memory, recall); `efSearch` is the size of the candidate list at query time (recall against latency).

**Q6. IVF against HNSW?** IVF adds little memory but needs training and drifts; HNSW gives better recall for the latency and pays for it with memory for the links. IVF often builds faster than a high-quality HNSW, but not always: in 6.5 the k-means training made IVF the slower build.

**Q7. What is product quantisation?** Split the vector into parts, cluster each part, store centre ids. Distances come from lookup tables. Rescore with full vectors to recover recall.

**Q8. SPLADE against ColBERT?** SPLADE: one sparse weighted-word vector per text, works with inverted indexes. ColBERT: one dense vector per token, MaxSim, more storage.

**Q9. Two meanings of "recall"?** ANN recall compares with exact search; retrieval recall compares with human labels. A perfect index cannot fix a weak model.

### Coding
**Q10. Write BM25.** See 6.1. Mention the inverted index, so only matching documents are scored.

**Q11. Exact top-k in NumPy.**
```python
import numpy as np

def top_k(query, docs, k):
    q = query / np.linalg.norm(query)
    d = docs / np.linalg.norm(docs, axis=1, keepdims=True)
    s = d @ q
    k = min(k, len(s))
    best = np.argpartition(-s, k - 1)[:k]        # O(n), not a full sort
    return best[np.argsort(-s[best])]
```

**Q12. Write nDCG@k.** See `code/metrics.py`. Say what you do when there is no relevant item.

**Q13. Write the InfoNCE loss.** See `info_nce` in `code/ex08_finetune.py`: logits `q @ d.T / t`, labels `0..n-1`, mask other true positives.

### System design
**Q14. Search for 100 million product listings, under 200 ms at p95.** Clarify queries per second, update rate, filters, languages. Hybrid retrieval; shards by category or tenant with replicas; int8 or PQ with rescoring; filter-aware index; rerank only the top 50; business ranking (stock, price) after relevance; dual-write migration; golden set plus online A/B test. Show the memory arithmetic.

**Q15. Keep an index in step with a wiki edited all day.** Change events or polling to a queue; hash compare; re-embed changed chunks only; transactional replace; delete events; nightly reconciliation; alert on index age.

### Scenario
**Q16. A small customer filtering to their own data gets 2 results instead of 10.** The ANN index returned its candidates before the filter. Options: iterative scan or filter-aware search, partition by tenant, or exact search for small tenants. Test at realistic selectivity.

**Q17. The vendor releases a better embedding model. Do you switch?** Evaluate on my golden set, price the re-embedding and storage, check latency and dimensions. If the gain is above noise and worth it: dual write, backfill, shadow, switch, keep rollback.

**Q18. Your fine-tuned model is better on your test. Ship it?** Check the split is clean: no shared queries, and look separately at queries whose answer documents were never in training (in 6.8 the gain nearly vanished there). Then the interval, a second set of queries from live logs, and the cost of owning a model (serving, retraining, re-embedding).

## 9. Exercises and revision sheet

### Exercises
1. In `ex01_bm25.py`, remove the IDF term. Predict, then measure.
2. Give `ex02` the query without the bge prefix. What changes?
3. Add an IVF setting with `nlist=64` and one with `nlist=4096`. Explain the results.
4. In `ex06`, make the bucket column correlate with the topic. Does filtered recall change?
5. Make `ex07` dual-write during migration, and prove updated documents are not stale.
6. Add hard negatives from BM25 to `ex08`. Compare on dev, then test once.
7. Explain HNSW to a colleague in 2 minutes with no formulas.

### One-page revision
- Contrastive training: pull pairs together, push in-batch and hard negatives away.
- Normalised vectors: cosine, dot, L2 give the same order.
- BM25 = IDF x saturated term frequency x length correction. Tokenizer matters.
- Dense: meaning. Sparse: words. SPLADE: learned words. ColBERT: token vectors. Cross-encoder: reads the pair.
- Exact search first. HNSW: `M`, `efConstruction`, `efSearch`. IVF: `nlist`, `nprobe`. PQ: compress, rescore.
- Smaller vectors: cut (Matryoshka), float16, int8, binary plus rescore.
- Filters: post-filter loses results; use iterative scan, partitions or exact.
- Ingestion: hash, idempotent, delete path, model id per row.
- Migration: dual write, backfill, evaluate, shadow, switch, rollback.
- Metrics: recall@k, MRR, nDCG; ANN recall is a different thing.
- Fine-tuning: split test queries by whether their answer documents were in training.

## 10. Sources (accessed 26 December 2026; package APIs for 6.11 on 27 December)

| Source | How checked |
|---|---|
| [pgvector README](https://github.com/pgvector/pgvector) and [changelog](https://raw.githubusercontent.com/pgvector/pgvector/master/CHANGELOG.md) | opened |
| [Qdrant releases](https://github.com/qdrant/qdrant/releases), [Milvus releases](https://github.com/milvus-io/milvus/releases), [Weaviate releases](https://github.com/weaviate/weaviate/releases) | opened |
| Licence files of the repositories in 4.3 (raw.githubusercontent.com) | first lines read |
| [OpenAI embeddings guide](https://developers.openai.com/api/docs/guides/embeddings) | opened (first part) |
| [Cohere Embed 5 report](https://www.hpcwire.com/aiwire/2026/10/01/cohere-releases-embed-5-with-pro-and-fast-tiers-for-enterprise-ai/), [Cohere docs](https://docs.cohere.com/docs/cohere-embed) | search summary only; docs host blocked |
| [Voyage embeddings docs](https://docs.voyageai.com/docs/flexible-dimensions-and-quantization) | search summary only; host blocked |
| [Gemini Embedding 2](https://ai.google.dev/gemini-api/docs/models/gemini-embedding-2) | search summary only |
| [Pinecone release notes](https://docs.pinecone.io/release-notes/2026.md) | search summary only; host blocked |
| Model cards on Hugging Face: [arctic-embed-m-v1.5](https://huggingface.co/Snowflake/snowflake-arctic-embed-m-v1.5), [colbertv2.0](https://huggingface.co/colbert-ir/colbertv2.0), [neural sparse v2 distill](https://huggingface.co/opensearch-project/opensearch-neural-sparse-encoding-v2-distill) | opened (README file) |
| [BEIR SciFact](https://huggingface.co/datasets/BeIR/scifact) | files downloaded |
| Installed or downloaded PyPI packages named in `ex12` and `ex13` | signatures or source read |
| Cloud service points in 4.3: [chapter 15](../15_cloud/chapter.md) and its sources | see that chapter |
| [ColBERTv2 paper](https://arxiv.org/abs/2112.01488) | search summary only |
| Papers: [HNSW](https://arxiv.org/abs/1603.09320), [Matryoshka](https://arxiv.org/abs/2205.13147), [SPLADE](https://arxiv.org/abs/2107.05720), [ColBERT](https://arxiv.org/abs/2004.12832), Product quantization (Jégou et al., 2011), BM25 (Robertson and Zaragoza, 2009), Text recovery from embeddings ([Morris et al.](https://arxiv.org/abs/2310.06816)) | not opened |

Reused from the reader's books, adapted and checked: analogies and the store-choosing points from `LLM-Engineering-Book/4.1 Embeddings & vector search/`; content-hash ingestion, delete path, frequency-based header removal and metadata ideas from `production_llm/` chapters 8 and 9. Their benchmark figures were not carried over.
