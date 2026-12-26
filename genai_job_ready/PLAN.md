# Plan: Generative AI, Job Ready

Reader: 5 to 6 years in data science and ML, new to building GenAI in depth.

`Old` = `LLM-Engineering-Book/` (O) and `production_llm/` (P). "Reuse" means copy what is still correct after checking it; "Update" means rewrite dated parts; "New" means write fresh.

## Chapters, in study order
| # | Chapter | Main topics and variations | Old material | Work | Project |
|---|---|---|---|---|---|
| 1 | LLM foundations | Tokens, attention, transformers, sampling, context, KV cache, reasoning and MoE models, choosing a model | O 1.x | Reuse, update | Model comparison on cost, speed and quality |
| 2 | LLM APIs and reliability | Streaming, structured output, tool calling, retries, rate limits, provider layer | O 2.2, 2.3; P 2, 4, 6 | Update | Reliable extraction service |
| 3 | Prompt and context engineering | Few-shot, reasoning prompts, caching, memory, token budgets, DSPy | O 2.1; P 5, 7 | Update | Versioned prompt pipeline with tests |
| 4 | Embeddings and search | Embedding models, BM25, dense, hybrid, late interaction, HNSW, IVF, vector databases | O 4.1; P 9 | Update | Search engine with measured recall |
| 5 | RAG (pilot) | Naive, hybrid, rerank, query rewrite, HyDE, multi-query, parent, contextual, late chunking, RAPTOR, GraphRAG, agentic, corrective, self, adaptive, multimodal, text-to-SQL, access control, long context versus RAG | O 4.x; P 8-11, 16 | Reuse, update, new | Policy assistant with citations and permissions |
| 6 | Evaluation | Golden sets, retrieval metrics, LLM judge and calibration, agent evals, CI, A/B tests | O 4.5, 8.1; P 18 | Update | Evaluation harness for project 5 |
| 7 | Agents | Loop by hand, ReAct, plan and execute, reflection, state, human approval, multi-agent | O 5.x; P 13-15 | Update | Support agent with approval step |
| 8 | Frameworks | LangGraph, LangChain v1, LlamaIndex, provider SDKs, Google ADK, no framework | O 3.x; P 14 | Update, new | Same agent built two ways |
| 9 | MCP and agent connections | MCP 2026-07-28, agent skills, agent-to-agent, sandboxing, computer use | O 5.3; P 12 | New, update | MCP server with authorisation |
| 10 | Fine-tuning | When to do it, data, LoRA, QLoRA, DoRA, DPO, reinforcement fine-tuning, distillation | O 6.x | Update, new | Fine-tune a small model and measure the gain |
| 11 | Serving, cost and latency | vLLM, SGLang, quantization, batching, speculative decoding, routing, semantic cache | O 9.2; P 21, 22 | Update | Serve a model and load test it |
| 12 | LLMOps and deployment | Tracing, OpenTelemetry, monitoring, CI/CD, Docker, Kubernetes, AWS, Azure, GCP | O 3.3, 9.x; P 19, 22-24 | Update | Deploy project 5 with dashboards |
| 13 | Security and safety | Prompt injection, data leaks, PII, guardrails, agent permissions, red teaming | O 8.2; P 20 | Reuse, update | Attack and defend project 7 |
| 14 | Multimodal | Vision, document extraction, speech, diffusion basics | O 7.x; P 17 | Update | Document extraction pipeline |
| 15 | System design | 10 designs: document chat, support agent, e-commerce search, code review, text-to-SQL and more | O 10.1 | New | Design write-ups |
| 16 | Interview and career | Question bank, coding drills, ML revision, trade-offs, resume lines | O Appendix; P 25, 26 | New | Capstone: agentic RAG, evaluated and deployed |

## Each chapter contains
1. Business problem with an example
2. Theory, basic to advanced, with diagrams
3. Every variation: when to use, when not to, trade-offs
4. Production use: architecture, cost, latency, monitoring, security
5. Tested code with pinned versions
6. Failures and debugging
7. Interview questions with model answers
8. Exercises, revision sheet, a spoken version, dated sources
9. Project: problem, data, milestones, acceptance tests, metrics, hints. No full solution; you build it.

## How the work runs
1. Per chapter: research current posts, questions and docs; check the old material; write a chapter plan; write; run the code; review.
2. After each chapter, STOP and ask before the next. Continue without asking only if the reader has clearly said to complete the book.
3. Never edit or delete existing files without permission.
4. Order of writing: chapter 5 first as the pilot, then 1 to 4, then 6 onward.

## Token use
One chapter per session, medium effort, high only for review of hard chapters. `STATUS.md` lets a new session resume.
