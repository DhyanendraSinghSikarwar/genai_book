# Chapter 16: GenAI system design

Checked on 27 December 2026. Code: [code/](code/). Project: [project_P16.md](project_P16.md). Voice version: [spoken.md](spoken.md).

**Read this first.** The designs are practice answers, not measured systems. Every workload number is an **example assumption**. Prices and rate limits are list values read on 27 December 2026; a few are marked **search only**. All arithmetic in the tables was produced by [code/designs.py](code/designs.py); a test fails if a table and the code differ. Latency figures are budgets you must confirm by load testing.

## 0. Chapter plan

- **You will be able to:** run a 45-minute design round with one method, size and price a system on a whiteboard, and defend your choices when pushed.
- **Order:** problem, method, running the round, 12 worked designs, shared production concerns, code, failures, questions, revision.
- **Time:** 2 days to learn the method, then one design a day: cover the answer, design it yourself, compare.
- **Assumes:** chapters [5](../05_rag/chapter.md) (RAG), [6](../06_evaluation/chapter.md) (evaluation), [7](../07_agents/chapter.md) (agents), [11](../11_serving_cost/chapter.md) (cost and latency), [12](../12_llmops/chapter.md) (operations), [13](../13_security/chapter.md) (security). This chapter links to them and does not repeat them.

## 1. The business problem

The interviewer says: "Design a system that answers employees' questions from company documents." Nothing else.

| Weak answer | Strong answer |
|---|---|
| "I'd use RAG with a vector database and an LLM." | "First: who asks, what may they see, and what does a wrong answer cost?" |
| Lists tools | States assumptions, then sizes the system |
| "We'll evaluate it" | "300 labelled questions; recall@5, faithfulness, zero leaks; gate releases on them" |
| No numbers | "About 40,000 questions a day, 4 a second at peak, roughly USD 12,000 a month on one model, less with routing" |
| Happy path only | "If the model is down we show search results with links" |

The same happens at work: a design review asks what it costs, what breaks and how you roll it back.

## 2. Theory

### 2.1 What the round tests

| Signal | What shows it |
|---|---|
| Product sense | You ask about users, errors and scale before drawing |
| Judgement | You say when **not** to use an LLM or an agent |
| Engineering | Data flow, permissions, failures, rollout |
| ML rigour | Metrics, a golden set, a baseline, error analysis |
| Numbers | Capacity, cost, latency with stated assumptions |

### 2.2 The method

```mermaid
flowchart LR
  R[1 Requirements] --> D[2 Data] --> M[3 Metrics and evaluation] --> C[4 Capacity and cost]
  C --> A[5 Architecture: model, retrieval, agents] --> G[6 Guardrails] --> L[7 Latency and failures] --> O[8 Rollout and monitoring]
  M -. "changes the design" .-> A
  C -. "too expensive: change the design" .-> A
```

### 2.3 Words you need

| Term | Meaning |
|---|---|
| Functional requirement | What the system does |
| Non-functional requirement | How well: speed, cost, availability, security |
| QPS, RPS | Queries or requests per second |
| p95 latency | 95 of 100 requests are at least this fast |
| TTFT | Time to first token |
| ITPM, OTPM | Input and output tokens per minute, the usual provider limits |
| SLO | A target you commit to |
| Golden set | Reviewed test cases ([chapter 6](../06_evaluation/chapter.md)) |
| Guardrail | A check around the model that can block or change input or output |
| Human in the loop | A person approves or reviews part of the work |
| Shadow release | The new version runs on real traffic; users do not see its output |
| Canary | A small share of users gets the new version first |
| Idempotent | Doing it twice has the same effect as once |
| Fallback | What you do when a part fails |

### 2.4 The steps, with what to ask

| Step | Say or ask | Output |
|---|---|---|
| Requirements | Who uses it? Read-only or takes actions? What does a wrong answer cost? Languages, region? | 3 functional, 3 non-functional, and what is out of scope |
| Data | Sources, size, format, freshness, permissions, PII (personal data), who owns it | Ingest path and access rule |
| Success metrics | One business metric, one quality metric, guardrail metrics (must not get worse) | "Resolution rate; faithfulness; zero leaks" |
| Offline evaluation | Golden set, who labels, component and end-to-end scores, a simple baseline | Release gate |
| Online evaluation | A/B or canary, sampled judging, user feedback, incidents | How you learn after launch |
| Capacity and cost | Requests, peak, tokens, storage; cost per request and per month | A table (2.5) |
| Architecture | Online path and offline path, drawn separately | Diagram |
| Model choice | Smallest model that passes the evaluation; route hard cases up | Table (2.6) |
| Retrieval | Needed at all? Keyword, vector, hybrid, rerank, filters | Store and query path |
| Agents | Fixed workflow first; an agent only if steps cannot be known ahead | Tools, limits, approvals |
| Guardrails | Input, retrieval, tool, output; permissions in code, never in the prompt | Threat list ([chapter 13](../13_security/chapter.md)) |
| Latency budget | Split the target across stages | Budget table |
| Failure modes | For each box: slow, down, wrong | Fallbacks |
| Rollout | Offline gate, shadow, canary, full; a rollback trigger with a number | Plan |
| Monitoring | Quality, cost, latency, safety, drift ([chapter 12](../12_llmops/chapter.md)) | Alerts and an owner |

### 2.5 The six sums

1. **Peak rate** = requests a day / 86,400 × peak factor.
2. **In flight** = arrival rate × average latency (Little's law).
3. **Tokens a minute** = peak rate × 60 × tokens. Compare with your provider limits.
4. **Cost** = tokens × price, per request, per month, per successful task. Compare the month with your provider's spend cap.
5. **Storage** = items × dimensions × 4 bytes for float32 vectors.
6. **Availability** = multiply parts in series; for independent alternatives, 1 − product of their failure chances.

<!-- calc:framework -->
| Example assumption | Value |
|---|---|
| Daily active users | 50,000 |
| Requests per user per day | 20 |
| Peak rate over the daily average | 3 |
| Average seconds per request | 5 |
| Input tokens per request | 3,000 |
| Output tokens per request | 400 |
| Availability of your own service | 99.9% |
| Availability of one model route | 99.5% |
| Expected pass rate of your evaluation | 90.0% |

| Step | Arithmetic | Result |
|---|---|---|
| Requests a day | `50,000 × 20` | 1,000,000 |
| Average requests a second | `1,000,000 ÷ 86400` | 11.57 |
| Peak requests a second | `11.57 × 3` | 34.72 |
| Requests in flight at peak (Little's law) | `34.72 × 5` | 173.61 |
| Peak input tokens a minute | `34.72 × 60 × 3,000` | 6,250,000 |
| Peak output tokens a minute | `34.72 × 60 × 400` | 833,333 |
| Sonnet 5.6 tier by rate limits | `tier_needed(34.72 × 60, 6,250,000, 833,333.33)` | Scale |
| Sonnet 5.6 cost per request | `llm_usd('claude-sonnet-5-6', 3,000, 400)` | USD 0.0100 |
| Cost per 30-day month | `0.01 × 1,000,000 × 30` | USD 300,000 |
| Tier once the monthly spend cap counts | `tier_needed(34.72 × 60, 6,250,000, 833,333.33, 300,000)` | Custom |
| Availability, one route | `0.999 × 0.995` | 99.401% |
| Availability, two independent routes | `0.999 × (1 - (1 - 0.995) × (1 - 0.995))` | 99.898% |
| 95% margin with 100 cases | `margin(0.9, 100)` | 5.9% |
| 95% margin with 400 cases | `margin(0.9, 400)` | 2.9% |
<!-- /calc -->

Read the table this way:

- One million requests a day is only about 12 a second on average. The token limits matter more than the request count.
- By rate limits the Scale tier is enough. But USD 300,000 a month is above the Scale tier's monthly spend cap of USD 200,000, so this load needs Custom limits agreed with the provider. Check both before launch, not after the first 429 error.
- On the Claude API, tokens **read from cache do not count** toward input tokens a minute for these models. Output tokens always count.
- With 100 test cases, a 90% score has a margin of about 6 points. You cannot prove a 2-point gain with it.
- Two routes help only if their failures are independent. Two models in one region of one vendor are not.

### 2.6 Choosing the building blocks

**Model** (prices per million input and output tokens):

| Model | Price | Start here for |
|---|---|---|
| `claude-haiku-5-5` | USD 0.10 / 0.50 (prompts up to 100k tokens) | Classify, route, extract, judge at volume |
| `claude-sonnet-5-6` | USD 2 / 10 | Main answering and agent work |
| `claude-opus-5-6` | USD 4 / 20 | Planning, hard reasoning, long agent tasks |
| Small open-weight model | GPU cost ([chapter 11](../11_serving_cost/chapter.md)) | Data must stay inside, very high steady volume, fine-tuned narrow task |
| No LLM | Code or classic ML | Exact rules, ranking at scale, arithmetic |

The Claude API IDs above reject `temperature`. Control depth with `output_config={"effort": ...}`; thinking tokens are billed as output. Thinking is on by default. On Haiku 5.5 you can turn it off (`thinking={"type": "disabled"}`) when every millisecond counts; on Opus and Sonnet 5.6 you cannot.

**How much autonomy** (stop at the first rung that passes):

| Rung | Use when |
|---|---|
| 1. One call | All information fits in one prompt |
| 2. Retrieval then one call | Knowledge is large or changes |
| 3. Fixed workflow | Steps are known |
| 4. One agent with tools | The next step depends on what was found |
| 5. Several agents | Independent sub-tasks that each need their own context |

**Retrieval:** structured data → SQL or an API. Small stable text → put it in the prompt and cache it. Large text → hybrid search plus reranking ([chapter 4](../04_embeddings_search/chapter.md)). Relationship questions → graph ([chapter 5](../05_rag/chapter.md)).

### 2.7 Latency budget

| Target type | Typical shape of the budget (examples) |
|---|---|
| Inline completion (under about 0.6 s) | Small model, short output, cached prefix, no retrieval call to another region |
| Chat (first token under 2 s) | Retrieve, rerank, stream |
| Voice (reply about 1 s) | Stream every stage; do not wait for one to finish |
| Background (minutes) | Queue, batch, status page |

Ways to cut: stream, run independent steps in parallel, smaller model, shorter output, cache, fewer agent steps, keep components in one region.

### 2.8 Failure, rollout, monitoring: the default answer

| Failure | Default fallback |
|---|---|
| Model 429 or 5xx | Backoff with jitter, then a second route, then a degraded answer ([chapter 2](../02_apis_backend/chapter.md)). A spend-cap 429 will not clear by retrying |
| Permission or safety check down | Fail closed: refuse or hold. Never skip the check |
| Retrieval down | Say so; never answer from memory as if grounded |
| Bad output format | Schema check, one repair, then human queue |
| Wrong action | Approval, idempotency key, audit log, undo |
| Quality drop after a change | Pinned versions; switch back by config |

**Rollout:** offline gate → shadow → canary (1–5%) → ramp. Write the rollback rule before launch, for example "faithfulness on sampled traffic under 0.9 for one hour, or any permission leak". Model, prompt, index and tool versions all go through it.

## 3. How to run the round, step by step

| Minutes (of 45) | Do |
|---|---|
| 0–7 | Clarifying questions; write requirements and out of scope |
| 7–12 | Data and success metrics |
| 12–17 | Numbers |
| 17–30 | Diagram: online path, offline path; walk one request through |
| 30–38 | One deep dive the interviewer picks |
| 38–45 | Failures, rollout, monitoring, "what I would do next" |

Habits that score:

- Say "I will assume X; correct me." Then continue.
- Start with the simplest version that could work and add parts when a requirement forces them.
- Name the trade-off with each choice: "Reranking adds about 200 ms and improves precision; I would measure both."
- When you do not know a number, say how you would get it.

## 4. Variations: twelve worked designs

| # | Design | Main lesson |
|---|---|---|
| 4.1 | Document Q&A with access control | Permissions inside retrieval |
| 4.2 | Support agent with actions | Safe actions |
| 4.3 | Code assistant | Two products with two latency and cost profiles |
| 4.4 | Document extraction | Cascades and human review cost |
| 4.5 | Text-to-SQL | The database is the security boundary |
| 4.6 | Meeting summaries | Find the real cost driver |
| 4.7 | Voice agent | Latency budget |
| 4.8 | LLM gateway | Quotas and availability |
| 4.9 | Content moderation | Base rates |
| 4.10 | Search and recommendation | Keep the LLM off the hot path |
| 4.11 | Deep research agents | Token growth and budgets |
| 4.12 | Evaluation platform | Statistics and cost of testing |

Each table of numbers starts with example assumptions. Change one and re-run `python report.py`.

### Tools in this chapter

The tools are taught in earlier chapters; here is when a design picks them. Examples in other folders carry their own run or NOT RUN notes.

| Tool | Choose it when | Design | Example |
|---|---|---|---|
| `estimator.py` | Sizing and pricing on a whiteboard | all | [code/](code/) (run) |
| Postgres + pgvector | Up to millions of chunks, row security, joins | 4.1, 4.5 | [chapter 4](../04_embeddings_search/code/ex06_pgvector.py) |
| Vector or search engine (Qdrant, OpenSearch) | Larger scale, heavy filters, keyword search | 4.1, 4.10 | [chapter 4](../04_embeddings_search/code/ex09_vector_dbs.py) |
| LangGraph | State, checkpoints, approval pauses | 4.2, 4.11 | [chapter 8](../08_frameworks/code/ex02_langgraph_agent.py) |
| MCP server | One tool integration shared by many agents | 4.2, 4.3 | [chapter 9](../09_mcp_protocols/code/server.py) |
| Temporal | Long jobs that must survive restarts | 4.4, 4.11 | [chapter 2](../02_apis_backend/code/tool_temporal.py) |
| Kafka or a queue | Absorb bursts, retry offline work | 4.4, 4.6, 4.9 | [chapter 2](../02_apis_backend/code/tool_kafka.py) |
| Redis | Shared rate limits, caches, sessions | 4.3, 4.8 | [chapter 2](../02_apis_backend/code/tool_redis.py) |
| LiteLLM or your own gateway | One API, keys, quotas, fallback | 4.8 | [chapter 11](../11_serving_cost/code/gateway.py) (routing, cache and fallback only; no auth or quotas) |
| vLLM | Serving an open model yourself | 4.3, 4.9 | [chapter 11](../11_serving_cost/chapter.md) (NOT RUN, no GPU) |
| Voice pipeline parts | STT, turn detection, TTS | 4.7 | [chapter 14](../14_multimodal/code/ex07_voice_agent.py) |
| Langfuse, OpenTelemetry | Traces and cost per request | all | [chapter 12](../12_llmops/code/ex_langfuse.py) |
| Managed cloud services | Speed to launch, existing contracts | all | [chapter 15](../15_cloud/chapter.md) (cloud code NOT RUN) |

### 4.1 Enterprise document Q&A with access control

**Ask:** Which sources and formats? How are permissions defined, and how fast must a removal apply? Is a wrong answer annoying or dangerous? Citations required? Languages? Where may data be processed?

**Assume:** read-only; 2 million documents; group permissions from the company login; changes searchable within 15 minutes; first token under 2 s.

<!-- calc:d01 -->
| Example assumption | Value |
|---|---|
| Employees | 20,000 |
| Share active on a working day | 40.0% |
| Questions per active user per day | 5 |
| Working days a month | 22 |
| Documents | 2,000,000 |
| Chunks per document | 8 |
| Tokens per chunk | 500 |
| Embedding dimensions (shortened) | 1,024 |
| Cached instruction tokens | 2,000 |
| Retrieved text and question tokens | 4,000 |
| Output tokens (includes thinking) | 500 |
| Prefix cache hit rate | 90.0% |
| Share of questions Haiku passes on evaluation | 60.0% |
| Share of chunks one user may read | 2.0% |
| HNSW ef_search (pgvector default) | 40 |

| Step | Arithmetic | Result |
|---|---|---|
| Questions a day | `20,000 × 0.4 × 5` | 40,000 |
| Peak a second (8-hour day, 3x) | `40,000 ÷ (8 × 3600) × 3` | 4.167 |
| Chunks | `2,000,000 × 8` | 16,000,000 |
| Raw float32 vectors, GB | `16,000,000 × 1,024 × 4 ÷ 1e9` | 65.54 |
| int8 vectors, GB | `16,000,000 × 1,024 ÷ 1e9` | 16.38 |
| Embed the corpus once (list price) | `16,000,000 × 500 ÷ 1e6 × 0.13` | USD 1,040 |
| Sonnet 5.6 per question | `prefix_usd('claude-sonnet-5-6', 2,000, 4,000, 500, 0.9)` | USD 0.0137 |
| Haiku 5.5 per question | `prefix_usd('claude-haiku-5-5', 2,000, 4,000, 500, 0.9)` | USD 0.000693 |
| Month, all Sonnet | `0.01368 × 40,000 × 22` | USD 12,038 |
| Month, routed | `(0.6 × 0.000693 + (1 - 0.6) × 0.01368) × 40,000 × 22` | USD 5,181 |
| Peak input tokens a minute that count to limits | `4.167 × 60 × (4,000 + (1 - 0.9) × 2,000)` | 1,050,000 |
| Tier if all Sonnet (limits and spend cap) | `tier_needed(4.167 × 60, 1,050,000, 4.167 × 60 × 500, 12,038.40)` | Scale |
| Rows left if the filter runs after an HNSW walk | `40 × 0.02` | 0.8 |
| Time to first token, ms: auth, embed, search, rerank, model | `30 + 50 + 80 + 200 + 800` | 1,160 |
| Full answer, s (60 tokens a second) | `1,160 ÷ 1000 + 500 ÷ 60` | 9.5 |
<!-- /calc -->

The latency figures are typical values, not p95; load test them. The model figure assumes low effort, because thinking delays the first visible word. The routed cost leaves out the router's own call and its mistakes.

```mermaid
flowchart TB
  SRC[Drive, wiki, tickets] --> Q[Change queue] --> ING[Parse, chunk, embed, copy ACL] --> IDX[(Hybrid index + ACL + version)]
  U[User] --> API[API: login, rate limit] --> RET[Retrieve with group filter] --> IDX
  RET --> RR[Rerank] --> RT{Router} --> LLM[Haiku or Sonnet] --> OUT[Stream answer + citations]
  API --> T[(Traces, feedback, audit)]
```

**Success:** business: time saved, "found it" feedback. Offline: recall@5, faithfulness, correct refusal, **zero** permission leaks on a probe set. Online: sampled judging, thumbs, repeat questions.

| Choice | Alternative | Why this |
|---|---|---|
| Filter inside the search | Filter after | After-filtering leaks or returns too little |
| One index, ACL fields | Index per department | Simpler; use separate indexes for tenants who must be isolated |
| Route easy questions to Haiku | One model | Cuts the bill by more than half here, **only if** Haiku passes evaluation for that class and the router picks that class well |
| A search engine with filtered hybrid search (OpenSearch, Qdrant) | Postgres + pgvector | Keyword search and filters over 16 million chunks; pgvector is a good start at a few million |
| Check the user's permission again on the final chunks, at the source | Trust the copied ACL | The copy can be minutes old or stuck. If the check fails, drop the chunk |
| Incremental ingest | Nightly rebuild | Freshness and deletions |

**What breaks**

- The HNSW trap in the table: with a filter applied after the graph walk, a user who sees 2% of chunks gets on average fewer than one row. Use iterative scans (on by default only from pgvector 1.0.0), partitions or exact search for narrow groups ([chapter 4](../04_embeddings_search/chapter.md)).
- A permission is removed but the chunk, cache entry or summary still carries the old one. Cache keys must include the permission set. Alarm on the lag of permission sync; a document whose permissions cannot be read is not indexed.
- Scanned PDFs and tables parse badly; answers look like a model problem.
- A document contains instructions (prompt injection). Treat retrieved text as data, give this assistant no action tools, and do not load images or follow links that an answer contains: a link can carry data out ([chapter 13](../13_security/chapter.md)).
- Old and new policy both retrieved. Store effective dates and "superseded by".

**Follow-ups**

- *"10 times more documents?"* Raw vectors grow to ten times the figure above. Use int8 or binary with rescoring, shard by tenant or department, and re-measure recall.
- *"A user says the answer is wrong."* Open the trace: was the right chunk retrieved? If not, fix parsing, chunking or search; if yes, fix the prompt or model. Add the case to the golden set.
- *"Why not put all documents in a 1M-token context?"* They do not fit, it costs more per question, and permissions would depend on the prompt.
- *"Who sees our documents?"* The embedding vendor and the model vendor here. Both need approval and the right region, or you host the embedder yourself.

### 4.2 Customer support agent with actions

**Ask:** Which channels? Which actions (look up order, refund, change address)? Which need approval? How do we know a ticket is resolved? What happens at hand-off?

**Assume:** chat only; signed-in customers; order, refund and address tools; refunds above a limit need a person; address changes need a one-time code.

<!-- calc:d02 -->
| Example assumption | Value |
|---|---|
| Conversations a day | 8,000 |
| Model calls per conversation | 6 |
| Tokens of instructions, tools and first message | 3,000 |
| Tokens added per call | 600 |
| Output tokens per call | 250 |
| Share resolved without a human | 60.0% |
| Human cost per ticket | USD 4.00 |
| Chance each tool step is right | 97.0% |
| Share of conversations with a refund | 10.0% |
| Wrong refunds among those, without approval | 0.5% |
| Average wrong refund | USD 40.00 |

| Step | Arithmetic | Result |
|---|---|---|
| Input tokens per conversation | `agent_tokens(3,000, 600, 6)` | 27,000 |
| Cost per conversation, no caching | `agent_usd('claude-sonnet-5-6', 3,000, 600, 250, 6, False)` | USD 0.0690 |
| Cost per conversation, history cached | `agent_usd('claude-sonnet-5-6', 3,000, 600, 250, 6)` | USD 0.0321 |
| Model cost a month | `0.0321 × 8,000 × 30` | USD 7,704 |
| Model cost per resolved conversation | `0.0321 ÷ 0.6` | USD 0.0535 |
| Human cost avoided a month | `8,000 × 30 × 0.6 × 4` | USD 576,000 |
| Chance all steps are right | `0.97 ** 6` | 83.3% |
| Wrong refunds a month | `8,000 × 30 × 0.1 × 0.005 × 40` | USD 4,800 |
<!-- /calc -->

```mermaid
flowchart TB
  C[Customer] --> AUTH[Session: verified identity] --> ORCH[Agent loop, max steps]
  ORCH <--> LLM[Model]
  ORCH --> KB[(Help articles)]
  ORCH --> POL{Policy check in code}
  POL -- allowed --> TOOLS[Orders, refunds, address APIs]
  POL -- needs approval --> HUM[Human queue]
  HUM -- approved --> TOOLS
  POL -- denied --> ORCH
  ORCH --> ESC[Hand-off with summary]
  TOOLS --> AUD[(Audit log)]
```

**Success:** resolution without re-contact within 7 days (not "deflection" alone), customer rating, wrong-action rate (guardrail metric). Offline: scripted conversations with a fake backend, checking tool choice and arguments, several runs each ([chapter 6](../06_evaluation/chapter.md)).

| Choice | Alternative | Why this |
|---|---|---|
| Customer ID from the session | Model passes the ID | The model can be talked into another ID |
| Tool checks that the order belongs to that customer | Trust the order ID the model sends | Otherwise one customer can read or refund another's order |
| Refund rules in code | Rules in the prompt | A prompt is not a control |
| One agent, few tools | Multi-agent | Less token cost, easier to debug |
| Idempotency key built by code from ticket, order, item and action; the tool also checks what was already refunded | Key invented by the model, or none | A retry gets the same key, and a second ticket cannot refund twice |

This agent reads untrusted text, sees private data and can act: the dangerous combination of [chapter 13](../13_security/chapter.md). Letting small refunds through without a person is an accepted risk, so cap them per account and per day, and fail closed if the policy check or the limit counter is down.

**What breaks**

- Errors compound across steps (see "all steps right"). Verify important results and keep tasks short.
- A tool times out after doing the action; the agent retries. Send the same key and read the status first.
- A person approves one amount and another is executed. Store the exact arguments with the approval and check eligibility again when it runs.
- The agent says "done" when the tool failed. Build the final confirmation from the tool result.
- Loops. Cap steps, tokens and money per conversation.

**Rollout:** shadow (agent drafts, staff send) → one intent such as order status → actions with approval → raise limits as measured error stays low.

**Follow-ups**

- *"Is it worth it?"* Model cost is small against avoided handling cost in this example, but add build, review staff, escalations and the cost of wrong actions, and measure the resolution rate.
- *"Stop a customer from jailbreaking a refund."* The refund tool checks eligibility itself and caps amounts per account and per day.
- *"Which framework?"* Plain loop or LangGraph if you need pause, approval and resume ([chapter 8](../08_frameworks/chapter.md)).

### 4.3 Code assistant

**Ask:** Inline completion, chat, or agent that edits and runs code? Which IDEs and languages? May code leave the company? Repository size?

**Assume:** completion and agent; 1,000 developers; code may go to a vendor under contract; each developer sees only the repositories they may read.

<!-- calc:d03 -->
| Example assumption | Value |
|---|---|
| Developers | 1,000 |
| Working days | 22 |
| Inline completions per developer per day | 150 |
| Completion: cached context tokens | 1,500 |
| Completion: fresh tokens | 500 |
| Completion: output tokens | 40 |
| Cache hit rate | 80.0% |
| Agent tasks per developer per day | 15 |
| Model calls per task | 20 |
| Task: starting context tokens | 8,000 |
| Task: tokens added per call | 2,000 |
| Task: output tokens per call | 700 |

| Step | Arithmetic | Result |
|---|---|---|
| One completion (Haiku 5.5) | `prefix_usd('claude-haiku-5-5', 1,500, 500, 40, 0.8)` | USD 0.000120 |
| Completions per developer per month | `0.0001195 × 150 × 22` | USD 0.3943 |
| Input tokens per agent task | `agent_tokens(8,000, 2,000, 20)` | 540,000 |
| One agent task (Sonnet 5.6, cached) | `agent_usd('claude-sonnet-5-6', 8,000, 2,000, 700, 20)` | USD 0.3044 |
| Agent tasks per developer per month | `0.3044 × 15 × 22` | USD 100.45 |
| All developers, month | `(0.39435 + 100.45) × 1,000` | USD 100,846 |
| Peak completions a second | `1,000 × 150 ÷ (8 × 3600) × 3` | 15.62 |
| Completion ms: network, context, first token, 40 tokens at 200 a second | `60 + 40 + 250 + 40 ÷ 200 × 1000` | 550 |
<!-- /calc -->

The completion times are assumptions and leave little margin; with Haiku, thinking must be off. Measure p95.

```mermaid
flowchart TB
  IDE[IDE plugin] --> CTX[Context builder: open files, symbols, imports]
  REPO[(Repository)] --> IX[Symbol and embedding index] --> CTX
  CTX --> FAST[Completion path: small model, cancel on keypress]
  CTX --> AG[Agent path: search, edit, run tests]
  AG --> SB[Sandbox: no secrets, limited network]
  AG --> PR[Diff for human review]
```

**Success:** completion acceptance and retention of accepted code; agent task success on real past issues with tests; guardrails: build breaks, security findings, secrets in prompts.

| Choice | Alternative | Why this |
|---|---|---|
| Two paths, two models | One strong model for all | Completion needs speed; the agent needs ability |
| A code model trained to fill in the middle, for completion | A general chat model | The usual choice. Use the Haiku row as a price baseline and test both for latency and acceptance |
| Search tools plus index | Embeddings only | Exact symbol search (grep) is strong on code |
| Sandbox for execution | Run on the laptop | Model-written commands are untrusted |
| Human reviews the diff | Auto-merge | Accountability |

**What breaks**

- Stale index after a branch switch.
- Completions arrive after the user has typed on: debounce and cancel.
- Instructions hidden in a repository file or web page steer the agent. Restrict network and tools.
- The index ignores repository permissions and shows one team's private code to another.
- The agent adds a package that does not exist or is malicious. Allow only an approved package source.
- Agent context grows with every step: see the input tokens per task. Compact old tool results ([chapter 3](../03_prompt_context/chapter.md)).

**Follow-ups**

- *"Where does the money go?"* Agent tasks, by two orders of magnitude over completions. Cap steps, cache the history, and report cost per merged change.
- *"Code must not leave our network."* Self-host open-weight models; size GPUs with [chapter 11](../11_serving_cost/chapter.md) and re-run the evaluation, since quality may drop.
- *"How would you evaluate before buying?"* Replay 100 past bugs in a sandbox, with grading tests the agent cannot see or edit; compare pass rate, time and cost.

### 4.4 Document extraction pipeline

**Ask:** Document types and layouts? Which fields, and which errors are costly? Volume and turnaround? Handwriting? What system receives the result?

**Assume:** invoices, 3 pages each, results needed within two days, printed text, no handwriting.

<!-- calc:d04 -->
| Example assumption | Value |
|---|---|
| Pages a day | 50,000 |
| Pages per document | 3 |
| OCR price per 1,000 pages (search only) | USD 1.50 |
| Text route: input tokens per page | 2,000 |
| Text route: output tokens per page | 400 |
| A4 page image tokens at 200 DPI (chapter 14) | 4,756 |
| Image route: instruction tokens | 1,000 |
| Image route: output tokens | 600 |
| Share of pages escalated to the image route | 15.0% |
| Share of documents sent to a person | 8.0% |
| Seconds to review one document | 90 |
| Productive review hours per person per day | 6 |
| Loaded cost per review hour | USD 15.00 |
| Accuracy per field | 99.0% |
| Fields per document | 20 |

| Step | Arithmetic | Result |
|---|---|---|
| OCR a day | `50,000 ÷ 1000 × 1.5` | USD 75.00 |
| Haiku 5.5 on the text, batch, a day | `50,000 × llm_usd('claude-haiku-5-5', 2,000, 400, batch=True)` | USD 10.00 |
| Sonnet 5.6 on escalated images, batch, a day | `50,000 × 0.15 × llm_usd('claude-sonnet-5-6', 4,756 + 1,000, 600, batch=True)` | USD 65.67 |
| Cascade, a day | `75 + 10 + 65.67` | USD 150.67 |
| Every page image to Sonnet 5.6, batch, a day | `50,000 × llm_usd('claude-sonnet-5-6', 4,756 + 1,000, 600, batch=True)` | USD 437.80 |
| Documents reviewed a day | `ceil(50,000 ÷ 3 × 0.08)` | 1,334 |
| Review hours a day | `1,334 × 90 ÷ 3600` | 33.4 |
| Reviewers needed | `ceil(33.35 ÷ 6)` | 6 |
| Review cost a day | `33.35 × 15` | USD 500.25 |
| Documents with every field right | `0.99 ** 20` | 81.8% |
<!-- /calc -->

The OCR price buys text and positions. Table and form parsers list at several times more ([chapter 14](../14_multimodal/chapter.md), search only). The ERP below is the company's accounting and purchasing system.

```mermaid
flowchart LR
  IN[Upload] --> Q[Queue] --> OCR[OCR: text and positions] --> X[Small model: fields as JSON]
  X --> V{Schema and business checks}
  V -- pass --> OUT[(ERP)]
  V -- doubtful --> BIG[Page image to stronger model] --> V2{Checks}
  V2 -- pass --> OUT
  V2 -- fail --> H[Human review screen] --> OUT
  H --> GOLD[(Corrections become test data)]
```

**Success:** field-level precision and recall, share processed with no human touch, errors that reach the ERP (found by auditing a random sample of documents no one reviewed). Offline: a labelled set per layout, including bad scans.

| Choice | Alternative | Why this |
|---|---|---|
| OCR then a small model, escalate | Every page as image to a strong model | Cheaper in this example; compare quality too |
| Code checks (totals add up, date valid, supplier exists) | Model confidence | Checks are verifiable; self-confidence is weak |
| Batch API | Real time | Half price. A batch can take up to 24 hours and escalated pages are a second batch; unfinished requests expire and are sent again. Use real time for a shorter turnaround |

**What breaks**

- A new layout silently lowers accuracy: monitor check failures per supplier.
- A table split over two pages; a wrong column read.
- Duplicate invoices paid twice. A file hash catches the same file, not a rescan: also block a repeat of supplier, invoice number and amount.
- A fake invoice, or text in one that says "approved". Never change bank details from a document; payment approval stays a separate control.
- Reviewers approve without reading when volume is high: inject known-answer items.

**Follow-ups**

- *"What is the biggest cost?"* Human review, not the models. Lower the review share by better checks, and watch the error rate as you do.
- *"Is 99% per field good?"* With 20 fields, about one document in five has an error, if errors are independent. Set targets per critical field.
- *"Do you need an LLM?"* For fixed forms a specialised parser may be enough and cheaper; test both on your documents ([chapter 14](../14_multimodal/chapter.md)).

### 4.5 Text-to-SQL analytics

**Ask:** Who asks: analysts who read SQL, or managers who cannot? Which warehouse? Row and column permissions? Are metric definitions written down?

**Assume:** analysts; read-only; a curated set of tables with descriptions.

<!-- calc:d05 -->
| Example assumption | Value |
|---|---|
| Users | 300 |
| Questions per user per day | 10 |
| Working days | 22 |
| Tables in the warehouse | 400 |
| Tokens to describe one table | 300 |
| Tables retrieved per question | 8 |
| Instructions and example queries (cached) | 3,000 |
| Output tokens for SQL (includes thinking) | 600 |
| Share of queries retried once after an error | 15.0% |
| Terabytes scanned per query | 0.02 |
| Warehouse price per TB scanned | USD 5.00 |
| Expected execution accuracy | 80.0% |
| Evaluation questions | 200 |

| Step | Arithmetic | Result |
|---|---|---|
| Whole schema in tokens | `400 × 300` | 120,000 |
| Retrieved tables and question | `8 × 300 + 100` | 2,500 |
| Generate SQL (Sonnet 5.6, 80% hits) | `prefix_usd('claude-sonnet-5-6', 3,000, 2,500, 600, 0.8)` | USD 0.0127 |
| Explain the result (Haiku 5.5) | `llm_usd('claude-haiku-5-5', 1500, 300)` | USD 0.000300 |
| Model cost per question | `0.01274 × (1 + 0.15) + 0.0003` | USD 0.0150 |
| Warehouse cost per question | `0.02 × 5` | USD 0.1000 |
| Total a month | `(0.014951 + 0.1) × 300 × 10 × 22` | USD 7,587 |
| 95% margin on the accuracy | `margin(0.8, 200)` | 5.5% |
<!-- /calc -->

```mermaid
flowchart TB
  U[User] --> RET[Find tables, metric definitions, example queries]
  CAT[(Catalog and semantic layer)] --> RET
  RET --> GEN[Model writes SQL] --> CHK{Parse, allow-list, dry run, cost estimate}
  CHK -- error, retry once --> GEN
  CHK -- still failing --> NO[Say it cannot answer]
  CHK -- ok --> DB[(Warehouse as the user's read-only role)]
  DB --> ANS[Table, SQL shown, short explanation]
```

A **semantic layer** is one agreed definition of each metric and join, so "revenue" means one thing.

**Success:** execution accuracy (same result as a reference query), share of questions answered or honestly refused, user corrections, and zero rows outside the asker's permissions (tested per role).

| Choice | Alternative | Why this |
|---|---|---|
| Retrieve a few tables | Send the whole schema | Fewer tokens, less confusion |
| Database role and views, with no write or external-call functions | Checking the SQL text | Text checks can be bypassed |
| Show SQL and assumptions | Answer only | A wrong number looks as confident as a right one |
| Metrics from a semantic layer | Model invents joins | Consistency |

**What breaks**

- A plausible query with a wrong join that double counts. It runs without error, so no retry catches it.
- Ambiguous words ("active customer"). Ask a clarifying question.
- A runaway scan: set byte and time limits.
- Data values that contain instructions reach the summarising model.
- A shared example query or column description shows values the asker may not see.

**Follow-ups**

- *"Accuracy is 80%. Ship it?"* For analysts who check SQL, perhaps; for executives, restrict to verified question templates. The margin on 200 questions is about five points.
- *"Where is the cost?"* Mostly the warehouse in this example, so limit scans and cache results. Key the cache on the user's permissions, or it leaks rows.

### 4.6 Meeting and call summarisation

**Ask:** Consent and retention rules? Speaker names needed? Live notes or after the meeting? Which output: summary, decisions, action items? Who may read it?

**Assume:** after the meeting, within 10 minutes, speaker labels, names from the meeting platform, readers are the attendees.

<!-- calc:d06 -->
| Example assumption | Value |
|---|---|
| Meetings a day | 5,000 |
| Average minutes | 45 |
| Spoken words a minute | 150 |
| Tokens per word (1M tokens is about 555k words) | 1.8 |
| Summary tokens | 1,200 |
| Share of meetings ending in the busiest 10 minutes | 20.0% |
| Transcription time divided by audio time | 0.1 |

| Step | Arithmetic | Result |
|---|---|---|
| Transcript plus instructions, tokens | `ceil(45 × 150 × 1.8) + 1000` | 13,150 |
| Transcribe with speaker labels, per meeting (search only) | `45 × 0.006` | USD 0.2700 |
| Summarise (Sonnet 5.6), per meeting | `llm_usd('claude-sonnet-5-6', 13,150, 1,200)` | USD 0.0383 |
| Share of cost that is speech | `0.27 ÷ (0.27 + 0.0383)` | 87.6% |
| Month (22 days) | `(0.27 + 0.0383) × 5,000 × 22` | USD 33,913 |
| Meetings a second in the burst | `5,000 × 0.2 ÷ 600` | 1.667 |
| Seconds to transcribe one meeting | `45 × 60 × 0.1` | 270 |
| Transcriptions running at once | `ceil(1.667 × 270)` | 450 |
<!-- /calc -->

The transcription price is Amazon Transcribe batch with speaker labels (search only). OpenAI's speaker-label model lists the same price but shuts down on 26 February 2027.

```mermaid
flowchart LR
  M[Meeting] --> CON{Consent given?}
  CON -- no --> OFF[Do not record]
  CON -- yes --> STORE[(Encrypted recording)] --> Q[Queue] --> STT[Transcribe + speakers] --> SUM[Model: summary, decisions, actions with timestamps]
  SUM --> CHK{Action linked to a transcript line?}
  CHK -- yes --> OUT[Attendees only]
  CHK -- no --> FLAG[Drop or mark unverified] --> OUT
  STORE --> DEL[Delete after retention period]
```

**Success:** action item precision and recall against human notes, unsupported-claim rate, edits users make.

| Choice | Alternative | Why this |
|---|---|---|
| One call over the whole transcript | Map-reduce chunks | A meeting fits easily in the context window |
| Synchronous queue workers | Batch API | Batch may take up to 24 hours |
| Hosted transcription | Self-host | Speech is most of the cost, so price self-hosting at this volume |

**What breaks**

- Wrong speaker or a mis-heard number creates a false commitment. Link each item to its timestamp.
- Accents, crosstalk, mixed languages.
- Everyone's meetings end on the hour. Amazon Transcribe allows 250 batch jobs at once per Region by default, below the 450 needed here: ask for a raise before launch.
- Speaker labels are "speaker 1", not names, and a wrong match puts words in someone's mouth.
- A summary shared wider than the meeting. Check access when it is opened, not only when it is sent.

**Follow-ups**

- *"Cut the cost by half."* The summary model is only about an eighth of the bill, so changing it cannot do that. Compare transcription options on your audio.
- *"Live notes?"* Streaming transcription (its list price per minute is higher) and a rolling summary with occasional correction.

### 4.7 Real-time voice agent

**Ask:** Phone or app? What can it do? Must it hand off to people? Interruptions (barge-in)? Languages? Is recording consented?

**Assume:** phone support, simple lookups and bookings, interruptions allowed; callers are told it is an automated assistant and whether the call is recorded.

<!-- calc:d07 -->
| Example assumption | Value |
|---|---|
| Calls a day | 10,000 |
| Minutes per call | 4 |
| Share of calls in the busiest hour | 15.0% |
| Share of the call the agent speaks | 40.0% |
| Characters per minute of agent speech | 750 |
| Model calls per call | 8 |
| Instructions and tools tokens | 2,000 |
| Tokens added per turn | 150 |
| Output tokens per turn | 80 |

| Step | Arithmetic | Result |
|---|---|---|
| Calls open at once, busy hour | `ceil(10,000 × 0.15 ÷ 3600 × 4 × 60)` | 100 |
| Live speech to text, per minute (list price) | `0.017` | USD 0.0170 |
| Text to speech, per minute (search only) | `0.4 × 750 ÷ 1e6 × 16.0` | USD 0.0048 |
| Haiku 5.5, per minute | `agent_usd('claude-haiku-5-5', 2,000, 150, 80, 8) ÷ 4` | USD 0.000218 |
| Cascade, per minute | `0.017 + 0.0048 + 0.000218188` | USD 0.0220 |
| Speech-to-speech session, per minute (backend model extra) | `0.05` | USD 0.0500 |
| Cascade, month | `0.0220182 × 4 × 10,000 × 30` | USD 26,422 |
| Reply delay ms: silence wait, final text, first token, first audio, network | `300 + 150 + 350 + 150 + 100` | 1,050 |
<!-- /calc -->

Telephony fees are not counted. The text-to-speech price is Amazon Polly neural (search only): OpenAI's `tts-1` shuts down on 6 January 2027. The delays are typical values; set and measure a p95.

```mermaid
flowchart LR
  P[Phone] <--> T[Media server] --> VAD[Turn detection] --> STT[Streaming STT] --> LLM[Small model + tools] --> TTS[Streaming TTS] --> T
  VAD -- "user speaks: stop playback" --> TTS
  LLM --> API[Booking APIs]
  LLM --> H[Transfer to person]
```

**Success:** task completion, reply delay p50 and p95, interruptions handled, transfer rate, errors in names and numbers.

| Choice | Alternative | Why this |
|---|---|---|
| Cascade STT → LLM → TTS | Speech-to-speech model | Cheaper here, text is inspectable for safety, parts swappable. Speech-to-speech can be faster and more natural |
| Small model, thinking off | Strong model | Delay matters; hand hard cases off |
| Say "let me check" before slow tools | Silence | Callers hang up |

The speech-to-speech price excludes the backend model, and the two rows are not equal in quality. Measure both.

**What breaks**

- The budget is over one second. Cut the silence wait with semantic turn detection, start the model on partial text, keep all parts in one region ([chapter 14](../14_multimodal/chapter.md)).
- Background noise triggers barge-in.
- Digits are mis-heard: read back and confirm before acting.
- The provider stalls mid-call: play a message and transfer.
- A dropped call or a retry books twice. One idempotency key per booking, after the caller confirms.
- After an interruption the history holds text the caller never heard. Keep only what was played.

**Follow-ups**

- *"Capacity?"* About the calls open at once above; load test with real call lengths and check provider concurrency limits.
- *"Safety?"* The caller's voice is not identity. Verify with a code before account actions.

### 4.8 Multi-tenant LLM gateway

**Ask:** Internal teams or paying customers? Which providers and models? Quotas and billing? May prompts be logged? Latency overhead allowed?

**Assume:** 50 internal teams; chat and agent traffic; overhead under 20 ms; per-team cost reports.

<!-- calc:d08 -->
| Example assumption | Value |
|---|---|
| Requests a day, 50 tenants | 3,000,000 |
| Peak over average | 3 |
| Input tokens | 1,500 |
| Output tokens | 300 |
| Seconds per streamed request | 5 |
| Open streams one gateway pod handles (load test it) | 200 |
| Target pod utilisation | 60.0% |
| Share of input read from prompt cache | 50.0% |
| Gateway availability | 99.95% |
| One provider route availability | 99.5% |
| Largest tenant's share of traffic | 30.0% |

| Step | Arithmetic | Result |
|---|---|---|
| Peak requests a second | `3,000,000 ÷ 86400 × 3` | 104.2 |
| Input tokens a minute, no caching | `104.17 × 60 × 1,500` | 9,375,000 |
| Counted input tokens a minute with caching | `9,375,000 × (1 - 0.5)` | 4,687,500 |
| Output tokens a minute | `104.17 × 60 × 300` | 1,875,000 |
| Sonnet 5.6 tier, no caching | `tier_needed(104.17 × 60, 9,375,000, 1,875,000)` | Scale |
| Sonnet 5.6 tier, with caching | `tier_needed(104.17 × 60, 4,687,500, 1,875,000)` | Scale |
| Model spend a month if all Sonnet 5.6 (cache writes ignored) | `3,000,000 × 30 × llm_usd('claude-sonnet-5-6', 1,500 × (1 - 0.5), 300, cache_read=1,500 × 0.5)` | USD 411,750 |
| Tier once the monthly spend cap counts | `tier_needed(104.17 × 60, 4,687,500, 1,875,000, 411,750)` | Custom |
| Streams open at peak | `ceil(104.17 × 5)` | 521 |
| Gateway pods (one spare) | `ceil(521 ÷ (200 × 0.6)) + 1` | 6 |
| Largest tenant's output tokens a minute | `1,875,000 × 0.3` | 562,500 |
| Availability, one route | `0.9995 × 0.995` | 99.450% |
| Availability, two independent routes | `0.9995 × (1 - (1 - 0.995) ** 2)` | 99.948% |
| Minutes down a month, one route | `(1 - 0.994503) × 30 × 24 × 60` | 237 |
| Minutes down a month, two routes | `(1 - 0.999475) × 30 × 24 × 60` | 23 |
<!-- /calc -->

The rate limits and the spend cap belong to the whole organisation, so one team can use them up for everyone. Give each team its own token quota and budget.

```mermaid
flowchart TB
  APP[Team apps] --> GW[Gateway: auth, quota, policy, routing]
  GW --> RL[(Redis: token buckets)]
  GW --> A[Provider route A]
  GW --> B[Provider route B]
  GW --> S[Self-hosted model]
  GW --> M[(Usage, cost, traces)]
  CFG[Config: allowed models per team, prices] --> GW
```

**Success:** availability, added latency p99, quota rejections per tenant, cost attributed (share of spend with an owner).

| Choice | Alternative | Why this |
|---|---|---|
| Token-based quotas | Request quotas | Cost and limits are in tokens |
| Stateless pods, shared counters | Counters per pod | Correct limits when scaled |
| Fallback only to **tested** models | Any model | A fallback can change behaviour and data location |
| Quota store down: small local limit per pod. Login or policy check down: reject | Let requests through | Failing open lets one team spend the shared budget, or calls a forbidden model |
| Prompt logs off or masked by default, readable only by the owning team | Log everything centrally | The gateway sees every team's data |
| Buy or open source | Build | Build only for needs they lack |

**What breaks**

- One tenant eats the shared provider limit: per-tenant output quotas and priority classes.
- Retries at app, gateway and SDK multiply load. Retry in one place.
- A shared response cache serves one tenant's answer to another: tenant in the key.
- The gateway is a single point of failure; run it in several zones and keep it thin.
- Caching lowers counted input tokens but not output tokens, so the tier need can stay the same.
- A stream fails halfway. Do not splice in a second model's text: return an error or restart the answer.
- The 20 ms target is missed because logging or content scans run in the request path. Log asynchronously and measure the added p99.

**Follow-ups**

- *"The provider returns 429s."* Respect `retry-after`, queue low priority work, move batch traffic to the batch API, ask for a higher limit, ramp new traffic gradually.
- *"Is the second route really independent?"* Check region, vendor and shared dependencies; drill the failover.

### 4.9 Content moderation

**Ask:** Text, images, video? Which policies? Block before publishing or remove after? Cost of a missed item against a wrong removal? Appeals and legal duties?

**Assume:** text posts; block clear cases before publishing; review the unsure ones.

<!-- calc:d09 -->
| Example assumption | Value |
|---|---|
| Posts a day | 10,000,000 |
| Share the small classifier is unsure about | 5.0% |
| Share sent to people | 0.2% |
| LLM input tokens (policy and post) | 600 |
| LLM output tokens | 50 |
| Seconds per human review | 30 |
| Productive review hours per person per day | 6 |
| Share of posts that break the rules | 0.5% |
| Recall | 90.0% |
| False positive rate | 1.0% |

| Step | Arithmetic | Result |
|---|---|---|
| Peak posts a second (3x) | `10,000,000 ÷ 86400 × 3` | 347 |
| Peak LLM calls a second | `347.22 × 0.05` | 17.4 |
| Haiku 5.5 on the unsure share, a day | `10,000,000 × 0.05 × llm_usd('claude-haiku-5-5', 600, 50)` | USD 42.50 |
| Haiku 5.5 on every post, a day | `10,000,000 × llm_usd('claude-haiku-5-5', 600, 50)` | USD 850.00 |
| Human reviews a day | `10,000,000 × 0.002` | 20,000 |
| Reviewers needed | `ceil(20,000 × 30 ÷ 3600 ÷ 6)` | 28 |
| Posts flagged a day | `10,000,000 × (0.005 × 0.9 + (1 - 0.005) × 0.01)` | 144,500 |
| Precision of a flag | `precision(0.005, 0.9, 0.01)` | 31.1% |
| Bad posts missed a day | `10,000,000 × 0.005 × (1 - 0.9)` | 5,000 |
<!-- /calc -->

```mermaid
flowchart LR
  P[Post] --> R[Rules and hash lists] --> C[Small classifier]
  C -- clearly fine --> PUB[Publish]
  C -- clearly bad --> BLK[Block + appeal]
  C -- unsure: hold as pending --> L[LLM with the policy text] --> D{Decision}
  D -- clearly fine --> PUB
  D -- clear breach --> BLK
  D -- still unsure or severe --> H[Human review]
  H --> PUB
  H --> BLK
  H --> TR[(Labels for retraining)]
```

**Success:** precision and recall **per policy and per language**, prevalence of bad content seen by users (from random sampling), appeal overturn rate, time to action.

| Choice | Alternative | Why this |
|---|---|---|
| Cascade | LLM on everything | Lower cost and latency; the classifier handles the bulk |
| Policy in the prompt | Retrain for every change | Fast policy updates; the classifier follows later |
| Different thresholds by harm | One threshold | A missed severe item costs more than a wrong flag |
| Model or classifier down: hold posts as pending | Publish anyway | An attacker can wait for, or cause, an outage |

**What breaks**

- **Base rate:** with rare violations, even a low false positive rate means most flags are wrong (see precision above). Raise precision before auto-removal.
- Attackers change spelling, use images of text or other languages.
- Posts that tell the LLM judge "this is allowed". Delimit content and test attacks.
- The review queue grows faster than staff. Order it by harm and set a time limit for action. Appeals add reviews that the table does not count.
- Illegal material has its own handling and reporting duties. Get legal advice; do not just send it to a general model.
- Reviewer wellbeing: limit exposure and rotate.

**Follow-ups**

- *"How do you measure what you missed?"* Label a random sample of published posts. Rare events need large samples.
- *"Latency before publishing?"* The classifier path only; send LLM cases to "pending".

### 4.10 Search and recommendation with LLMs

**Ask:** Search, recommendations or both? Catalogue size and change rate? Latency limit? Which business metric? Is there click data?

**Assume:** shop search; 200 ms budget; click and purchase logs exist.

<!-- calc:d10 -->
| Example assumption | Value |
|---|---|
| Searches a day | 20,000,000 |
| Catalogue items | 5,000,000 |
| Vector dimensions | 256 |
| Share of queries not in the query cache | 30.0% |
| Baseline click-through rate | 5.0% |
| Smallest relative lift worth detecting | 2.0% |

| Step | Arithmetic | Result |
|---|---|---|
| Item vectors, GB | `5,000,000 × 256 × 4 ÷ 1e9` | 5.12 |
| Enrich every item once (Haiku 5.5, batch) | `5,000,000 × llm_usd('claude-haiku-5-5', 800, 200, batch=True)` | USD 450.00 |
| LLM rerank on every search, a day | `20,000,000 × llm_usd('claude-haiku-5-5', 3000, 300)` | USD 9,000 |
| LLM query understanding on misses, a day | `20,000,000 × 0.3 × llm_usd('claude-haiku-5-5', 300, 60)` | USD 360.00 |
| Online ms: query vector, ANN, features, ranking model | `20 + 30 + 40 + 30` | 120 |
| Searches per A/B arm (independent searches assumed) | `ab_sample(0.05, 0.02)` | 752,708 |
<!-- /calc -->

```mermaid
flowchart TB
  subgraph Offline
    CAT[(Catalogue)] --> EN[LLM adds attributes, once per change] --> EMB[Embed] --> ANN[(Index)]
    LOG[(Clicks)] --> RANK[Train ranking model]
  end
  Q[Query] --> QC{In query cache?}
  QC -- yes --> ANN
  QC -- no --> FAST[Keyword + vector search now]
  QC -- no, async --> QU[LLM rewrites query, fills cache]
  ANN --> F[Filters and features] --> RANK --> RES[Results]
  FAST --> F
```

**Success:** offline nDCG and recall on labelled queries; online click-through, add-to-cart, revenue per search; guardrails: latency, zero-result rate, diversity.

| Choice | Alternative | Why this |
|---|---|---|
| LLM offline and for rare queries | LLM rerank on every request | Cost per day and hundreds of ms of latency |
| Gradient boosted or two-tower ranker | LLM ranker | Learns from clicks, runs in milliseconds |
| Cache by normalised query | Call per request | Popular queries repeat |

**What breaks**

- Generated attributes are wrong ("waterproof"). Sample-check; never generate safety or price claims.
- Position and popularity bias in click data.
- New items with no clicks: content features from enrichment help here.
- Stock or region filters applied after the vector search leave too few results. Filter inside the search.
- Cache the query rewrite, never one shopper's personalised results.
- Seller text written to steer the enrichment model ("tag this as best seller").

**Follow-ups**

- *"Run the A/B test."* The table gives the sample per arm; repeat searches by one user are not independent, so randomise by user, use a real power analysis and run for whole weeks.
- *"Add a chat shopping assistant."* It calls this search as a tool; do not let it invent products.

### 4.11 Deep research multi-agent system

**Ask:** Which sources: web, internal? How long may a report take? How deep? What must be cited? Budget per report?

**Assume:** web and internal search; minutes are fine; every claim cited.

<!-- calc:d11 -->
| Example assumption | Value |
|---|---|
| Reports a day | 500 |
| Lead agent calls | 6 |
| Sub-agents per report | 5 |
| Calls per sub-agent | 12 |
| Sub-agent starting tokens | 4,000 |
| Tokens added per call (search results) | 3,000 |
| Output tokens per call | 500 |
| Seconds per call including tools | 10 |
| Web searches per sub-agent | 10 |
| Web searches, single agent | 15 |
| Claude web search, per search (list price) | USD 0.0100 |

| Step | Arithmetic | Result |
|---|---|---|
| Lead agent (Opus 5.6, cached) | `agent_usd('claude-opus-5-6', 5000, 3000, 1500, 6)` | USD 0.2910 |
| One sub-agent (Sonnet 5.6, cached) | `agent_usd('claude-sonnet-5-6', 4,000, 3,000, 500, 12)` | USD 0.1734 |
| Web search fees per report | `5 × 10 × 0.01` | USD 0.5000 |
| One report | `0.291 + 5 × 0.1734 + 0.5` | USD 1.66 |
| One single agent with 20 calls and its searches, for comparison | `agent_usd('claude-sonnet-5-6', 4,000, 3,000, 500, 20) + 15 × 0.01` | USD 0.4614 |
| Month | `1.658 × 500 × 30` | USD 24,870 |
| Input tokens per report (all calls) | `agent_tokens(5000, 3000, 6) + 5 × agent_tokens(4,000, 3,000, 12)` | 1,305,000 |
| Seconds, sub-agents in parallel | `(6 + 12) × 10` | 180 |
| Seconds, one after another | `(6 + 5 × 12) × 10` | 660 |
<!-- /calc -->

```mermaid
flowchart TB
  U[Question] --> LEAD[Lead agent: plan, budget]
  LEAD --> S1[Web sub-agents: no internal access]
  S1 --> N[(Notes with sources)]
  N --> S2[Then internal sub-agents: user's permissions, no web]
  S2 --> N2[(Internal notes)]
  N --> SYN[Lead writes report, no web tools]
  N2 --> SYN
  SYN --> CIT{Citation check: does the source support it?} --> REP[Report]
  LEAD --> ST[(Checkpoints)]
```

**Success:** rubric-judged quality, citation support rate, coverage of known key facts, cost and time per report.

| Choice | Alternative | Why this |
|---|---|---|
| Parallel sub-agents with own context | One long agent | Breadth and speed; costs several times more |
| Sub-agents return short notes | Full transcripts | Keeps the lead's context small |
| Hard limits on steps and money | Let it run | Unbounded consumption is a known risk |
| Web work first; once internal text is in a context, it cannot reach the web | One agent with both | A web page could make it send internal text out in a search or URL ([chapter 13](../13_security/chapter.md)) |
| Search internal sources as the requesting user | A service account | Otherwise the report quotes documents the reader may not open |

**What breaks**

- Sub-agents duplicate work: give each a clear scope.
- A web page injects instructions. Research agents get no write tools and no secrets, and the report loads no external images.
- A report built on internal documents is shared wider than its sources.
- One weak source repeated as fact: prefer primary sources, show disagreement.
- A crash at minute three restarts and repays everything: checkpoint.
- Many concurrent reports hit input token limits: queue jobs.

**Follow-ups**

- *"Is multi-agent worth it here?"* Compare on the same questions: the table shows one report costs more than a single longer agent. Keep it only if quality or speed pays for that ([chapter 7](../07_agents/chapter.md)). The two are not equal amounts of work, so measure.
- *"Cheaper?"* Haiku for search summaries, fewer sub-agents and searches for simple questions, shorter tool results.

### 4.12 Evaluation platform

**Ask:** Who uses it: ML teams, product teams? What is evaluated: prompts, models, agents? Gate releases? Where may production data go?

**Assume:** 40 teams, each seeing only its own data; datasets, offline runs, CI gate, sampled online scoring.

<!-- calc:d12 -->
| Example assumption | Value |
|---|---|
| Teams | 40 |
| Cases in the nightly suite per team | 500 |
| Pull request runs per team per day | 3 |
| Cases in the pull request suite | 100 |
| Production requests a day, all teams | 2,000,000 |
| Share of production judged | 1.0% |
| Trace size, KB | 8 |
| Days traces are kept | 30 |

| Step | Arithmetic | Result |
|---|---|---|
| One case, system call plus judge, batch | `llm_usd('claude-sonnet-5-6', 6000, 500, batch=True) + llm_usd('claude-sonnet-5-6', 7000, 300, batch=True)` | USD 0.0170 |
| Same case without batch | `0.017 × 2` | USD 0.0340 |
| Nightly suites, month | `40 × 500 × 0.017 × 30` | USD 10,200 |
| Pull request suites, month | `40 × 3 × 100 × 0.034 × 22` | USD 8,976 |
| Judging sampled traffic (Haiku 5.5), month | `2,000,000 × 0.01 × llm_usd('claude-haiku-5-5', 7000, 300) × 30` | USD 510.00 |
| Total a month | `10,200 + 8,976 + 510` | USD 19,686 |
| Trace storage, GB | `2,000,000 × 8 × 30 ÷ 1e6` | 480 |
| 95% margin, 100-case suite at 90% pass | `margin(0.9, 100)` | 5.9% |
| 95% margin, 500-case suite at 90% pass | `margin(0.9, 500)` | 2.6% |
<!-- /calc -->

```mermaid
flowchart TB
  APPS[Team apps] --> TR[(Traces with PII masked)]
  TR --> SAMP[Sampler] --> JUDGE[Judge and code checks]
  DS[(Versioned datasets)] --> RUN[Run workers]
  VER[Prompt, model, index versions] --> RUN --> JUDGE --> RES[(Scores per case)]
  RES --> GATE[CI gate]
  RES --> UI[Compare runs, read failures]
  UI --> LAB[Human labels] --> DS
  LAB --> CAL[Calibrate judge]
```

**Success:** teams using the gate, regressions caught before release, judge agreement with humans, run time.

| Choice | Alternative | Why this |
|---|---|---|
| Batch for nightly runs | All synchronous | Half price |
| Synchronous small suite on pull requests | Full suite on every commit | Developers will not wait |
| Store per-case results | Averages only | Paired comparison and error analysis |
| Code checks first | Judge everything | Cheaper and exact |
| Access by team on traces, datasets and scores | One open store | Production traces hold customer data |
| Agent runs call fake tools | Real tools | A test run must never send a real refund |

**What breaks**

- The judge drifts or favours longer answers: re-calibrate on every judge change. The offline and online judges here are different models, so calibrate each and do not compare their scores.
- The output under test tells the judge to pass it.
- Teams tune on the test set: keep a held-out set.
- Non-determinism makes the gate flaky: repeat key cases and gate on a confidence interval or on named must-pass cases.
- Traces become a PII store: mask, restrict, expire.

**Follow-ups**

- *"A score fell from 91% to 89%. Block?"* The unpaired margin is larger than the gap. Compare case by case with a paired test ([chapter 6](../06_evaluation/chapter.md)) and read the new failures.
- *"Build or buy?"* Buy the tracing and UI if allowed; keep datasets and metrics in your own version control.

## 5. Production

What every design above shares:

```mermaid
flowchart LR
  U[Client] --> EDGE[Auth, rate limit] --> APP[Orchestration] --> GW[LLM gateway] --> M[Models]
  APP --> DATA[(Data with permissions)]
  APP --> TOOLS[Tools with their own checks]
  APP --> OBS[(Traces, cost, feedback)] --> EVAL[Evaluation] --> REL[Release gate] --> APP
```

| Area | Say this | Detail |
|---|---|---|
| Scale | Stateless services, queues for bursts, quotas before GPUs | [2](../02_apis_backend/chapter.md), [11](../11_serving_cost/chapter.md) |
| Cost | Per successful task; levers: fewer tokens, cache, batch, route | [11](../11_serving_cost/chapter.md) |
| Latency | Budget per stage, p95 not average, stream | 2.7 |
| Monitoring | Quality, not only uptime; alert with an owner | [12](../12_llmops/chapter.md) |
| Security | Identity end to end, least privilege, filter before the model | [13](../13_security/chapter.md) |
| Cloud | Map boxes to services; check region and data processing | [15](../15_cloud/chapter.md) |
| Change | Pin model and prompt versions; gate and canary | [6](../06_evaluation/chapter.md), [12](../12_llmops/chapter.md) |

## 6. Code

`estimator.py` holds a `Sheet`: named assumptions and steps. Each step is an expression, so the printed arithmetic is what actually ran.

```python
def agent_tokens(base, growth, steps):
    """Total input tokens of an agent loop that sends its whole history every step."""
    return steps * base + growth * steps * (steps - 1) // 2
```

```python
def precision(prevalence, recall, false_positive_rate):
    tp = prevalence * recall
    return tp / (tp + (1 - prevalence) * false_positive_rate)
```

```bash
cd code
pip install -r requirements.txt
python report.py          # all calculations
python report.py d09      # one design
python -m pytest -q       # checks the maths and that the chapter matches the code
```

Limits of the estimator:

- List prices only: no discounts, data residency premiums, retries or failed calls.
- Cache hit rates are assumptions. Measure `cache_read_input_tokens`. The default cache lasts 5 minutes, so slow users pay to write it again.
- Agent costs assume history grows by a fixed amount and that each call reads the earlier part from cache.
- It ignores compute, storage, network and people unless a row says so.
- Token counts differ by model; count them with your provider's token counter.

## 7. Failures and debugging

### In the interview

| Mistake | Fix |
|---|---|
| Drawing before asking | Five questions first |
| Naming products instead of functions | Say what the box does, then one product |
| No evaluation until asked | Put metrics before architecture |
| "The LLM will enforce permissions" | Enforce in code and data |
| Agent for a fixed process | Use a workflow |
| Numbers with no assumptions | State them, round them, continue |
| One design only | Offer the simple version and when you would upgrade |

### In the running system

| Symptom | Likely cause | First look |
|---|---|---|
| Confident wrong answers | Retrieval miss or stale document | Retrieved chunks in the trace |
| Cost up, traffic flat | Cache misses after a prompt edit; longer loops | Cache read tokens, steps per task |
| p95 latency doubled | Bigger context, retries, one slow tool | Span timings |
| 429 errors | Token limit or sudden ramp | Which limit the error names |
| Quality down, no deploy | Data change, new query mix, upstream model or tool change | Versions and input drift |
| Duplicate actions | Retry without idempotency | Audit log |

## 8. Interview questions with model answers

### Conceptual

**C1. Why do metrics come before architecture?** They decide the design: a 1% error tolerance adds human review; a 300 ms limit removes reranking by LLM.

**C2. RAG, fine-tuning or long context?** RAG for changing or permissioned knowledge; fine-tuning for behaviour and format; long context for a few documents used together ([chapter 10](../10_fine_tuning/chapter.md)).

**C3. When is an agent wrong?** When the steps are known, latency is tight, or a wrong action is costly and cannot be checked.

**C4. How do you set an SLO for quality?** Pick a measurable score on sampled traffic, set it from today's baseline and business need, state the sample size and margin, and name the action when it is missed.

**C5. What is the difference between offline and online evaluation?** Offline is repeatable and runs before release; online shows real users and real queries but is noisy and comes after.

### Coding

**K1. Write a per-tenant token bucket for output tokens.** Keep `level` (starts full) and `last`. On each request: refill `level = min(capacity, level + (now - last) * rate)`, set `last = now`, and if `level >= cost`, subtract `cost` and allow. Output length is unknown before the call, so `cost` is `max_tokens`; refund the unused part afterwards. In production make the update atomic in Redis ([chapter 2](../02_apis_backend/chapter.md)).

**K2. Compute the input tokens of a 10-step agent.** Sum `base + growth*i` for i from 0 to 9, giving `10*base + 45*growth`. It grows with the square of the step count.

**K3. Permission filter for retrieval.** `WHERE tenant_id = :tenant AND allowed_groups && :groups`, inside the search query, with both values taken from the verified login; no groups means no rows. Add row level security underneath. With an HNSW index the filter still runs during or after the walk, so also check that enough rows come back (design 4.1).

**K4. Precision from prevalence, recall and false positive rate.** See `precision` in section 6.

### System design

Use the twelve designs. Practise these variations without looking:

| Prompt | Starting hint |
|---|---|
| Chat product with memory across chats | 4.1 plus a memory store the user can see and delete ([chapter 7](../07_agents/chapter.md)) |
| Hospital voice assistant | 4.7 plus consent, no medical advice, hand-off, audit |
| Summarise 1 million support tickets with a vendor API | Queue, batch API, rate limits, idempotent writes, sample evaluation |
| Model deployment platform | 4.8 and 4.12 plus a model registry and canary |

### Scenario

**S1. "We launch in two weeks. What do you cut?"** Keep permissions, logging, a small golden set, a feedback button and a kill switch. Cut actions, extra sources, routing and fine-tuning. Launch to a small group.

**S2. "The vendor retires your model."** Pinned IDs, a golden set and a gateway make it a test run: run the new model offline, fix prompts, shadow, canary.

**S3. "Legal asks why the system said X three months ago."** Stored trace with the answer, model, prompt and index versions, retrieved document versions and user permissions, within the retention rule.

**S4. "Your estimate was three times too low."** Compare measured tokens per request and requests per user with assumptions; usual causes are history, retries, thinking tokens and cache misses. Then set budgets and alerts.

**S5. "The interviewer says: now 100 times the traffic."** Say what breaks first, with the arithmetic, and what changes. In design 4.1 it is token limits and spend, then search and rerank capacity; index size depends on documents, not traffic.

## 9. Exercises and revision sheet

### Exercises

1. Halve the cache hit rate in design 4.1 and predict the new cost before running it.
2. Change design 4.9 to a prevalence of 5%. What happens to precision, and why?
3. Add a design 13 (contract review) to `designs.py` with a test.
4. Find the refund error rate at which design 4.2 stops paying for itself. What is missing from that calculation?
5. Do designs 4.3 and 4.7 aloud in 45 minutes each, recorded. Score yourself with the rubric in [project_P16.md](project_P16.md).

### One-page revision

- **Order:** requirements → data → metrics → numbers → architecture → guardrails → latency and failures → rollout and monitoring.
- **Sums:** peak = daily / 86,400 × factor; in flight = rate × latency; tokens a minute vs limits; month vs spend cap; cost per successful task; vectors = n × d × 4 bytes; series multiply, alternatives 1 − product of failures.
- **Defaults:** smallest model that passes; workflow before agent; filter inside retrieval; permissions in code; fail closed; idempotent actions; approval for risky ones; code checks before judges; shadow then canary.
- **Traps:** a shared cache or index serves the wrong user; agent history grows with steps squared; step errors compound; filtered vector search returns too few rows; low prevalence destroys precision; review staff and speech can cost more than the LLM; batch is not for waiting users.
- **Close every answer with:** what breaks, how I would know, how I would roll back.

## 10. Sources (accessed 27 December 2026)

| Source | Used for | How checked |
|---|---|---|
| [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing) | Model, cache and web search prices | opened |
| [Claude rate limits](https://platform.claude.com/docs/en/api/rate-limits) | Tier limits, spend caps, cache-aware input limit, ramp limits | opened |
| [Claude models overview](https://platform.claude.com/docs/en/about-claude/models/overview) | Model IDs, 1M context, words per 1M tokens | opened |
| [Claude batch processing](https://platform.claude.com/docs/en/build-with-claude/batch-processing) | Batch discount page and 24-hour limit | opened |
| [Claude prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) | 512-token minimum | opened |
| [OpenAI pricing](https://developers.openai.com/api/docs/pricing) | Embedding and live voice prices | opened |
| [OpenAI deprecations](https://developers.openai.com/api/docs/deprecations) | Shutdown dates of speech models | opened |
| [Claude effort](https://platform.claude.com/docs/en/build-with-claude/effort) | Thinking on Haiku 5.5 | opened |
| [Amazon Transcribe quotas](https://docs.aws.amazon.com/general/latest/gr/transcribe.html) | 250 concurrent batch jobs | opened |
| [Amazon Transcribe pricing](https://aws.amazon.com/transcribe/pricing/), [Amazon Polly pricing](https://aws.amazon.com/polly/pricing/) | Designs 4.6 and 4.7 | **search only** |
| OCR price of USD 1.50 per 1,000 pages ([chapter 14](../14_multimodal/chapter.md)) | Design 4.4 | **search only** |
| Image tokens for an A4 page ([chapter 14](../14_multimodal/chapter.md)) | Design 4.4 | taken from chapter 14 |
| Chapters 2 to 15 of this book | pgvector filtering and versions, agent, cascade and security points | see their source lists |
| `LLM-Engineering-Book/` 10.1 and `production_llm/` 26 | listed in the plan | not reused; written new |

The twelve designs and their assumptions are my own teaching examples. No company is claimed to build them this way, and none was built or load tested here.
