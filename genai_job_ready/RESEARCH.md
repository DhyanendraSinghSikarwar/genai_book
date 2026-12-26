# Research notes (26 December 2026)

A first pass, for planning. Small sample: 7 job posts read in full. Each chapter adds more before it is written. Counts show direction, not market statistics. Some posts are closed or months old.

## Job posts read
| Code | Role | Place | Years | Link |
|---|---|---|---|---|
| C | Senior GenAI Engineer, Citi (posted Jul 2026) | Chennai | 4-5+ | https://jobs.citi.com/job/chennai/senior-generative-ai-engineer-python-and-agentic-ai/287/97479251664 |
| I | Senior GenAI Engineer, CommerceIQ (closed) | Bengaluru | 4-6 | https://www.foundit.in/job/senior-generative-ai-engineer-commerceiq-bengaluru-bangalore-36358601 |
| S | AI/GenAI Engineer, Synechron (closed 1 Dec 2026) | Bengaluru | 6+ | https://jobalert.world/jobs/ai-generative-ai-engineer-python-llms-rag-ai-agents-azure-openai-aws-bedrock-at-synechron-bangalore-ka-j9654 |
| L | GenAI Engineer, GlobalLogic | Gurgaon | 3-5 | https://globallogic.com/careers/generative-ai-engineer-3-to-5-years-of-experience-irc291539 |
| G | AI Engineer, Data and Evals, Glean | USA | 5+ | https://job-boards.greenhouse.io/gleanwork/jobs/4746908005 |
| B | Senior AI Engineer, RAG, BrightAI | USA | 5+ | https://job-boards.greenhouse.io/brightai/jobs/5616545004 |
| F | Agentic AI Engineer, Fervo Energy | USA | 2+ | https://job-boards.greenhouse.io/fervoenergy/jobs/4528771009 |

## Skills asked
| Skill | Posts (of 7) | Codes |
|---|---|---|
| Python | 7 | all |
| Agents | 6 | C G I S L F |
| RAG | 5 | G B S L F |
| LangChain / LangGraph | 5 | C B I S F |
| APIs and backend | 5 | C G I S F |
| MLOps and CI/CD | 5 | C G I S F |
| Evaluation | 4 | C G B I |
| Cloud (AWS, Azure, GCP) | 4 | C I S F |
| PyTorch / Hugging Face | 4 | C B I S |
| Docker / Kubernetes | 3 | I S F |
| Vector databases | 3 | B S F |
| Observability and tracing | 3 | C G F |
| Fine-tuning | 2 | C B |
| MCP | 2 | S F |
| SQL | 2 | G S |

## Interview evidence
- Mastercard, AI Engineer (junior level): DSA, projects, about 30 minutes on RAG and MCP, fine-tuning, low and high level design. https://leetcode.com/discuss/post/8539984/mastercard-ai-engineer-interview-experie-u5ak/
- Reported RAG questions: design, permissions, hybrid search, reranking, freshness, hallucination, latency and cost, evaluation. https://aiengineeringinsider.substack.com/p/50-rag-interview-questions-reported
- Round-by-round guide: coding (retry, chunking, top-k, rate limiter), ML basics, LLM depth, system design, project deep dive. https://aiengineerinsights.com/blog/ai-engineer-interview-questions/
- Applied AI guide: retrieval, evaluation, agents, cost and latency; says classic ML theory is mostly dropped. The guide above still lists it, so keep a short revision. https://www.techinterview.org/post/3233476824/ai-engineer-interview-rag-agents-evals/

## Recent changes the book must reflect
- MCP specification 2026-07-28: protocol is stateless, handshake and sessions removed; Roots, Sampling and Logging deprecated. https://modelcontextprotocol.io/specification/2026-07-28/changelog
- LangChain v1: `create_react_agent` is replaced by `langchain.agents.create_agent`; old retrievers moved to `langchain-classic`. https://docs.langchain.com/oss/python/migrate/langchain-v1
- Agent stack layers (June 2026): models, protocols, memory, frameworks, evaluation, guardrails. https://www.oreilly.com/radar/the-ai-agents-stack-2026-edition/

## Watch list, next 1 to 2 months (forecast, not fact)
Agent harness and context engineering, the new MCP specification, agent evaluation, agent security.

## Gaps in the two existing books (text search, so verify per chapter)
No mention found: agent-to-agent protocol, ColBERT / late interaction, late chunking, RAPTOR, adaptive RAG, agent skills, Google ADK, DSPy, reinforcement fine-tuning, DoRA, SGLang, computer use.
Outdated: some LangChain and LangGraph code (see above).

## Not yet covered
Company-wise interview reports for senior roles. Salary data. Two interview pages and several job posts would not load.
