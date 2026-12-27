# Plan: Generative AI, Job Ready

Reader: 5 to 6 years in data science and ML, new to building GenAI in depth.

Evidence: [SKILLS.md](SKILLS.md), [JOBS.md](JOBS.md), [INTERVIEWS.md](INTERVIEWS.md), [GAPS.md](GAPS.md).

## What the research changes
- Agents (43 of 47 posts) and evaluation (39) are asked more than RAG (26).
- Jobs are production engineering: observability, APIs, system design, security, CI/CD.
- Cloud gets its own chapter: old books only name the services.
- Tool calling and MCP matter; A2A is still rare (2 posts).

## Table of contents
`L` = `LLM-Engineering-Book/`, `P` = `production_llm/`. Reuse = copy only after checking.

| # | Chapter | Main topics and variations | Old material | Work |
|---|---|---|---|---|
| 1 | LLM foundations | Attention, tokens, sampling, context, KV cache, MoE, reasoning models, model selection | L 1.x | Reuse, update |
| 2 | APIs, backend, reliability | FastAPI, async, streaming, structured output, tool calling, retries, rate limits, provider layer | L 2.2, 2.3; P 2, 4, 6 | Update |
| 3 | Prompt and context engineering | Few-shot, reasoning prompts, caching, memory, token budgets, DSPy | L 2.1; P 5, 7 | Update |
| 4 | Embeddings and search | BM25, dense, hybrid, late interaction, HNSW, IVF, vector databases, ingestion | L 4.1, 4.2; P 8, 9 | Update, fix |
| 5 | RAG (pilot) | Naive, hybrid, rerank, rewrite, multi-query, HyDE, parent, contextual, late chunking, RAPTOR, GraphRAG, agentic, corrective, self, adaptive, multimodal, text-to-SQL, access control, long context vs RAG | L 4.x; P 8-11, 16 | Reuse, fix, new |
| 6 | Evaluation | Golden sets, retrieval metrics, LLM judge and calibration, agent evals, CI, A/B tests | L 4.5, 8.1; P 18 | Update |
| 7 | Agents | Loop by hand, ReAct, plan-and-execute, reflection, state, checkpoints, approval, multi-agent, memory | L 5.x; P 13-15 | Update |
| 8 | Frameworks | LangGraph, LangChain, LlamaIndex, provider agent SDKs, ADK, no framework | L 3.x, 5.2; P 14 | Update, new |
| 9 | MCP and agent protocols | MCP 2026-07-28, A2A, agent skills, sandboxing, computer use, agent identity | L 5.3; P 12 | Mostly new |
| 10 | Fine-tuning | When to, data, LoRA, QLoRA, DoRA, DPO, reinforcement fine-tuning, distillation, quantization | L 6.x | Update, new |
| 11 | Serving, cost, latency | vLLM, SGLang, batching, speculative decoding, routing, caching | L 9.2; P 21, 22 | Update |
| 12 | LLMOps and deployment | Tracing, OpenTelemetry, prompt versions, monitoring, drift, gateways, Docker, Kubernetes, CI/CD | L 3.3, 9.x; P 19, 22-24 | Update |
| 13 | Security and safety | Prompt injection, leaks, PII, guardrails, agent permissions, red teaming, OWASP 2026 | L 8.2; P 20 | Update |
| 14 | Multimodal | Vision, document extraction, speech, diffusion basics | L 7.x; P 17 | Update |
| 15 | Cloud GenAI | AWS Bedrock, Azure and Google equivalents, choosing, cost, IAM | none | New |
| 16 | System design | Method plus 10 or more worked designs | L 10.1; P 26 | New |
| 17 | Interview and career | Question bank, coding drills, ML revision, trade-offs, resume, portfolio | L Appendix; P 25 | Update, new |

Every chapter follows the 10-part template: business problem, theory, steps, variations, production, pinned code, failures, interview answers, exercises and revision sheet, dated sources. Plus a spoken version.

## Teaching plan (27 December 2026)
[SESSIONS.md](SESSIONS.md) divides every section of all 17 chapters into 129 sessions of 45 minutes, in the order that is easiest to understand, with ten topics this book doesn't have. The tutor follows that file. The study plan below is the older outline by chapter, for reading alone.

## Study plan
Assumes about 10 hours a week (change it to your number). Weeks are estimates.

| Phase | Chapters | Weeks | You can then |
|---|---|---|---|
| A. Core product | 5, 6 | 1-5 | Build and measure a RAG system |
| B. Foundations | 1-4 | 6-9 | Explain what is under it |
| C. Agents | 7-9 | 10-13 | Build safe, tool-using agents |
| D. Production | 11-13, 15 | 14-18 | Deploy, secure and control cost |
| E. Model and media | 10, 14 | 19-21 | Decide on and run fine-tuning |
| F. Interview | 16, 17, capstone | 22-25 | Interview and show a portfolio |

Interview soon? Do 5, 6, 7, 2, 12, 13, 16 first.

## Projects (you build them)
Data licences are checked when each project is written.

| # | After chapter | Project | Data |
|---|---|---|---|
| P1 | 1 | Compare models on quality, cost, speed | Your own 50-item task set |
| P2 | 2 | Reliable extraction API | SROIE receipts |
| P3 | 3 | Versioned prompt pipeline with tests | Bitext customer support set |
| P4 | 4 | Search engine with measured recall | BEIR SciFact |
| P5 | 5 | Policy assistant with citations and permissions | Public RBI circulars, made-up user roles |
| P6 | 6 | Evaluation harness with CI gate | P5 plus your golden set |
| P7 | 7 | Support agent with approval step | Synthetic orders database |
| P8 | 8 | Same agent in two ways: plain Python and LangGraph | P7 |
| P9 | 9 | MCP server with authorisation | P7 database |
| P10 | 10 | Fine-tune a small model, measure the gain | Public classification set |
| P11 | 11 | Serve a model and load test it | Open-weight model, rented or free GPU |
| P12 | 12 | Deploy P5 with traces and dashboards | P5 |
| P13 | 13 | Attack and defend P7 | Your own injection tests |
| P14 | 14 | Document extraction pipeline | CORD v2 receipts (CC BY 4.0) |
| P15 | 15 | P5 on one managed cloud, compare cost | P5 |
| C | end | Capstone: agentic RAG, evaluated, secured, deployed | Your choice of domain |

Chapters 16 and 17 end with design write-ups and mock interviews, not a build.

## How the work runs
1. Per chapter: research, check old books, chapter plan, theory, practicals, project, separate review pass.
2. Stop after each chapter and ask.
3. `LLM-Engineering-Book/` and `production_llm/` are never edited without a clear yes.
4. Order: 5 (pilot), then 6, 1-4, 7-17, following the study plan.
5. Sonnet, medium effort; high only to review hard chapters.

## Additions from a job post the reader shared (26 December 2026)
| Add | Where |
|---|---|
| Databricks and PySpark for GenAI: data pipelines, MLflow, vector search, model serving (PySpark run locally if possible; Databricks marked NOT RUN) | 15 |
| Azure ML: deploy and maintain a model or app | 15 |
| AWS in full, same depth as Azure: Bedrock (models, Knowledge Bases, AgentCore, Guardrails; check current status of the older Bedrock Agents, see chapter 8), SageMaker, Lambda, ECS/EKS, S3, OpenSearch, IAM, monitoring and cost (NOT RUN without an account) | 15 |
| Short NLP and ML interview refresher | 17 |
| Flask next to FastAPI | 2 (done) |
