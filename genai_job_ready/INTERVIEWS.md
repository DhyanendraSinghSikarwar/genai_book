# Interviews and next 1-2 months (collected 2026-12-26)

## How strong is this evidence
- First-hand reports: 11, candidate-written, not verifiable. None clearly shows 5-8 years.
- Compilations and question banks: second-hand. Never read them as "asked at company X".
- Forecast section: judgement, not fact.

## First-hand reports (questions paraphrased)
"-" = not stated in the post. LC dates = post date.

| Company / role | Date | Level / years | Rounds | Sample questions | URL |
|---|---|---|---|---|---|
| Mastercard, AI Engineer (Pune) | 2026-09 | SWE-1, 1y5m | OA, DSA+LLD, GenAI deep dive, managerial, HR | Full RAG pipeline; chunking and retrieval quality; MCP host/client/server; agents, tool calling, Google ADK; design trade-offs | https://leetcode.com/discuss/post/8539984 |
| EPAM, Senior AI Engineer | 2026-04 | Senior, - | RAG+agent deep dive, hands-on+design, managerial, HR | Multi-hop, tables, Graph RAG; adaptive retrieval; recall/MRR/faithfulness; FastAPI with retries, timeouts; LangGraph reducers, LangSmith | https://leetcode.com/discuss/post/7876633 |
| Teradata, Senior AI Engineer | 2026-03 | 4.5y | DSA, system design (rejected) | House robber; grid min path; ingest sensor data with 1m/1h/1d aggregates; AWS | https://leetcode.com/discuss/post/7630634 |
| Teradata, Cloud AI Engineer | 2026-10 | 2y | DSA+infra, design, AI/RAG design, managerial (rejected) | Task scheduler; Kubernetes, CI/CD; rate limiter; RAG on internal data with access control, reranking, evaluation | https://leetcode.com/discuss/post/8559932 |
| Equinix, AI Platform Engineer | 2026-07 | - | 5 phases | What is RAG; indexing; which database; evaluators; streaming data; OOP, SOLID; reverse linked list | https://leetcode.com/discuss/post/8369426 |
| Cloudflare, SSE (Bangalore; adjacent role) | 2026-04 | 4y | HM, design x2, code review, leadership (offer declined) | Batch-summarise support tickets with a third-party LLM, plus rate limiting; debugging; how you use coding agents | https://leetcode.com/discuss/post/7901539 |
| LinkedIn, AI Engineer (ML-heavy) | 2025-12 | IC2, ~4y | Screen + 5 onsite (rejected) | Explain attention; LRU cache with AI tools; validate BST; retrieval/ranking theory; design a feed second-pass ranker | https://leetcode.com/discuss/post/7421217 |
| Accenture, LLM Ops Engineer (Bengaluru/remote) | 2025-11 | 2y | 1 technical | Python impute CSV; SQL; cloud cost; prompting; RAG in your project; model metrics | https://www.geeksforgeeks.org/interview-experiences/accenture-interview-experience-for-llm-operations-engineer-experienced/ |
| Accenture, LLM Ops Engineer (Pune) | 2025-12 | 2+y | Technical, tech+managerial (selected) | What goes in vector DB; output quality; CrewAI vs LangChain; async/parallel agents; GenAI vs agentic; MCP; routing | https://www.geeksforgeeks.org/interview-experiences/accenture-final-interview-experience-for-llm-operations-engineer-experienced-selected/ |
| ZS, LLM Engineer | 2024-12 (old) | 14 months | Resume, technical, experience | Build a RAG app; MMLU/HELM; top-k, top-p, temperature; self-attention; Bedrock; hybrid RAG | https://www.geeksforgeeks.org/interview-experiences/zs-llm-engineer-interview-experience/ |
| UKG, Software Engineer (AI/ML focus) | 2025-08 | SE-1, entry | 2 technical, behavioural, HR | Sorting, 3-sum; SQL, sharding; model serving; fine-tuning pitfalls, latency; LangChain vs LangGraph | https://www.geeksforgeeks.org/interview-experiences/my-ukg-interview-journey-software-engineer-1/ |

**Gap:** no opened report clearly shows 5-8 years; only Teradata, Cloudflare and LinkedIn are about 4-4.5 years.
**Not opened (blocked host):** jointaro.com, medium.com. Do not cite search summaries of them.

## Compilations (second-hand)

Source codes (all opened):
- F1 https://github.com/alexeygrigorev/ai-engineering-field-guide/blob/main/interview/01-interview-process.md (compilation, 2026)
- F2 .../interview/05-trends.md (compilation, 2026; newest report cited Jan 2026)
- F3 .../interview/questions/01-theory.md (compilation)
- F4 .../interview/questions/02-coding.md (compilation)
- F5 .../interview/questions/03-project-deep-dive.md (compilation)
- F6 .../interview/questions/04-ai-system-design.md (compilation)
- F7 .../interview/data/sources/discussion-threads.md (link list of Reddit/Blind/HN threads)
- J1 https://github.com/Johnnnmai/awesome-ai-engineer-interview (2 anonymised, unsourced debriefs; weak)
- L1 https://github.com/landedjobs/awesome-ai-engineer-interview (vendor guide, marked updated 2026-11)
- A1 https://github.com/amitshekhariitbhu/ai-engineering-interview-questions (question bank, undated)

## Reports as listed in compilations

All rows are second-hand (read in the compilation, original not opened).

| Company / role | Date | Level | Rounds | Sample topics | Src |
|---|---|---|---|---|---|
| Mistral, Applied AI Engineer | Jan 2026 | n/s | LLM theory, coding, project deep-dive, manager, ML system design, take-home, values | LLM theory, ML system design | F1 |
| Eightfold.ai, Agentic AI Engineer | Jan 2026 | intern/entry likely | AI-run coding (~60 min), 3-day agent take-home, DSA with manager | build an agent | F1, F2 |
| Goldman Sachs, Applied AI Engineer | Dec 2025 | n/s | technical interview | LLM system design, production deployment | F1 |
| Databricks, AI/ML Engineer | late 2025 | n/s | coding, OOP design, ML infra design, references | feature store, distributed training, serving | F1 |
| Amazon GenAI Innovation Center | undated | L6 | phone screen, SDE bar, GenAI depth, leadership throughout | cosine similarity in NumPy | F1 |
| IBM, AI Engineer (watsonx) | Jan 2025 | n/s | recruiter, technical (75 min), live coding (45 min) | quantization trade-offs | F1, F3 |
| LangChain, AI Engineer | undated | n/s | agent take-home, discussion, applied system design | agent design | F1 |
| Doctolib, Senior AI Engineer | undated | senior | recruiter, feature build, AI system design, behavioral, references | AI system design | F1 |
| Microsoft, Applied AI/ML | 2026 | intern | AI-assisted coding, coding without AI, behavioral | re-prompt when the problem changes | F1, F2 |
| Unnamed product company, GenAI Engineer | 2025 | n/s | technical interview | RAG trade-offs, evaluation beyond perplexity | F1 |
| Unnamed AI lab, Senior MLE | undated | senior | coding, ML depth, system design, research talk, behavioral (~7 weeks) | KV cache, RoPE, long context, toxicity detection | J1 |
| Unnamed startup, AI Engineer | undated | n/s | screen, 4h RAG take-home, review, system design, founder (~3 weeks) | precision@5, chunking, hybrid retrieval | J1 |

Format trends (F2, a 2026 snapshot, figures not checked): about 70% of senior interviews had no coding question; project
defence is common; AI-tool rules differ by company (banned, allowed, required); AI-run first rounds exist; seniority is
judged by judgment, including when not to use an LLM. One rejection reported for not knowing LangChain/LangGraph.

## Questions by theme (paraphrased)

- **LLM basics:** temperature and top-p (F3); context limits and long documents (F3); KV cache; MoE; tokenizer types; self-attention (F3).
- **RAG:** explain the whole pipeline; keyword vs vector search; huge PDFs with citations; debug failure points; semantic caching; scale to 10M+ articles (F3).
- **Agents:** what makes a system agentic; tool failures, retries, idempotency, sandboxing; detect loops; when an agent is wrong; tool-use security (F3).
- **Evals and monitoring:** evaluate a chatbot; evaluate RAG; confident wrong answers; test a new model before rollout; hallucination rate in production (F3).
- **Cost and latency:** cut token cost; route to smaller models; budget RAG over 300k legal contracts; why time-to-first-token matters (F3).
- **Safety:** prompt injection and jailbreaks; PII in prompts and logs (F3).
- **Fine-tuning:** prompt vs RAG vs fine-tune; LoRA/PEFT; quantization (F3).
- **Scenarios:** agent deleted a production database; p99 latency doubled after deploy; auditor asks about an old decision and there are no logs (A1).
- **Subtle checks:** why temperature=0 output can still fail JSON parsing; why a mid-prompt document is ignored; silent agent quality regression (L1).
- **System design:** document Q&A; ChatGPT-like chat; cross-chat memory; code copilot; live web-search answer engine; hospital voice assistant;
  10k monthly document uploads; 1M queries/day cost plan; model deployment platform (F6).
- **Coding:** LRU cache; in-memory SQL-like database; key-value store; web crawler; logistic regression in NumPy; debug embedding code (F4); cosine similarity (F1).
- **Project deep-dive:** business problem and your role; why this approach; what broke; is there a real eval harness; drift monitoring; what you would redo (F5).

## Next 1 to 2 months (forecast, Jan-Feb 2027)

These are my judgments from the dated source; none is a promise.

| Rising topic | Dated source (opened) | Why it matters for jobs |
|---|---|---|
| Migrating MCP servers to the stateless 2026-07-28 spec | [MCP changelog](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/changelog.mdx), 2026-07-28 | Breaking change; good "how would you migrate" question |
| Agent identity and enterprise auth; long-running tasks; progressive tool discovery | [MCP roadmap](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/development/roadmap.mdx), updated 2026-11-16 | Security-minded agent design |
| Tool search (load only the needed tools) | [LangChain releases](https://github.com/langchain-ai/langchain/releases); tool search itself seen only in a search result, verify | Context and cost control with many tools |
| "Decisions" classifiers for routing, gating, grading | [ADK releases](https://github.com/google/adk-python/releases) v2.14-2.17, Nov-Dec 2026; [SGLang](https://github.com/sgl-project/sglang/releases) v0.5.21, 2 Oct | Cheap guardrail, router and judge design |
| Agent-to-agent calls inside mainstream SDKs | [OpenAI Agents SDK](https://github.com/openai/openai-agents-python/releases) 0.28-0.29, 18-21 Dec | A2A moves from theory to code |
| OpenAI Agents SDK 1.0 (new harness, alpha now) | same page, 1.0.0-alpha.3 to .7, 2-14 Dec | Harness design: sandbox, approvals, compaction, turn limits |
| Agent security: excessive agency, hidden context exposure | [OWASP repo](https://github.com/OWASP/www-project-top-10-for-large-language-model-applications), LLM Top 10 2026, 4 Aug 2026 | Common safety-round material |
| Long-run agent state and transcripts, human approval, guardrails | [LangGraph releases](https://github.com/langchain-ai/langgraph/releases), 1.3.x, Dec | Production agent follow-ups |
| Disaggregated prefill/decode, KV transfer, engine snapshots | [SGLang roadmap issues](https://github.com/sgl-project/sglang/issues?q=is%3Aissue+roadmap), 4-22 Dec | Serving and LLMOps roles |
| Live engine reconfiguration, Rust frontend, LoRA in RL post-training | [vLLM roadmap issues](https://github.com/vllm-project/vllm/issues?q=is%3Aissue+roadmap+sort%3Acreated-desc), Nov-Dec 2026 | Infra-leaning GenAI roles |
| Agent evals with repeated runs (pass@k, pass^k), tool-argument matching | [ADK releases](https://github.com/google/adk-python/releases), v2.14-2.15, Nov 2026 | "How do you test a non-deterministic agent" |

## Recent changes to reflect

GitHub release pages show day and month only; year 2026 is assumed except where a full date is shown.

| Area | Change | Official link |
|---|---|---|
| MCP 2026-07-28 | No sessions or initialize handshake; `server/discover`; multi round-trip requests; Tasks now an extension; Roots, Sampling, Logging, HTTP+SSE, Dynamic Client Registration deprecated | MCP changelog above |
| A2A | v1.0.0 on 12 Mar 2026 (breaking; OAuth implicit and password flows removed); v1.0.1 on 28 May 2026 | https://github.com/a2aproject/A2A/releases |
| LangChain | 1.7.x: v3 event streaming hooks deprecated; PIIMiddleware fixes (1.7.1, 21 Dec) | https://github.com/langchain-ai/langchain/releases |
| LangGraph | 1.3.6 (22 Dec); Python 3.10 dropped; `step_timeout` and v3 event streaming deprecated; TranscriptChannel | https://github.com/langchain-ai/langgraph/releases |
| LlamaIndex | 0.14.26 (2026-11-13) raises minimum Python (breaking); 0.14.24 moved MCP tools to mcp 2.x | https://github.com/run-llama/llama_index/releases |
| vLLM | 0.34.0: Model Runner V1 removed; 0.35.0 (8 Dec): `lm-format-enforcer` and Mamba1 removed, security fixes; 0.36.0 (25 Dec): `/v1/messages` in Rust frontend (check PyPI: a search result said wheel not yet there) | https://github.com/vllm-project/vllm/releases |
| SGLang | 1.0.0 (4 Dec): bad settings now fail, admin routes need a key, new router; 1.0.1 (22 Dec) | https://github.com/sgl-project/sglang/releases |
| Claude models and API | `claude-opus-5-6`, `claude-sonnet-5-6` (SDK 2.24.0, 21 Dec); many old beta headers removed (2.23.0); new `schema_enforcement_failed` stop reason | https://github.com/anthropics/anthropic-sdk-python/releases |
| OpenAI API | openai-python 3.x; Responses API gets audio tool results, `gpt-6.3-astra-law`, agent sessions; model names GPT-6.3 Astra and 6.1 Sol also in langchain-openai 1.8.11 | https://github.com/openai/openai-python/releases |
| Gemini SDK | python-genai 3.x; Interactions API actively growing | https://github.com/googleapis/python-genai/releases |
| Google ADK | 2.x line; telemetry defaults to OTel GenAI v2 (2.13.0); Visual Builder removed (2.15.0); A2A stable (2.14.0) | https://github.com/google/adk-python/releases |
| Claude Agent SDK | 0.2.205 (24 Dec); still 0.x; notes not on list page | https://github.com/anthropics/claude-agent-sdk-python/releases |
| OWASP | LLM Top 10 2026: 01 Prompt injection, 02 Sensitive info, 03 Excessive agency, 04 Supply chain, 05 Poisoning, 06 Unbounded consumption, 07 Misinformation, 08 Hidden context exposure, 09 Vector/embedding, 10 Improper output | https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/tree/main/2026/final |
