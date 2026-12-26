# Gap report: LLM-Engineering-Book (L) and production_llm (P), audited 2026-12-26
Paths: L = LLM-Engineering-Book/, P = production_llm/. Read only; nothing changed.
"verified" = checked against the URL as returned by web search (official page unless marked secondary). Findings marked "suspected" must be checked before use.

## 1. Coverage by topic
| Topic | L | P | Reuse |
|---|---|---|---|
| Attention, tokenization, sampling, KV cache | good | partial | L 1.1, 1.2, 1.3 |
| Reasoning models; model selection | partial | partial | L 1.4 (framework only), 2.3.1; P ch26 |
| APIs, streaming, retries, rate limits | good | good | L 2.3.1-3; P ch02, ch04 |
| Structured output, tool calling | good (dated) | good | P ch06, ch12; L 2.2.x |
| Provider abstraction | partial | good | P ch04 (after temperature fix) |
| Prompting; context engineering | good; partial | good | L 2.1.x; P ch05, ch07 |
| Caching, memory | partial | good | P ch21, ch11, ch07 |
| Embeddings, vector DB, ANN | good | good | L 4.1; P ch09 |
| Ingestion, chunking | good | good | L 4.2; P ch08 |
| Naive, hybrid, rerank RAG | good | good (2 bugs) | L 4.3; P ch10 |
| Rewrite, multi-query, HyDE | good | rewrite/HyDE good, multi-query none | L 4.3.d; P ch10 |
| Parent-doc, sentence-window, contextual | partial (short) | parent partial; contextual none | L 4.4.a, 4.4.e |
| GraphRAG, agentic RAG | partial | good | P ch11; L 4.4.b, d |
| CRAG, self-RAG | partial (no code) | passing mention / none | L 4.4.c |
| Long context vs RAG; routing | partial | partial | L 4.4.f |
| Multimodal RAG | partial | none | L 4.2.d, 7.3 |
| Text-to-SQL | none | good | P ch16 |
| RAG access control | partial | good | P ch10 (ACL section, leak test) |
| RAG evaluation | partial | good | P ch18; L 4.5 concepts |
| Agent loop, ReAct, patterns, state, HITL | partial | good | P ch13-15; L 5.1, 5.4 |
| MCP; sandboxing | partial (old spec); passing | partial (stdio, old spec); passing | P ch12; L 5.3 concepts |
| LangGraph, LangChain, LlamaIndex, SDKs | good but dated APIs | LangGraph good | P ch14; L 3.x, 5.2 |
| Fine-tuning: LoRA, QLoRA, DPO, quantization, distillation | good | none (refusal criteria only) | L 6.1-6.5 |
| Evaluation | partial | good | P ch18; L 8.1 |
| LLMOps: tracing, CI/CD, monitoring, drift, A/B | partial | good | P ch19, ch23, ch24; L 9.1, 9.3 |
| Serving: vLLM, batching, speculative, routing, cache | partial | partial (API serving, cost) | L 9.2; P ch21, ch22 |
| Security | partial | good | P ch20; L 8.2 |
| Multimodal, speech, diffusion | good (intro) | extraction good | L 7.x; P ch17 |
| System design | partial (L 10.1 only) | partial (one running system) | L 10.1 |
| Cloud: Bedrock, Azure, Vertex | none/passing | none/passing | - |
| Interview, career | partial | good | P ch25 and "Interview corner"; L Appendix |

## 2. Missing (searched several spellings in both books)
| Item | Note |
|---|---|
| Late chunking; RAPTOR/hierarchical summaries; ColBERT/late interaction | zero hits in both |
| Adaptive RAG | zero hits; L 4.4.f covers only routing |
| Multi-query, contextual retrieval, self-RAG in P | L only |
| Worked, runnable code for CRAG, self-RAG, GraphRAG, parent-document | L 4.4 is prose/sketch; P ch11 has graph code only |
| Contextual-retrieval measured results, cost math | L 4.4.e says "substantially reduces", no numbers |
| Multimodal retrieval (ColPali-style page embeddings) in depth | L has only captions/multimodal embeddings |
| Filtered-ANN recall (iterative scan), binary/scalar quantization in depth | see Wrong W3 |
| Reinforcement fine-tuning, GRPO, DoRA | zero hits |
| A2A | zero hits |
| Claude Agent SDK, Google ADK, Microsoft Agent Framework | zero or no depth |
| Computer-use agents, Agent Skills | zero hits |
| SGLang | zero hits |
| Code-execution sandbox design | only passing mentions |
| OWASP Agentic Top 10 (ASI01-10) | suspected missing: not searched beyond "OWASP"/"LLM0x" hits. https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/ |
| Bedrock / Azure / Vertex chapter | names only |
| 10+ worked system designs | not present |

## 3. Outdated
| # | file:line | What changed | Source |
|---|---|---|---|
|O1| L "2.3 Working with APIs/2.3.1_...md":54; "3.1 LangChain core/3.1.3_...md":44,94 | claude-opus-4-8 is not current; current: claude-opus-5-6, claude-sonnet-5-6, claude-haiku-5-5, claude-fable-5-2 | verified https://platform.claude.com/docs/en/models/overview |
|O2| L 3.1.3:45 | gemini-3-pro: preview shut down 9 Mar 2026; use gemini-3.1-pro-preview or newer | verified https://ai.google.dev/gemini-api/docs/changelog |
|O3| L (39 hits) e.g. 3.1.1:111, 3.1.2:91, 4.3:120, 4.4:77; L 1.4:25-28,76-79 | GPT-5.5 / old model landscape; newer GPT-6.x reported | secondary, verify on OpenAI docs https://tecadmin.net/models/gpt/ |
|O4| L 4.3:65,90,116; 3.3.2:96-97 | LangChain 1.0 moved langchain.retrievers, embeddings cache, storage to langchain_classic | verified https://docs.langchain.com/oss/python/migrate/langchain-v1 (EnsembleRetriever path not confirmed) |
|O5| L 4.3:93 | rerank-v3.5 is superseded; 4.0 and 5.0 listed | verified https://docs.cohere.com/docs/rerank |
|O6| L 4.4:73-79 | ReActAgent.from_tools / agent.chat removed in llama-index 0.13; use workflow agents (code fails on current version) | verified https://docs.llamaindex.ai/en/stable/api_reference/agent/workflow ; release notes https://newreleases.io/project/github/run-llama/llama_index/release/v0.13.0 |
|O7| L 4.2:61-62 | llama_parse package deprecated (maintenance ended 1 May 2026); use llama-cloud | verified https://pypi.org/pypi/llama-parse |
|O8| L 4.5:59-72 | ragas 0.4: evaluate() deprecated (use @experiment), metrics in ragas.metrics.collections; column names changed | verified https://docs.ragas.io/en/latest/howtos/migrations/migrate_from_v03_to_v04/ |
|O9| L 4.5:125-129 | LangChainStringEvaluator is the legacy LangSmith evaluator API | suspected, not verified |
|O10| L 5.2:30; 5.4:47-58 | create_react_agent deprecated; use langchain.agents.create_agent | verified https://docs.langchain.com/oss/python/migrate/langgraph-v1 |
|O11| L 5.2:128-133,171 | AutoGen is in maintenance; successor Microsoft Agent Framework 1.0 | verified https://devblogs.microsoft.com/agent-framework/microsoft-agent-framework-version-1-0/ |
|O12| L 5.3:92; P 12:135-175,1025-1050 | MCP spec 2026-07-28 is stateless (no initialize handshake / session id) | verified https://blog.modelcontextprotocol.io/posts/2026-07-28/ |
|O13| L 5.3:106-128 | MCP Python SDK v2 renames FastMCP to MCPServer; P 12:247 "uv add mcp" is unpinned | rename verified https://py.sdk.modelcontextprotocol.io/v2/migration/ ; break in P's @server.list_tools() (12:1037-1046) suspected, not verified |
|O14| L 6.1:119-145 | OpenAI self-serve fine-tuning: no new jobs after 15 Dec 2026 | verified https://developers.openai.com/api/docs/deprecations |
|O15| L 6.4:71-73 | AutoAWQ deprecated; use llm-compressor | verified https://docs.vllm.ai/en/stable/features/quantization/auto_awq/ |
|O16| L 9.2:15,20,171; 6.2:162,248; Appendix:50 | TGI in maintenance mode (archived per secondary source); use vLLM or SGLang | verified https://huggingface.co/docs/text-generation-inference/index |
|O17| L 2.2.1:82,210,222 | Says Anthropic structured output = forced tool; native output_config.format exists (P 06:80 already correct) | verified https://platform.claude.com/docs/en/build-with-claude/structured-outputs |
|O18| P 04:1155-1175 | same forced-tool workaround in the provider layer, although P 04:3037 cites native path | same URL; forced tool_choice with thinking on: suspected issue |
|O19| P 20:100-112 | OWASP LLM Top 10 2025; a 2026 edition is out (same 10 areas, renamed/reordered) | verified https://genai.owasp.org/announcement/owasp-genai-security-project-unveils-2026-top-10-for-llm-applications-new-agent-control-standard-and-sponsors-as-community-tops-30000-members/ |
|O20| P 19:55-69 | gen_ai.* attribute names still right, but conventions moved to a separate semantic-conventions-genai repo and are partly unstable | secondary https://opentelemetry.io/docs/specs/semconv/registry/attributes/gen-ai/ |

## 4. Wrong (bugs or false statements)
| # | file:line | Problem and correction | Source |
|---|---|---|---|
|W1| P 10:66 and 10:414 (params built in hybrid.py search(), ~10:530) | Raw user question goes into to_tsquery(), which raises a syntax error for normal text. Use websearch_to_tsquery or plainto_tsquery (note: they AND the terms, so recall needs thought). The fake pool near 10:1084-1092 hides it. | verified by running on local Postgres 16: to_tsquery('english','what is the administrative fee?') -> ERROR syntax error |
|W2| P 10:9-60 and throughout ("BM25"); Mermaid ~10:88 | ts_rank_cd is not BM25: no IDF or corpus statistics. So the "rare terms" argument for it does not hold. Use a BM25 extension (e.g. pg_textsearch, ParadeDB) or call it Postgres full-text rank. 10:1572 installs rank-bm25, which the SQL does not use. | verified https://www.postgresql.org/docs/current/textsearch-controls.html (older-version snippet) |
|W3| P 10:70-80, hybrid.py | Dense arm never sets hnsw.ef_search; default 40 < candidate_k 50, and ACL/tenant filter is applied after the index scan, so far fewer rows can return. Set ef_search and hnsw.iterative_scan (pgvector 0.8+). ACL itself stays safe. | verified https://docs.pgedge.com/pgvector/v0-8-5/iterative-index-scans/ (mirror); code checked by grep, not run |
|W4| L 2.3.1:60; 3.1.3:44,94; P 04:1073,1166 (adapter always sends temperature, default 0.0) | Claude Opus 4.7+ returns 400 for non-default temperature/top_p/top_k. Omit them. P's Anthropic path fails on current models. | verified https://platform.claude.com/docs/en/release-notes/api (names 4.7, 4.8; newer models suspected same) |
|W5| L 3.1.3:26 | "temperature=0 means the same thing on OpenAI or Anthropic": false now (rejected, see W4). | same as W4 |
|W6| L 3.1.3:93 | "gpt-5.5-mini" does not appear to exist (only gpt-5.5, gpt-5.5-pro; mini tier is gpt-5.4-mini). | suspected; search of https://developers.openai.com/api/docs/models/gpt-5.5 |
|W7| L 2.1.x, 2.2.x, 3.x calls with model="gpt-5.5", temperature=0 (e.g. 2.1.1:119, 2.2.2:90, 3.1.1:111) | GPT-5.5 is a reasoning model and may reject temperature/max_tokens; L 2.3.1:105-106 itself warns of this. | suspected, not verified |

## 5. Not checked
- No book code was run (only the tsquery parse test). W3 and W4 need a live run.
- L 0 Foundations, L 7.x, most of L 1.x, 6.x, 8.x-10.x and P ch01-09, 11-26 were checked by headings and grep, not read in full. Maths and concepts there are not proofread.
- Close reading: L 4.1-4.5 (main sections), P ch10 concepts and hybrid search(), P ch11 concepts.
- Prices, benchmark numbers, company case-study figures, latency figures and "our project run" results in P: not verified.
- Library pins in P (>= ranges, P 02:358-376) not checked against current releases; L mostly has no pins.
- P BOOK_BIBLE.md, CHAPTER_BRIEFS.md, MASTER-PROMPT.md, L README study plan and L audit/ (stale: says 27 files) not audited.
