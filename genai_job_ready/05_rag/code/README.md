# Code for chapter 5

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python ex02_retrieval.py
```

| File | Shows | Run result on 2026-12-26 |
|---|---|---|
| `corpus.py`, `models.py` | Shared data and model access | used by all |
| `ex01_chunking.py` | Chunking | ran |
| `ex02_retrieval.py` | BM25, dense, hybrid, rerank, metrics | ran |
| `ex03_generate_query.py` | Grounded answer, rewrite, multi-query, HyDE | ran |
| `ex04_context_patterns.py` | Parent, window, contextual, late chunking, hierarchical | ran |
| `ex05_loops.py` | Corrective, self-check, adaptive, agentic | ran |
| `ex06_graph_sql.py` | Graph RAG, text-to-SQL | ran |
| `ex07_pgvector.py` | Postgres hybrid search with access control | ran |
| `ex08_claude_citations.py` | Claude citations, caching, tool loop | **not run** (no API key); import checked |
| `ex09_evaluate.py` | CI gate | ran; **fails**: 2 of 6 answers cite the wrong document (chapter 6.3) |
| `ex10_prompt_ablation.py` | Which prompt part matters | ran |

- Models download from Hugging Face on first run (several GB). The local model is small and often wrong on purpose-built hard cases; that is useful for learning failures.
- `RAG_LLM=claude` switches `models.llm` to Claude (not tested).
- `ex07` needs Postgres. It builds with `RAG_ADMIN_DSN` and searches with `RAG_APP_DSN`. It drops the table `chunks` and creates the role `rag_app` with a demo password, so use a scratch database.

## Hosted reranker and graph database (added 2026-12-27)
`tool_cohere_neo4j.py` (`requirements-tools.txt`): the Cohere call ran against a fake server; Neo4j **not run**.
