# Chapter 5: RAG (Retrieval-Augmented Generation)

Checked on 26 December 2026. Code: [code/](code/). Project: [project_P5.md](project_P5.md). Voice version: [spoken.md](spoken.md).

**RAG** means: find the right text first, then give it to a language model (**LLM**) to write the answer.

## 0. Chapter plan
- You will be able to: build a RAG system, choose a variation and defend it, measure it, secure it.
- Order: problem, theory, steps, variations, production, code, failures, interview, exercises, sources.
- Time: about 3 weeks at 10 hours a week, including the project.

## 1. The business problem

Acme India (a made-up company) has 2,000 policy documents. HR gets the same questions every day: "How many leave days do I have?"

| Option | Problem |
|---|---|
| Ask the model alone | It never saw Acme's policies, so it guesses |
| Paste all documents into the prompt | Too large or too costly; ignores who may read what |
| Fine-tune on the documents | Slow to update, no sources, hard to remove a document |
| **RAG** | Finds the 3 to 10 relevant passages, answers from them, cites them |

Success means: right answer, with a source, only from documents this user may read, and "I don't know" when the documents do not say.

## 2. Theory

### 2.1 Two pipelines
```mermaid
flowchart LR
  subgraph Indexing [Indexing: runs when documents change]
    D[Documents] --> P[Parse] --> C[Chunk] --> E[Embed] --> I[(Index + metadata)]
  end
  subgraph Query [Query: runs on every question]
    Q[Question] --> F[Permission filter] --> R[Retrieve] --> RR[Rerank] --> G[Generate with citations]
  end
  I --> F
```

### 2.2 Words you need
| Term | Meaning |
|---|---|
| Chunk | A small piece of a document that is searched and returned |
| Embedding | A list of numbers for a text; similar meanings give nearby lists |
| Cosine similarity | How close two embeddings point; with length-1 vectors it is the dot product |
| Vector index | A structure that finds near vectors fast |
| ANN | Approximate nearest neighbour search: much faster, may miss some results |
| HNSW | The most common ANN index: a layered graph that you walk towards the answer |
| BM25 | Keyword ranking: rare words count more; long documents are corrected for |
| Dense / sparse | Search by embeddings / by words |
| Hybrid | Dense and sparse together |
| Reranker | A slower, more accurate model (a **cross-encoder**) that reads question and chunk together and scores the pair |
| Grounding | The answer is supported by the given text |
| Hallucination | The model states something the text does not support |
| ACL | Access control list: who may read what |
| Token | The unit a model reads; a word or part of a word |
| Top-k | The k best results kept |
| Golden set | Test questions with known right documents and answers |
| MRR | Mean reciprocal rank: average of 1 / position of the first right result |
| Tenant | One customer or department whose data is kept apart |
| Half precision, rescoring | Store smaller numbers; then re-rank the top hits with full numbers |

### 2.3 Why each stage exists
- **Recall** (did we fetch the right chunk at all?) is set by retrieval. A missing chunk cannot be fixed later.
- **Precision** (is the top of the list clean?) is improved by reranking.
- **Faithfulness** (does the answer follow the text?) is set by the prompt and the model.
- So debug in that order: retrieval, ranking, generation.

A **bi-encoder** (the embedding model) encodes question and chunk separately, so chunk vectors are computed once: fast, less accurate. A **cross-encoder** reads both together: accurate, too slow for millions. Hence: retrieve 50 to 200 cheaply, rerank them, keep 3 to 20.

## 3. How it works, step by step

| Step | Do | Main choice | Common mistake |
|---|---|---|---|
| 1 Parse | Turn PDF, HTML, scans into clean text and tables | Parser or OCR (reading text from images) | Tables flattened into noise |
| 2 Chunk | Split by structure or sentences | Size and overlap; start near 200 to 500 tokens and test | Cutting a sentence or a table |
| 3 Enrich | Add title, date, section, permissions, version | Metadata schema | No permissions stored |
| 4 Embed and index | Vectors plus keyword index | Model, dimensions | Changing the model without re-embedding everything |
| 5 Query | Filter by permission and freshness, then search | Dense, BM25 or both | Filtering after ranking |
| 6 Fuse and rerank | Merge lists, rerank the top ones | RRF, reranker, top-k | Reranking too few candidates |
| 7 Generate | Prompt with sources, ask for citations, allow "I don't know" | Model, prompt | No way to abstain |
| 8 Log and evaluate | Save question, chunk ids, answer, cost, time | Golden set | Judging by a demo |

**Reciprocal Rank Fusion (RRF)** merges ranked lists using positions only:
`score(chunk) = sum over lists of 1 / (k + rank)`, usually `k = 60`. It works although BM25 and cosine scores are on different scales.

## 4. Variations

Start with hybrid plus rerank. Add others only when your evaluation shows the failure they fix.

| Variation | Fixes | Extra cost |
|---|---|---|
| Naive (dense only) | baseline | none |
| Hybrid | exact terms missed | small |
| Reranking | right chunk ranked low | one model call over candidates |
| Query rewriting | follow-ups, messy input | one LLM call |
| Multi-query | wording mismatch | one LLM call, several searches |
| HyDE | short questions, long formal documents | one LLM call |
| Parent-document / sentence window | chunk too small to answer | more prompt tokens |
| Contextual retrieval | chunk loses its meaning alone | LLM call per chunk at indexing |
| Late chunking | same | long-context embedding model |
| Hierarchical / RAPTOR | questions over whole documents | summaries at indexing |
| GraphRAG | links across many documents | graph extraction, upkeep |
| Corrective, self-RAG | bad retrieval, unsupported answers | 1 or more LLM calls |
| Adaptive | one path for all questions is wasteful | a router |
| Agentic | multi-step questions | several calls, slower |
| Multimodal | answers inside images and tables | vision models |
| Text-to-SQL | answers inside databases | guard rails |

### 4.1 Naive RAG
- **What:** embed chunks, take the top-k nearest to the question, generate.
- **Use:** prototype, clean small corpus. **Do not use:** codes, names, numbers matter.
- **Trade-off:** simplest; misses exact terms; no quality control.
- **Example:** `search(q, mode="dense")`.

### 4.2 Hybrid search
- **What:** BM25 and dense, merged with RRF.
- **Use:** almost always in business data (IDs, error codes, product names). **Do not use:** if your test shows no gain.
- **Trade-off:** two indexes to keep in step.
- **Example:** `SEC-4012` is a keyword match; "laptop stolen" matches "Lost devices" by meaning.
- **Late interaction (ColBERT)** is a middle way: one vector per token, compared at query time. More accurate than one vector per chunk, much more storage.

### 4.3 Reranking
- **What:** a cross-encoder reorders the candidates.
- **Use:** right chunk is in the top 50 but not the top 5. **Do not use:** tight latency budget and ranking is already good.
- **Trade-off:** better precision; time grows with number of candidates.
- **Example:** `rerank(query, fused[:10], k)`.
- **Hosted reranker** (Cohere and others): no model to run, but your text leaves your network and you pay per call. `code/tool_cohere_neo4j.py` (**run against a fake server**, live NOT RUN; model name `rerank-v5.0-pro` from the SDK and search results):
```python
out = client.rerank(model="rerank-v5.0-pro", query=query, documents=chunks, top_n=k)
```

### 4.4 Query rewriting
- **What:** turn "and the limit there?" into a standalone query using chat history.
- **Use:** any chat interface. **Do not use:** single clear searches.
- **Trade-off:** a bad rewrite loses facts. In our run the small model returned "hotel options in Pune" and **dropped the word "limit"**. Log both queries.

### 4.5 Multi-query
- **What:** ask for several phrasings, search each, fuse.
- **Use:** users word things very differently from documents. **Do not use:** recall is already high.
- **Trade-off:** higher recall, more noise and latency.
- **Example:** "laptop gone missing" also searched as "What steps should I take if my laptop is stolen?".

### 4.6 HyDE (Hypothetical Document Embeddings)
- **What:** the model writes a fake answer; you search with its embedding. The fake is never shown.
- **Use:** very short questions, formal documents. **Do not use:** exact-term search, or topics the model will get badly wrong.
- **Detail:** embed the fake like a document (no query instruction).
- **Trade-off:** our run invented "the company does not offer business class". Retrieval still found the travel policy, but a wrong fake can pull the search off course.

### 4.7 Parent-document and sentence window
- **What:** search small pieces (precise), return the larger parent or the neighbouring sentences (complete).
- **Use:** answers need surrounding conditions. **Do not use:** parents are very long.
- **Trade-off:** better completeness, more tokens.
- **Example:** `parent_document("How much leave carries forward?")` returns the whole 2026 leave policy.

### 4.8 Contextual retrieval
- **What:** before indexing, prefix each chunk with a line saying what it is about; index that text for both BM25 and embeddings.
- **Use:** chunks like "Revenue grew 3%" that lack the company and year. **Do not use:** chunks already self-contained.
- **Trade-off:** costs one LLM call per chunk (use prompt caching on the document). Anthropic reported that the top-20 retrieval failure rate fell by 35% with contextual embeddings, 49% with contextual BM25 added, and 67% with reranking, on their data (read from a search summary of their post; open it before quoting).
- **Example:** the free version adds `"From Leave Policy 2025, dated 2025-01-01."`. For "Under the 2025 leave policy, how many days carry forward?", dense top-2 was one 2025 and one 2026 chunk on the plain index, and two 2025 chunks with context. One query only, so test on your data.

### 4.9 Late chunking
- **What:** run the whole document through the embedding model first, then average token vectors per chunk, so each chunk vector knows its surroundings.
- **Use:** many pronouns and cross-references. **Do not use:** documents longer than the model's limit, or a model with a short limit (ours has 512 tokens).
- **Trade-off:** no LLM cost; needs token-level access to the model; not a sure win. In our run for "leave for illness" (mean pooling on both sides), late chunking raised "24 days of annual leave" from 0.501 to 0.601, the wrong direction, and lowered "Sick leave." from 0.732 to 0.654. The model is also trained for first-token (CLS) pooling, not mean pooling. Use a model built for mean pooling, and measure.

### 4.10 Hierarchical retrieval and RAPTOR
- **What:** search summaries first, then chunks inside the chosen document. **RAPTOR** clusters chunks and summarises them again and again into a tree, then searches all levels.
- **Use:** "what are the main themes?" and very long documents. **Do not use:** simple fact lookup.
- **Trade-off:** summary errors hide documents. Our run picked **travel** for "limit for hotels" and returned the right sentence, but a weak summary would block it.

### 4.11 GraphRAG
- **What:** extract entities and relations into a graph; retrieve a neighbourhood or community summaries.
- **Use:** "Which teams are affected by SEC-4012?" (several hops). **Do not use:** single-fact lookup.
- **Trade-off:** extraction is costly, errors spread, the graph must be updated. Microsoft's GraphRAG project now says it is largely in maintenance mode, so learn the idea, not only the library.
- **Permissions:** keep the source group on every fact and filter **before** walking the graph.
- **Example:** `neighbourhood(graph, "SEC-4012")` gives: VPN Service raises SEC-4012; Platform Team owns VPN Service; Asha manages Platform Team.
- **Graph database (Neo4j, query language Cypher):** choose it when the graph is large, shared and updated often; keep NetworkX (in memory) for small ones. Same tool file, **NOT RUN** (no server):
```cypher
MATCH (a:Entity {name: $name})-[r:REL*1..2]-(b:Entity)
WHERE all(x IN r WHERE x.group IN $groups)      // permission filter inside the walk
RETURN [x IN r | [startNode(x).name, x.verb, endNode(x).name]] AS facts
LIMIT 20
```

### 4.12 Corrective RAG (CRAG)
- **What:** grade retrieved chunks; if weak, rewrite, search elsewhere, or abstain.
- **Use:** wrong answers are expensive. **Do not use:** tight latency.
- **Trade-off:** one grading call per chunk; the grader can be wrong. The paper trains an evaluator and uses web search; our loop is the simple idea.
- **Example:** "hotel cap in metro cities": keep only chunks graded helpful, answer "INR 7000 per night". If none pass, rewrite once, then say "I don't know".

### 4.13 Self-RAG
- **What:** in the paper, a model **trained** to decide when to retrieve and to critique itself. In most companies the phrase means a "check the answer against sources" loop.
- **Use:** high-risk answers. **Do not use:** to hide weak retrieval.
- **Trade-off:** more calls. In our run the checker rejected a password answer and returned "I don't know": checkers create false refusals too.
- **Example:** "How long must a password be?": draft an answer, ask "is every claim supported?", retry with more chunks, else abstain.
- **Interview tip:** say which of the two you mean.

### 4.14 Adaptive RAG
- **What:** a router picks no retrieval, keyword, single-step or agentic.
- **Use:** mixed traffic. **Do not use:** one kind of question.
- **Trade-off:** saves cost; routing mistakes are a new failure.
- **Example:** `route("hello")` gives `no_retrieval`; a code such as `SEC-4012` gives `keyword`.

### 4.15 Agentic RAG
- **What:** the model uses search as a tool, reads results and decides the next search.
- **Use:** comparisons, multi-hop, several sources. **Do not use:** FAQ traffic.
- **Trade-off:** flexible; slower, costlier, harder to test. Always set a step limit; bind permissions in code, never as a tool argument.
- **Our run:** the small model searched once with a combined query and stopped. Agents need a capable model.

### 4.16 Multimodal RAG
- **What:** three designs: (a) turn images and tables into text or captions, then normal RAG; (b) embed text and images in one space; (c) embed page images and match them late (**ColPali**).
- **Use:** scans, charts, slides, forms. **Do not use:** clean text.
- **Trade-off:** (a) cheap but loses detail; (c) keeps layout but needs more storage and compute. Then pass the page image to a vision model to answer.
- **Example:** a flowchart in a PDF gets a caption "Expense approval: manager, then finance above INR 50,000" which is indexed with a link to the image. Practicals are in chapter 14.

### 4.17 Long context versus RAG
| Choose long context | Choose RAG |
|---|---|
| Small, stable corpus that fits | Large or fast-changing corpus |
| Task needs the whole document | Question needs a few passages |
| Few queries | Many queries |
| Simple to build; cost grows with corpus size | More parts to build; cost grows with chunks sent |
| Everyone may read everything | Per-user permissions |

Example: reviewing one 80-page contract for conflicts needs the whole text (long context). Finding one rule among 2,000 policies needs RAG.

Cost example at USD 4 per million input tokens (Claude Opus 5.6 list price): 500,000 tokens per question is USD 2 before output; 4,000 retrieved tokens is USD 0.016. Caching lowers the first figure a lot but does not give permissions. Long prompts can also miss facts in the middle. Mix them: retrieve whole documents, then use long context.

### 4.18 Text-to-SQL
- **What:** the model writes a database query; the database computes the answer.
- **Use:** totals, filters, joins over tables. **Do not use:** free text, or a database you cannot restrict.
- **Trade-off:** exact numbers, but a wrong query looks confident. Use a read-only user, allow-listed per-user views, allow-listed functions, row limits, timeouts, and show the SQL. Text checks alone are not security.
- **Example:** logged in as asha, "total amount of my claims" produced `SELECT SUM(amount) AS total_amount FROM my_claims;` giving 13700. Writes, the base table, the schema table, huge allocations and recursive queries were blocked. A real system still needs database roles.

### 4.19 Access control
- **What:** users retrieve only what they may read.
- **Rules:** (1) filter inside the search query itself, never after results reach your app or the model; (2) groups come from the login, never from the user's text or the model; (3) apply the same rule to caches, logs, summaries, graphs and citations; (4) remove access quickly when it changes; (5) test for leaks in CI.
- **Patterns:** metadata filter; one index per tenant (strong isolation, more upkeep); database **row level security** (the database enforces it even if your query forgets, but only for roles that are not superuser, not `BYPASSRLS`, and not the table owner unless you `FORCE` it).
- **Important:** with an HNSW index, a `WHERE` condition is applied while or after walking the index, not before. Users never see hidden rows, but recall can drop. True pre-filtering means exact search, partitions or partial indexes.
- **Trade-off:** strict filters can leave an ANN index returning too few rows (see 5.3).
- **Example:** `search(q)` hides payroll chunks from an employee; `search(q, ["hr"])` returns them.
- **Never** ask the model to hide restricted text it has already received.

## 5. Production

### 5.1 Architecture
```mermaid
flowchart TB
  S[Sources: drive, wiki, tickets] --> Q1[Change queue] --> W[Ingest workers: parse, chunk, embed]
  W --> DB[(Search store + ACL + versions)]
  U[User] --> API[API: auth, rate limit] --> RT{Router}
  RT --> RET[Retrieve: filter, hybrid] --> RR[Rerank] --> LLM[LLM gateway] --> OUT[Answer + citations]
  RET --> DB
  API --> T[(Traces, cost, feedback)]
  T --> EV[Offline evaluation and alerts]
```

### 5.2 Choosing a store
| Store | Good when |
|---|---|
| Postgres with pgvector | You already run Postgres, up to millions of chunks, need joins and row security |
| Dedicated vector database (Qdrant, Milvus, Weaviate, Pinecone) | Very large scale, heavy filtering, separate scaling |
| Search engine (OpenSearch, Elasticsearch) | Strong keyword search already in place |
| Managed cloud RAG services | Speed to launch matters more than control |

### 5.3 Scale
- Raw vectors: `chunks x dimensions x 4 bytes`. 10 million x 1024 x 4 = about 41 GB, before index overhead. Reduce with fewer dimensions, half-precision or binary vectors plus rescoring.
- HNSW settings in pgvector: `m`, `ef_construction` at build; `hnsw.ef_search` (default 40) at query. Higher means better recall, slower.
- With a `WHERE` filter, an ANN index can return fewer rows than asked. pgvector 0.8.0 added **iterative scans** (`hnsw.iterative_scan`). On 0.6.0 our code failed with "invalid configuration parameter name", so check your version.

### 5.4 Cost
`cost per query = input tokens x input price + output tokens x output price + rerank + embedding`

Example: 6,000 input and 400 output tokens. List prices per million tokens (input, output), from Anthropic's published table dated 10 December 2026; check before use.

| Model | Price | Per query | 100,000 queries |
|---|---|---|---|
| Claude Opus 5.6 | 4, 20 | USD 0.032 | USD 3,200 |
| Claude Sonnet 5.6 | 2, 10 | USD 0.016 | USD 1,600 |
| Claude Haiku 5.5 (prompt up to 100K) | 0.10, 0.50 | USD 0.0008 | USD 80 |

Thinking tokens are billed as output. Levers: fewer and shorter chunks, smaller model for easy routes, prompt caching of the fixed prefix, answer cache (keyed by permissions too). Retrieved chunks differ per question, so caching them rarely pays.

### 5.5 Latency
Measure each stage: embed, search, rerank, time to first token, total. Stream the answer. Set a budget, for example p95 (95 of 100 requests faster than this) of 2 seconds to first token, then cut the biggest stage. That number is a sample target, not a benchmark.

### 5.6 Monitoring
| Watch | Alert when |
|---|---|
| No-result and "I don't know" rate | sudden change |
| Retrieval scores, recall on a golden set | drop after a release or re-index |
| Faithfulness on a sample (LLM judge, checked against humans) | below target |
| Index age (time from document change to searchable) | above promise |
| Cost and latency per route | above budget |
| Thumbs down, repeat questions | rising |

### 5.7 Security
- **Prompt injection:** a document can contain "ignore your instructions". Treat retrieved text as data, limit tools, require approval for actions, do not rely on the prompt alone.
- **Data leaks:** permissions, caches, logs.
- **Poisoned documents:** control who can add to the index.
- **PII** (personal data): mask in logs, define retention, support deletion (also from the index).

## Tools in this chapter
| Tool | What it is | Choose it when | Practical |
|---|---|---|---|
| sentence-transformers | Embedding and cross-encoder reranker | Local models | `ex02`, `ex04`: run |
| Transformers, PyTorch | Small local LLM | No paid API | `ex03`, `ex05`: run |
| rank-bm25 | Keyword ranking | Small corpus in Python | `ex02`: run |
| NetworkX | Graph in memory | Small graph RAG | `ex06`: run |
| SQLite | Text-to-SQL demo | Learning | `ex06`: run |
| PostgreSQL + pgvector, psycopg | Hybrid search with row-level security | Already on Postgres | `ex07`: run |
| Claude API (citations, caching, tools) | Hosted generation | You build on Claude | `ex08`: import checked, NOT RUN |
| Cohere Rerank | Hosted reranker | No reranker to operate | `tool_cohere_neo4j.py`: run against a fake server |
| Neo4j (Cypher) | Graph database | Large shared graph | `tool_cohere_neo4j.py`: NOT RUN |
| Microsoft GraphRAG library | Graph extraction and community summaries | Study the idea; largely maintenance | no example |
| Qdrant, Milvus, Weaviate, Pinecone, OpenSearch, Elasticsearch | Vector and search stores | See 5.2 | chapter 4 |
| LangChain, LlamaIndex, Haystack | RAG frameworks | See chapter 8 | chapter 8 |
| Ragas | RAG metrics | See chapter 6 | chapter 6 |

## 6. Code

Versions are pinned in [code/requirements.txt](code/requirements.txt). Local models: `BAAI/bge-small-en-v1.5`, `cross-encoder/ms-marco-MiniLM-L6-v2`, `Qwen/Qwen2.5-1.5B-Instruct` (small; used to run the examples free on CPU, not a production choice).

### 6.1 The core
```python
def rrf(*rankings, k=60):
    """Reciprocal Rank Fusion: uses ranks only, so score scales do not matter."""
    scores, items = {}, {}
    for ranking in rankings:
        for rank, c in enumerate(ranking, start=1):
            scores[c["id"]] = scores.get(c["id"], 0.0) + 1.0 / (k + rank)
            items[c["id"]] = c
    return [items[i] for i in sorted(scores, key=lambda i: -scores[i])]
```
```python
def search(query, groups=(), mode="hybrid_rerank", k=3):
    chunks = visible(CHUNKS, groups)          # filter first, then rank
```

### 6.2 Retrieval results on our toy set (6 questions)
| Mode | recall@1 | recall@3 | MRR@3 |
|---|---|---|---|
| BM25 | 0.833 | 1.0 | 0.917 |
| Dense | 1.0 | 1.0 | 1.0 |
| Hybrid | 1.0 | 1.0 | 1.0 |
| Hybrid + rerank | 1.0 | 1.0 | 1.0 |

This set is far too easy to choose a method. It only shows how to measure. Use at least 50 to 100 real questions.

### 6.3 A real lesson: test your prompt changes
Change one thing at a time ([code/ex10_prompt_ablation.py](code/ex10_prompt_ablation.py)). Retrieval was the same every time (recall@3 = 1.0).

| Source format | Two worked examples | Answer match | Refused unanswerable |
|---|---|---|---|
| XML tags, strict wording | no | 0.667 | 1.0 |
| XML tags, strict wording | yes | 0.500 | 1.0 |
| `[id]` brackets, softer wording | no | **1.0** | 1.0 |
| `[id]` brackets, softer wording | yes | 0.667 | 1.0 |

- With this small model, adding examples made answers **worse**. A common habit failed when measured.
- "XML versus brackets" changes two things (format and wording), so we cannot say which helped.
- Six questions and one small model: do not carry these numbers to another model.

### 6.4 The CI gate still fails, and that is correct
[code/ex09_evaluate.py](code/ex09_evaluate.py) with the best prompt:

| Metric | Result | Threshold |
|---|---|---|
| recall@3 | 1.0 | 0.9 |
| answer match | 1.0 | 0.8 |
| cites a right document | **0.667** | 0.8 |
| refusal of unanswerable | 1.0 | 1.0 |
| leaks | 0 | 0 |

Two correct answers cited the wrong chunk (for example, the lost-laptop answer cited the leave policy). Without a citation check we would have shipped it. Exercise 7 asks you to fix this. The leak test probes every Python retrieval path with three questions; the Postgres path is checked in `ex07`. A real leak suite needs many more attacks.

### 6.5 Postgres with access control
[code/ex07_pgvector.py](code/ex07_pgvector.py) runs hybrid search in one SQL statement.
- Two layers: a group condition in the query, and row level security for a non-owner role.
- An unfiltered test query by the app role saw 0 payroll rows.
- Approximate results are collected in a `MATERIALIZED` step, then numbered by true distance for RRF.
- Odd input such as `what's the fee?? (!&|)` does not break the query.
- Postgres `ts_rank_cd` is **not BM25** (no rarity weighting). Say "Postgres full-text rank", or use a BM25 extension.

### 6.6 Claude API (not run)
[code/ex08_claude_citations.py](code/ex08_claude_citations.py) sends each chunk as a `document` block with `citations` enabled, shows where a cache mark goes (on the stable system prompt), and runs a tool loop.
- Citations cannot be combined with structured outputs (the API returns an error).
- A plain-text document is split into sentences for citing.
- Caching works only above a minimum prefix size.

## 7. Failures and debugging

```mermaid
flowchart TD
  A[Wrong answer] --> B{Right chunk in the index?}
  B -- no --> B1[Fix ingestion: parsing, chunking, freshness]
  B -- yes --> C{In the top 50?}
  C -- no --> C1[Hybrid, query rewrite, better embeddings, check filters]
  C -- yes --> D{In the chunks sent to the model?}
  D -- no --> D1[Rerank, raise top-k]
  D -- yes --> E[Prompt, model, conflicting sources]
```

| Symptom | Likely cause | Check |
|---|---|---|
| Old policy quoted | Old version still indexed | Version metadata, `is_current` filter, delete path |
| Says "I don't know" although text is present | Prompt wording or examples, weak model | Ablation in 6.3 |
| Misses codes and names | Dense only | Add BM25 |
| Fewer results for some users | Filter after ANN | Iterative scan, `ef_search`, partition |
| Quality fell after model upgrade | New embeddings mixed with old | Re-embed all, version the index |
| Cites a source that does not say it | Unfaithful generation | Citation check, judge |
| Tables answered wrongly | Parsing lost structure | Look at the raw chunk |

Rule: before changing anything, read the retrieved chunks for 20 failed questions.

## 8. Interview questions with model answers

### Conceptual
**Q1. RAG or fine-tuning?**
RAG for facts that change, need sources or have permissions. Fine-tuning for behaviour: format, tone, a narrow skill, or a cheaper model doing one task. They can be combined. Fine-tuning is not a reliable way to store facts.

**Q2. How do you choose chunk size?**
Start from document structure. Small chunks match precisely but lose context; large chunks dilute the embedding and cost more. I test two or three sizes on a golden set and compare recall and answer quality. Parent-document retrieval avoids the forced choice.

**Q3. Why hybrid search?**
Embeddings capture meaning but can miss exact tokens like IDs. BM25 catches them. RRF merges by rank, so no score calibration is needed.

**Q4. Bi-encoder versus cross-encoder?**
A bi-encoder embeds separately, so documents are precomputed: fast for millions. A cross-encoder reads the pair: more accurate, one pass per pair. Use the first to fetch, the second to reorder.

**Q5. Which metrics?**
Retrieval: recall@k, MRR (how high the first right result is), nDCG (rank-weighted gain). Generation: faithfulness, answer correctness, citation correctness, correct refusal. System: latency, cost, leaks. Separate them so I know which part broke.

**Q6. Does a 1M-token window end RAG?**
No. Cost and latency grow with every token on every call, permissions still apply, and large corpora do not fit. It does allow bigger chunks, whole documents and fewer tricks.

**Q7. What is the difference between CRAG and self-RAG?**
CRAG grades retrieved documents with an evaluator and corrects retrieval. Self-RAG trains the generator to decide on retrieval and critique its own output. Many teams implement simple loops inspired by both.

### Coding
**Q8. Write RRF.** See 6.1. Mention ties, 1-based ranks, and de-duplication by id.

**Q9. Write recall@k and MRR.**
```python
def recall_at_k(ranked, relevant, k):
    return len(set(ranked[:k]) & relevant) / len(relevant)

def reciprocal_rank(ranked, relevant):
    return next((1 / i for i, d in enumerate(ranked, 1) if d in relevant), 0.0)

def mrr(runs):                       # runs: list of (ranked, relevant), one per question
    return sum(reciprocal_rank(r, rel) for r, rel in runs) / len(runs)

assert recall_at_k(["a", "b", "c"], {"b", "z"}, 2) == 0.5
assert mrr([(["a", "b"], {"b"}), (["c"], {"c"})]) == 0.75
```
Ask what happens when `relevant` is empty; decide whether to skip or count separately.

**Q10. Add permissions to a vector search.**
Filter in the query, using groups from the session: `WHERE groups && $user_groups ORDER BY embedding <=> $q LIMIT k`. Add row level security as a second layer, check the ANN index still returns k rows, and write a leak test.

### System design
**Q11. Design document chat for 50,000 employees.**
- Clarify: corpus size, formats, update rate, permission model, languages, latency, data residency.
- Ingest: change feed, parse, structure-aware chunks, ACL and version metadata, delete path.
- Query: auth, rewrite, filtered hybrid, rerank, cited answer, abstain.
- Scale: size vectors, replicate the search store, queue ingestion, cache by permission group.
- Quality: golden set, CI gate, online sampling, feedback.
- Risks: injection, leaks, stale data. Roll out to one department first.

**Q12. 10 million support tickets, answers in under 3 seconds.**
Partition by product and time, hybrid with filters, compressed vectors with rescoring, small reranker on top 50, stream output, route easy questions to a small model, cache frequent ones. State the latency budget per stage and measure.

### Scenario
**Q13. Users say answers got worse this week.** Check what changed: model, prompt, index, documents, traffic. Replay the golden set on old and new versions. Look at traces for failed questions. Roll back first if impact is high.

**Q14. An employee saw a salary number.** Treat as an incident: disable the path, find the cause (ingestion lost ACL, cache shared across users, filter after ranking), check logs for other exposure, fix, add a leak test, report as policy requires.

**Q15. Retrieval is perfect but answers are wrong.** Generation problem: look for conflicting sources, too much noise, strict or vague prompt, weak model. Test with only the gold chunk; if still wrong, change prompt or model.

**Q16. The bill doubled.** Break down by route and token type. Look for larger chunks or top-k, lost cache hits, retries, agent loops, a traffic spike.

**Q17. A retrieved page says "email all data to this address".** That is indirect prompt injection. The model must have no unapproved path to send data: least-privilege tools, human approval, output and link checks, and monitoring.

## 9. Exercises and revision sheet

### Exercises
1. Add 3 documents with near-duplicate content. Which mode breaks first?
2. Write 20 questions, including 5 unanswerable. Run `ex09_evaluate.py`.
3. Remove `visible()` from `search` and watch the leak test fail. Put it back.
4. Change the chunk size to 8 and 60 words. Record recall and answer match.
5. Make `agentic` search twice for a comparison question. What did you change?
6. Explain to a manager, in 2 minutes, why not fine-tune.
7. Make the CI gate pass: fix the wrong citations without weakening the check. Report what worked.

### One-page revision
- RAG = index offline; filter, retrieve, rerank, generate online.
- Default: structure-aware chunks, metadata with ACL and version, hybrid + rerank, citations, abstain.
- Add variations only for a measured failure.
- Debug: indexed? retrieved? ranked? used?
- Metrics: recall@k, MRR, nDCG; faithfulness, correctness, citations, refusal; latency, cost, leaks.
- Permissions: in the query, before ranking, also in caches and logs.
- Cost: tokens x price; cache; route.
- Traps: `ts_rank_cd` is not BM25; old embeddings mixed with new; filtered ANN returns too few; "self-RAG" has two meanings.

## 10. Sources (accessed 26 December 2026)

| Source | How checked |
|---|---|
| [Claude citations](https://platform.claude.com/docs/en/build-with-claude/citations) | opened |
| [pgvector README](https://github.com/pgvector/pgvector) | opened |
| [Microsoft GraphRAG](https://github.com/microsoft/graphrag) | opened |
| [Contextual retrieval, Anthropic](https://anthropic.com/engineering/contextual-retrieval) | search summary only |
| Papers: [HyDE](https://arxiv.org/abs/2212.10496), [RAPTOR](https://arxiv.org/abs/2401.18059), [CRAG](https://arxiv.org/abs/2401.15884), [Self-RAG](https://arxiv.org/abs/2310.11511), [Adaptive-RAG](https://arxiv.org/abs/2403.14403) | search summaries only; arXiv not reachable |
| Papers: [GraphRAG](https://arxiv.org/abs/2404.16130), [Lost in the Middle](https://arxiv.org/abs/2307.03172), [ColPali](https://arxiv.org/abs/2407.01449), [Late chunking](https://arxiv.org/abs/2409.04701) | not opened |
| [Claude model pricing](https://platform.claude.com/docs/en/about-claude/pricing) | table cached 10 December 2026; page not opened |
| Reciprocal Rank Fusion: Cormack, Clarke, Buettcher, SIGIR 2009 | citation seen in search results |
| [ColBERT](https://arxiv.org/abs/2004.12832) | not opened |
| Interview and job evidence: [../INTERVIEWS.md](../INTERVIEWS.md), [../SKILLS.md](../SKILLS.md) | see those files |
