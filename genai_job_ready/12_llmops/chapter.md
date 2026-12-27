# Chapter 12: LLMOps and deployment

Checked on 26 December 2026. Code: [code/](code/). Project: [project_P12.md](project_P12.md). Voice version: [spoken.md](spoken.md).

**LLMOps** means running an application built on a large language model (LLM) in production: shipping changes safely, seeing what happens, controlling cost and fixing failures. In the 47 job posts we collected, observability appears in 30, CI/CD and MLOps in 24, and Docker or Kubernetes in 18.

## 0. Chapter plan

- You will be able to: version every part of a GenAI system, trace it, log it without leaking personal data, alert on it, detect drift, track cost, release with shadow and canary, roll back, handle incidents, and deploy with Docker, Kubernetes and GitHub Actions.
- Order: problem, theory, steps, variations, production, code, failures, interview, exercises, sources.
- Time: about 2 weeks at 10 hours a week, including the project.
- Not repeated here: evaluation ([chapter 6](../06_evaluation/chapter.md)), APIs, retries and gateways (chapter 2), serving and cost tuning (chapter 11), security (chapter 13), managed cloud (chapter 15).

## 1. The business problem

The policy assistant from chapter 5 is live for 2,000 employees. On Monday someone edits the prompt "to sound friendlier". On Wednesday HR complains that answers are long and mention unrelated rules. The team cannot say:

| Question | What was missing |
|---|---|
| What changed, and when? | Versions |
| Which answers used the new prompt? | Traces |
| How many users are affected? | Metrics |
| Can we go back now? | A rollback that needs no rebuild |
| Why did nobody notice for two days? | Alerts and feedback |

We reproduced a small version of this. A friendlier prompt run silently beside the strict one, on a 0.5-billion-parameter local model, gave answers about **5 times longer** (55.1 output tokens against 10.6 on average) and added facts nobody asked for. In one pair it said company data may be pasted into public AI tools, the opposite of the policy. All 10 compared pairs differed. No error was raised. Only comparison shows this. (The tiny model almost never cited its source with either prompt, so judge only the difference.)

**What makes LLM applications different to operate:**

| Ordinary service | LLM application |
|---|---|
| Fails with an error | Often fails with a confident, wrong `200 OK` |
| Same input, same output | Output can vary |
| Behaviour changes when you deploy | Also when a prompt, document, index or vendor model changes |
| Cost per request is nearly fixed | Cost depends on the text |
| Logs are technical | Logs can hold everything a user typed |

## 2. Theory

### 2.1 The LLMOps lifecycle

```mermaid
flowchart LR
  A[Change: code, prompt, model, data] --> B[Version] --> C[Offline eval and tests] --> D{Gate}
  D -- fail --> A
  D -- pass --> E[Shadow or canary] --> F{Guardrails OK?}
  F -- no --> R[Roll back] --> A
  F -- yes --> G[Full release] --> H[Trace, monitor, feedback] --> I[Review failures] --> A
```

**MLOps versus LLMOps.** In classic MLOps you train the model, and the main artifacts are data, features and weights. In LLMOps you usually call someone else's model, so the artifacts you control are prompts, retrieval data, settings and code. The loop (version, test, release, watch) is the same.

### 2.2 Words you need

| Term | Meaning |
|---|---|
| Observability | Being able to work out what happened inside from what the system emits |
| Trace | The record of one request, made of spans |
| Span | One timed step (retrieval, model call, tool call) with attributes and a parent |
| Metric | A number counted over time, such as requests per second |
| Log | A timestamped record of one event |
| OpenTelemetry (OTel) | The vendor-neutral standard for emitting traces, metrics and logs |
| OTLP | OpenTelemetry's network protocol |
| Collector | A service that receives telemetry, filters it and forwards it |
| Semantic conventions | Agreed attribute names, so any tool can read your spans |
| PII | Personally identifiable information: names, emails, phone numbers, ID numbers |
| Release | A fixed set of versions that run together |
| Alias (label) | A movable name such as `production` pointing at a version |
| Shadow | The new version gets real input; users do not see its output |
| Canary | A small share of users get the new version first |
| Rollback | Return to the last good release |
| Drift | Inputs or behaviour moving away from what you tested |
| SLO | Service level objective: a target such as "95% of requests under 4 s" |
| Guardrail metric | A number that must not get worse during a release |
| Kill switch | A setting that turns a feature off at once |
| TTFT | Time to first token |

### 2.3 Three signals, one request

| Signal | Answers | Cost | Keep |
|---|---|---|---|
| Metrics | Is something wrong? | tiny | months |
| Traces | Where in the request? | medium | days to weeks |
| Logs | What exactly happened? | grows with text | by legal need |

The link between them is the **trace id**: write it into every log line and return it to support.

```mermaid
flowchart LR
  U[User] --> API[API]
  subgraph trace [One trace]
    API --> S1[retrieval] --> S2[chat model] --> S3[output check]
  end
  API -- spans --> COL[OTel Collector] --> BE[Phoenix, Langfuse, MLflow ...]
  API -- counters --> PR[Prometheus] --> G[Grafana]
  PR --> AM[Alertmanager] --> ON[On-call]
  API -- JSON lines --> LOG[Log store]
```

### 2.4 OpenTelemetry GenAI conventions

These are the standard names for LLM spans. They now live in their own repository, `open-telemetry/semantic-conventions-genai`; its first release, v0.1.0, was tagged on 21 November 2026. **Their status is still Development**, so names can change, and did.

| Attribute | Example |
|---|---|
| `gen_ai.operation.name` | `chat`, `retrieval`, `execute_tool`, `invoke_agent` |
| `gen_ai.provider.name` | `anthropic`, `openai` |
| `gen_ai.request.model`, `gen_ai.response.model` | what you asked for, what answered |
| `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` | token counts |
| `gen_ai.prompt.name`, `gen_ai.prompt.version` | which prompt |
| `gen_ai.conversation.id` | groups turns of one chat |
| `gen_ai.input.messages`, `gen_ai.output.messages` | the text, **opt-in** |
| `error.type` | set only on failure |

- Span names: a model call is `chat <model>` (kind CLIENT), a tool call is `execute_tool <tool>`, and your own retrieval step is just `retrieval` (kind INTERNAL).
- Text capture is off by default. The environment variable is `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT`, with values `NO_CONTENT`, `SPAN_ONLY`, `EVENT_ONLY` and `SPAN_AND_EVENT`.
- v0.1.0 **replaced** the token histogram `gen_ai.client.token.usage` with separate usage counters (for cost) and per-call histograms (for percentiles). Old dashboards break.
- When adding up tokens, count only model-call spans. An agent span can report the same tokens again.

### 2.5 What to version

| Part | Version it by | If you do not |
|---|---|---|
| Code | Git commit; image tag = commit | "Which build is this?" |
| Prompt | File or registry version plus content hash | Silent edits |
| Model | Exact model ID and parameters | Vendor alias moves under you |
| Documents (data) | Hash or data version (DVC, table version) | Answers change with no deploy |
| Index | Hash of data, chunking, embedding model, search settings | Old vectors, new query model |
| Golden set and judge | Git, with the judge model | Scores cannot be compared |

A **release manifest** records them together. In our code it is a small JSON file, and a release is never edited:

```json
{"release": "r1", "provider": "fake", "model": "fake-1", "params": {"max_tokens": 120},
 "prompt": {"name": "policy_answer", "version": "v1", "sha": "f6b9f67a4a13"},
 "index": {"version": "c87735971289", "top_k": 2}}
```

### 2.6 Drift

| Kind | Meaning | Example | Detect with |
|---|---|---|---|
| Input drift | Users ask different things | Insurance questions appear | unseen share, classifier, clustering |
| Data drift | Documents change | New leave policy | index version, freshness checks |
| Model drift | Vendor model changes | New model version | pinned IDs, golden set on a schedule |
| Quality drift | Answers get worse | More refusals | proxy rates, sampled judge, feedback |

**Population Stability Index (PSI)** compares how a number is spread in two periods: `sum((current_share - reference_share) * ln(current_share / reference_share))` over bins. A common rule of thumb reads below 0.1 as stable and above 0.25 as a large shift. These are habits, not laws.

Our test on synthetic questions shows why one detector is not enough:

| Check | Same mix | 40% new topic (insurance and HR benefits) |
|---|---|---|
| PSI on question length | 0.020 | 0.019 (**missed**) |
| KS test on length, p-value | 0.666 | 0.666 (**missed**) |
| Share of questions never seen before | 0.0 | 0.416 |
| Domain classifier AUC (0.5 = cannot tell apart) | 0.50 | 0.684 |
| Refusal rate (reference 0.224) | 0.262 (p = 0.18) | 0.552 (p < 1e-20) |

The new questions had similar lengths, so length statistics saw nothing. The synthetic set is built from a few templates, so real text will be noisier.

## 3. How to do it, step by step

| Step | Do | Common mistake |
|---|---|---|
| 1 | Write SLOs: availability, p95 latency, quality proxy, daily cost | "It should be fast" |
| 2 | Put prompts, settings and index version in a release manifest | Prompt typed into a web console with no history |
| 3 | Add spans for each step with GenAI attribute names | One span called "llm" |
| 4 | Log JSON with trace id, masked | `print(prompt)` |
| 5 | Export counters and histograms; add a dashboard | Only an average latency |
| 6 | Add alerts with minimum traffic and a runbook line | Paging on one failed request |
| 7 | Build the CI gate: tests, evals, image | Deploying from a laptop |
| 8 | Release by shadow, then canary, with rules written **before** | "Let us watch it a bit longer" |
| 9 | Collect feedback; review failures weekly; add them to the golden set | Thumbs that nobody reads |
| 10 | Practise rollback and the kill switch | First try during an outage |

## 4. Variations

### 4.1 How to get traces

| Way | When | When not | Trade-off |
|---|---|---|---|
| Manual OTel spans | Your own pipeline | Quick trial | Full control; you write the code |
| Auto-instrumentation library | Standard SDKs and frameworks | You need business fields | One line; names depend on the library |
| Vendor SDK (Langfuse, LangSmith, MLflow) | You want its prompts and evals too | You may switch backend | Richer features; lock-in |
| Gateway logging | Many apps share one gateway | You need retrieval and tool steps | No app change; sees only model calls |

The official OpenTelemetry OpenAI instrumentation, run against a stub server (`ex_auto_instrumentation.py`), produced this with no span code of ours, and no message text:

```text
chat stub-model                      (output shortened)
   gen_ai.operation.name = chat
   gen_ai.provider.name = openai
   gen_ai.request.model = stub-model
   gen_ai.response.finish_reasons = ('stop',)
   gen_ai.usage.input_tokens = 7
   gen_ai.usage.output_tokens = 1
```

**Frameworks may trace by themselves.** FastAPI added native OpenTelemetry support in 0.142.0. With a tracer provider set, our first run held extra `fastapi.*` spans and traced `/metrics` polls. FastAPI can also log validation errors, which contain user input. We turned those parts off in `main.py`.

### 4.2 Trace backends

We sent **one** instrumentation to three backends by changing only configuration.

| Tool | What it is | Choose it when | Watch out | Here |
|---|---|---|---|---|
| **Arize Phoenix** | Open-source tracing and evals; one container or `pip` | Fast local start, notebooks | ELv2 licence; check terms | run |
| **Langfuse** | Open-source tracing, prompts, scores, datasets | Self-hosted team platform | Needs web, worker, Postgres, ClickHouse, Redis, S3 storage | run |
| **MLflow** | Experiments, model and prompt registry, tracing | You already use MLflow or Databricks | OTLP needs a database backend store | run |
| **LangSmith** | LangChain's hosted tracing and evals | LangChain or LangGraph teams | Paid service; data leaves unless self-hosted plan | not run |
| Datadog, New Relic, Grafana Tempo and similar | General observability that accepts OTLP | Company already pays for it | LLM views vary | not run |
| Braintrust, W&B Weave, Arize AX, Helicone | Hosted eval and tracing products | Team wants managed evals | Cost, data location | not run |

**What the runs taught us** (versions: Phoenix 23.3.0, Langfuse 4.105.0, MLflow 3.19.0, Collector 0.167.0):

1. **Phoenix rejected every span with HTTP 401.** If `PHOENIX_ENABLE_AUTH` is not set and the server listens beyond localhost (the Docker image does), Phoenix turns authentication on. Its configuration page says so; its authentication page says "disabled by default". We reproduced it with `pip install` too: bound to `127.0.0.1` a test span got 200, bound to `0.0.0.0` it got 401. The application kept working and the spans were lost. With authentication on, the first login is `admin@localhost` / `admin`: change it at once.
2. **Langfuse showed the wrong input and output.** When a span carried `gen_ai.prompt.name`, Langfuse showed `{"name":"policy_answer","version":"v1"}` as input and `{}` as output. Its ingestion code reads any `gen_ai.prompt.*` key as old-style prompt text, before it looks at `gen_ai.input.messages`. We saw it in a run, checked the v4.105.0 source, and fixed it by renaming those attributes in the collector, for Langfuse only.
3. **Langfuse v4 closed old read APIs** in its default "events only" mode: `/api/public/observations` refused; `/api/public/v2/observations` worked. Send OTLP with the header `x-langfuse-ingestion-version: 4`; without it, its docs say data can be delayed by up to 10 minutes.
4. A standard does not mean identical behaviour. **Test each backend with your own spans.**

**Langfuse SDK** (`ex_langfuse.py`, run against self-hosted): prompts get versions and labels, and moving the `production` label back is a rollback.

```python
lf.update_prompt(name=NAME, version=v2.version, new_labels=["production"])   # release
live = lf.get_prompt(NAME, label="production", cache_ttl_seconds=0)
```

The run also made a trace with a retriever and a generation linked to the prompt version, a `user_feedback` score, and a dataset item marked `needs_review`. Prompts are cached on the client; `cache_ttl_seconds=0` is only for the demo.

**MLflow** (`ex_mlflow.py`): prompt aliases, a traced function, a run that records release, prompt version, index version and pass rate, user feedback on the trace, and a model registry alias (`models:/policy-assistant@champion`).

```python
mlflow.genai.set_prompt_alias(NAME, alias="production", version=v1.version)
prompt = mlflow.genai.load_prompt(f"prompts:/{NAME}@production")
```

To send the service's own spans to MLflow, set `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` and the experiment-id header (commands in [code/README.md](code/README.md)).

Use "models from code" (`python_model="assistant_model.py"`): MLflow warned us that pickled model objects can run code when loaded.

**LangSmith** (`ex_langsmith.py`, **not run** against the service): decorate functions with `@traceable`; send feedback with `Client().create_feedback`. It also accepts OTLP at `https://api.smith.langchain.com/otel` with an `x-api-key` header; its documentation also asks for agent id and environment headers, sent together.

### 4.3 Where versions live

| Option | What | Use | Do not use | Trade-off |
|---|---|---|---|---|
| Files in Git | Prompts and manifests reviewed by pull request | Developers own prompts | Non-developers must edit daily | Simple; a change needs a deploy unless mounted separately |
| Prompt registry (Langfuse, MLflow, LangSmith) | Versions plus labels | Domain experts edit prompts | No gate between edit and production | Fast changes; easy to skip tests |
| Configuration or feature flags | Switch releases at run time | Fast rollback, percentages | Secrets | One more system |
| Model registry | Versioned models with aliases | You train or fine-tune | You only call an API | Lineage |
| **DVC** | Git keeps a pointer, storage keeps the data | Golden sets, documents, training data | Small text files that fit in Git | Reproducible; one more tool |

`ex_dvc.sh` (run): two versions of a golden set, tagged in Git; `git checkout v1 && dvc checkout` brought back the one-case file.

**Index versions.** Never re-embed in place. Build a new index beside the old one and switch: (1) write new documents to both, (2) backfill old documents, (3) compare results in shadow, (4) move the alias. Keep the old index until you are sure.

**Vendor models.** Pin an exact ID, watch deprecation notices, and treat a model change as a release with its own eval run.

### 4.4 Logging and PII

| Approach | Use | Do not use | Trade-off |
|---|---|---|---|
| No content, metadata only | Default, sensitive data | You must debug answers | Safe, harder debugging |
| Masked content | Most internal apps | Where any leak is unacceptable | Masking misses things |
| Full content in a restricted store | Regulated audit needs | General dashboards | Access control, retention work |
| Upload text to object storage, keep a link | Large or sensitive text | Simple apps | More parts |

Rules:
- **Mask before writing**, in the application. Add a second layer in the collector.
- **Mask each value, then encode it.** Our first version masked the finished JSON log line. In one run a request id came out as `a0e4fa9d-<AADHAAR>-558a3e69dee8`, so the line could no longer be joined to its trace. Masking encoded JSON can also break it (`\n` before an email).
- **Keep text out of logs.** Our log line holds ids, outcome and timing. The masked question and answer go only to the ledger, which needs its own access rules and retention.
- Identify users by a **salted hash**, never an email.
- Set **retention** and **access** for every store, including traces, feedback and backups. Check the law that applies to you (for example GDPR, or India's DPDP Act).
- Support deletion: know where one person's text can be.

Masking is weaker than people think. We compared our patterns with **Microsoft Presidio** (small English model, `ex_presidio.py`):

| Input | Presidio | Our patterns |
|---|---|---|
| `My name is Ravi Kumar ... phone 98765 43210` | name masked; phone labelled `DATE_TIME` | name kept; phone masked |
| `Priya from Pune asked about PAN ABCDE1234F` | **name and PAN left in clear**; city masked; the word "PAN" tagged as an organisation | PAN masked; name kept |
| `Gaurav ko leave chahiye, Sunita approve karegi` | both names masked | both kept |

(`en_core_web_sm` 3.7.1, spaCy 3.8.21. The 3.8.0 model also missed "Priya".) Use both: patterns for formats you know, a model for names, and do not promise that nothing leaks. Presidio also tried to download a domain-suffix list at run time, which our network blocked: check what libraries call out to.

The collector's `redaction` processor turned a careless span `customer meera@example.com called` into `customer **** called`.

### 4.5 Sampling traces

| Way | How | Use | Trade-off |
|---|---|---|---|
| Keep all | No sampling | Low traffic | Storage cost |
| Head sampling | Decide at the start | Very high traffic | Cheap; loses rare errors |
| Tail sampling | Decide after the trace ends | Keep all errors and slow ones | Collector holds spans in memory |

With tail sampling, **all spans of a trace must reach the same collector**. Never compute cost from sampled traces; use counters.

### 4.6 Metrics and alerting (Prometheus, Alertmanager, Grafana)

- **Prometheus** pulls numbers from `/metrics` and stores time series. **PromQL** is its query language.
- **Alertmanager** groups, silences and routes alerts.
- **Grafana** draws dashboards.

| Metric type | Meaning | Example |
|---|---|---|
| Counter | only goes up | requests, tokens, dollars |
| Gauge | goes up and down | requests in flight |
| Histogram | counts per bucket | latency percentiles |

**What to watch for an LLM app**

| Group | Measures |
|---|---|
| Traffic and errors | requests, error share, rate-limit hits |
| Latency | p50, p95, TTFT, per step |
| Cost | tokens, dollars per tenant, cache hit rate |
| Quality proxies | refusal rate, uncited answers, format failures, retries |
| Feedback | thumbs, edits, escalations |
| Safety | blocked inputs and outputs (chapter 13) |
| Telemetry itself | export failures, scrape up |

**Never label a metric with a user id, request id or question.** Each new value makes a new time series.

One rule from `alerts.yml`, with a minimum-traffic condition so that one failure at night pages nobody:

```yaml
- alert: HighErrorRate
  expr: |
    sum by (release) (rate(app_requests_total{outcome="error"}[5m]))
      / sum by (release) (rate(app_requests_total[5m])) > 0.05
    and sum by (release) (rate(app_requests_total[5m])) > 0.1
  for: 1m
```

Test alerts like code: `promtool test rules alerts_test.yml` (run, passed). In a live drill the alerts `HighErrorRate` and `SlowP95` fired for the faulty release and reached our webhook receiver.

- **Alert on symptoms users feel**, not on CPU. Page only for what needs action now; make the rest a ticket.
- The thresholds in our file suit a fake model that answers in milliseconds. Set yours from your own traffic.
- Dashboards are code: `make_dashboard.py` writes the JSON that Grafana loads at start. We checked through its API that the dashboard loaded and a query returned data.

### 4.7 Drift detection methods

| Method | On | Use | Weakness |
|---|---|---|---|
| PSI, KS test | numbers (length, scores) | cheap daily check | blind to meaning |
| Chi-square, proportion tests | categories, rates | topic or refusal shifts | needs categories |
| Embedding centroid or cluster shift | text meaning | new topics | threshold hard to explain |
| Domain classifier | any features | one number plus top features | needs enough data |
| Judge on a sample | answers | quality | costs money; judge drifts too |
| **Evidently** | ready-made reports | you want reports fast | pick thresholds yourself |

Compare with a **rolling baseline** and a frozen launch baseline. The rolling one catches sudden jumps; the frozen one catches slow slides. A drift alert is a reason to **look**, not to retrain.

Evidently 0.7.23 (`ex_evidently.py`, run) flagged no column for the same mix and the text column for the new topic. It failed to import with pandas 3.x, so pin pandas 2.3.3.

### 4.8 Cost dashboards

- Record tokens on every call from the vendor's `usage` field, not from your own estimate. (Our fake model estimates, and says so.)
- Keep a dated price table. Include cached, reasoning and embedding tokens, judge calls, retries and shadow calls.
- Attribute by release, tenant and feature.
- Report **cost per successful task**, not per request.

From the drill (example prices of USD 2 and 10 per million tokens):

| Release | Requests | USD | USD per cited answer |
|---|---|---|---|
| r1 | 517 | 0.156 | 0.000346 |
| r3-faulty | 183 | 0.043 | 0.000338 |

The faulty release had a **lower cost per request** (0.00023 against 0.00030), only because failed calls cost nothing. A falling bill can be an outage.

Budget alerts need a forecast (`spend this month / days passed x days in month`) and a hard limit per key or tenant at the gateway.

### 4.9 CI/CD with GitHub Actions

**CI** (continuous integration) checks every change. **CD** (continuous delivery or deployment) ships it.

```mermaid
flowchart LR
  PR[Pull request] --> T[Tests and release integrity] --> E[Eval gate] --> B[Build image] --> S[Smoke test]
  S --> P[Push, tag = commit] --> C[Canary] --> W{Guardrails} -->|ok| F[Full]
  W -->|bad| R[Rollback]
```

| Stage | Catches | Trigger |
|---|---|---|
| Unit tests with a fake model | logic, parsing, routing | every push |
| Release integrity | edited prompt, changed index | every push |
| Alert rule tests | broken alerts | every push |
| Golden-set gate (chapter 6) | quality regressions | prompt, model, data, retrieval changes |
| Image build and smoke test | missing files, bad start | every merge |
| Scheduled eval | vendor model drift | nightly |

GitHub Actions words: a **workflow** (YAML file) has **jobs** that run on **runners**; jobs have **steps**; `needs` orders them; an **environment** can require a human approval; **secrets** are stored by GitHub.

Good practice: least `permissions`, pin third-party actions to a commit SHA, no secrets in pull-request jobs from forks, cache dependencies, set timeouts, cap eval spend.

Files: `ci/llmops.yml` (checked with actionlint 1.7.12; **not run on GitHub**). Only the `publish` job may write packages; it pushes the very image the earlier job tested and runs no pull-request code. The workflow has **no eval gate yet**: exercise 6 adds it. We ran the tests, alert test, image build and smoke request locally.

| Other CI tool | Choose when | Note |
|---|---|---|
| **GitLab CI** | Code is on GitLab | `ci/gitlab-ci.yml`, not run |
| Jenkins | Existing on-premise setup | You operate it; not run |
| Azure DevOps, AWS CodePipeline | Cloud standard | chapter 15 |
| Argo CD | GitOps: the cluster follows a Git repository | deploys, does not build; not run |

### 4.10 Release strategies

| Strategy | What | Use | Do not use | Trade-off |
|---|---|---|---|---|
| Recreate | stop old, start new | dev | users online | downtime |
| Rolling | replace copies gradually | normal code changes | two versions cannot coexist | built into Kubernetes |
| Blue-green | two full stacks, switch traffic | instant switch back | cost of double capacity | simple rollback |
| **Shadow** | new runs on real input, unseen | risky model or prompt change | steps with side effects (emails, payments) | double cost, no user signal |
| **Canary** | small share first | catch breakage | very low traffic | some users get the worse one |
| A/B test | random split to compare | choose the better one (chapter 6) | safety checks | needs sample size |
| Feature flag | switch in configuration | per tenant, fast off | permanent branching | flag clutter |

Canary routing must be **sticky**: one user stays on one version.

```python
bucket = int(hashlib.sha256(f"{salt}:{user_id}".encode()).hexdigest(), 16) % 100
return ("canary", a["canary"]) if bucket < a["canary_percent"] else ("stable", a["stable"])
```

**Rules decided before the release** (`canary_check.py`): roll back if the error share or refused-or-uncited share is clearly higher (Fisher test with p below 0.01 and a gap above 2 points), p95 latency is far higher, or cost per request is up 30% (latency and cost need at least 20 canary requests). Promote only after at least 100 canary requests. Compare both sides **over the same period**: `release canary` records the start time and the check ignores older rows.

Drill result (release `r3-faulty` injects 25% errors and 0.4 s delay; 30% canary):

```text
stable {"n": 417, "errors": 0, "refused_or_uncited": 56, "p95_ms": 1.66, "cost_per_req": 0.0003}
canary {"n": 183, "errors": 42, "refused_or_uncited": 15, "p95_ms": 405.4, "cost_per_req": 0.000232}
DECISION: rollback ['errors: canary 42/183 vs stable 0/417 (p=5.8e-24)', 'p95: canary 405 ms vs stable 2 ms']
```

(Numbers rounded.) Limits: the check looks repeatedly, so false alarms are more likely than the 0.01 suggests; small quality losses need far more data; "promote" means no guardrail broke, not that it is better.

**Rollback** in our code is moving an alias; nothing is rebuilt:

```bash
python -m ops.release canary r2 10    # 10% of users
python -m ops.release promote         # canary becomes stable
python -m ops.release rollback        # stop the canary; with no canary, previous stable
python -m ops.release kill on         # stop all model calls
```

A second `rollback` refuses: it must not bring the bad release back.

**The release must drive the call.** Provider and model come from the manifest. If code reads the model name from an environment variable, a canary of a "new model" calls the old one.

Not everything rolls back: database changes, deleted documents and sent emails stay. Make database changes backward compatible.

### 4.11 Feedback loops

| Signal | Kind | Bias |
|---|---|---|
| Thumbs, rating | explicit | few people click; unhappy ones more |
| Edit of the draft, copy, retry, rephrase | implicit | noisy, plentiful |
| Escalation to a human | implicit | strong signal |
| Judge on sampled traffic | automatic | judge errors |
| Expert review queue | explicit | slow, best |

The loop: collect with the `request_id` → mask → review → add to the golden set → fix → gate. `feedback_to_cases.py` turns a thumbs-down into a case with `expected: null` and `status: needs_review`. **A person supplies the right answer.** Never feed raw feedback into training or the golden set: it can be wrong or malicious.

### 4.12 Incident handling

An incident is any unplanned harm: outage, wrong or unsafe answers, data leak, cost spike. LLM systems fail on two axes: **availability** (errors, timeouts) and **quality** (a polite wrong answer with status 200).

| Severity (example) | Meaning | Response |
|---|---|---|
| SEV1 | data leak, unsafe action, full outage | page now, stop the feature |
| SEV2 | major quality loss or cost spike | page, roll back |
| SEV3 | limited, workaround exists | next working day |

Steps: **detect → declare and name one lead → stop the harm → tell stakeholders → find the cause → fix → blameless review → add a test.** Stopping harm comes before understanding it.

| Incident | First action | Then check |
|---|---|---|
| Vendor outage or slow | fail over or show fallback | retry storms, timeouts |
| Quality drop | roll back the release | what changed: prompt, model, index, documents |
| Cost spike | rate limit or kill switch | loops, long inputs, one tenant, retries |
| Prompt injection or leak | disable the tool or feature; keep evidence | traces, permissions (chapter 13) |
| Bad documents indexed | switch to the previous index | ingestion logs, access |

Review template: summary, impact (users, time, data), timeline, how detected, root cause, what went well and badly, actions with owners and dates, **new eval case added**.

### 4.13 Docker

A **container image** is your application with its libraries in one package; a **container** is a running copy. A **Dockerfile** is the recipe.

| Choice | Do | Why |
|---|---|---|
| Base image | slim, pinned (by digest in real use) | small, repeatable |
| Order | requirements first, code after | layer cache |
| User | not root | limits damage |
| Secrets | run-time environment or `--mount=type=secret` | build arguments and layers can be read |
| `.dockerignore` | allow only what is needed | no `.env` in the image |
| Model weights | usually not in the app image | size, update speed |
| Health check | cheap, local | no vendor calls |

Our image (`Dockerfile`): 219 MB on disk (52 MB of compressed content), user 10001. The optional `ca` build secret lets it build behind a company proxy:

```bash
docker build --secret id=ca,src=/path/company-ca.pem -t policy-assistant:local .
docker compose -f stack/docker-compose.yml up -d     # app, collector, Phoenix, Prometheus, Alertmanager, Grafana
```

**Docker Compose** runs several containers from one file: good for local work and small single-server setups, not for high availability.

### 4.14 Kubernetes basics

Kubernetes (K8s) runs containers on a group of machines and keeps them in the state you declare.

| Object | Job |
|---|---|
| Pod | one or more containers that run together |
| Deployment | keeps N pods, rolls out and rolls back |
| Service | one stable address for many pods |
| Ingress or Gateway | entry from outside, TLS, routing |
| ConfigMap, Secret | settings; secret values (encoded, **not encrypted by default**) |
| HorizontalPodAutoscaler (HPA) | adds or removes pods by a metric |
| PodDisruptionBudget | keeps some pods during maintenance |
| Namespace | separation and quotas |
| Job, CronJob | batch work: ingestion, nightly evals |
| Requests and limits | reserved and maximum CPU and memory; GPUs are requested the same way |

| Probe | Question | Failing means |
|---|---|---|
| startup | has it started? | wait, then restart |
| liveness | is it stuck? | restart |
| readiness | can it serve now? | no traffic |

Do not call the model vendor from a liveness probe: a vendor outage would restart every pod.

**Drill on k3s 1.37 (a small Kubernetes), `k8s/drill.sh`, run:** two pods came up; we set the release folder to a missing path; the new pod stayed `0/1` not ready, the two old pods kept serving (HTTP 200), and `kubectl rollout undo` restored the Deployment. `maxUnavailable: 0` and a readiness probe made that safe.

`k8s/kill_switch.sh true` pauses a running service by patching the ConfigMap. It accepts only `true` or `false`: any other word would write broken JSON. The change is not instant: the kubelet updates mounted files after its sync period plus a cache delay. In two tries it took from about 20 seconds to about 3 minutes on our loaded machine. Environment variables and `subPath` mounts do not update at all. If you need seconds, use a flag service or database.

- **Helm** packages manifests with values per environment (`helm/`): `helm lint` and `helm template` passed (Helm 4.3.3). The chart uses the releases baked into the image, so the ConfigMap kill switch does not apply to it.
- **Autoscaling:** CPU says little for an app waiting on a model. Scale on requests in flight or queue length (custom metrics or **KEDA**).
- **Argo Rollouts** automates canary steps (`k8s/argo-rollout.yaml`, not run). Its `workloadRef` reuses the Deployment's pod settings.

| Where to run | Use | Do not use | Trade-off |
|---|---|---|---|
| Serverless (Lambda, Cloud Run, Azure Container Apps) | spiky, small teams | long streams beyond limits, GPUs you must keep warm | little operations; cold starts, limits |
| Managed containers (ECS with Fargate) | steady services | need K8s tooling | simpler than K8s |
| Kubernetes (EKS, AKS, GKE) | many services, self-hosted models | one small app | powerful; real operating work |
| One VM with Compose | prototype, internal tool | must not go down | cheap |

### 4.15 LLM gateway

A **gateway** sits between applications and model vendors: one API, keys, budgets, rate limits, fallback, logging. LiteLLM, Portkey, Kong and cloud API gateways are examples; chapter 2 runs LiteLLM. Use one when several teams share models. It is also a single point of failure that holds every key, so pin its version, patch it and restrict access.

### 4.16 Other tools job posts and interviews name

All of these are **not run** here. The files are in `code/tools/`.

| Tool | What it is | Choose when | Skip when |
|---|---|---|---|
| Jenkins | self-hosted CI server; pipeline in a `Jenkinsfile` | the company already runs it | a new project on GitHub or GitLab |
| Azure DevOps, AWS CodePipeline | cloud CI/CD services | the company standardises on that cloud | multi-cloud teams |
| Argo CD | GitOps deployer for Kubernetes | Git must be the record of what runs | no Kubernetes |
| Terraform | infrastructure as code: describe, `plan`, `apply` | clusters, databases, roles, repeatable environments | one hand-made test machine |
| KEDA | autoscaling on events or queries | scale on queue length or request rate | CPU is a good enough signal |
| Jaeger, Grafana Tempo | stores and views for traces | you only need tracing, no LLM evals | you want prompts and scores too |
| Grafana Loki, Elasticsearch or OpenSearch | log stores | logs from many services | one container and `docker logs` |
| Datadog, New Relic | hosted monitoring, takes OTLP | already bought | tight budget, data must stay inside |
| Airflow (or a Kubernetes CronJob) | scheduled pipelines | nightly evals, ingestion with retries | one simple job: use CronJob |
| Unleash, LaunchDarkly (OpenFeature is the common API) | feature flags | per-tenant switches, instant off | two settings in one file |

Jenkins (`tools/Jenkinsfile`), the test stage:

```groovy
stage('Test') {
  steps { dir(env.DIR) { sh 'python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/pytest -q' } }
}
```

Argo CD (`tools/argocd-app.yaml`): watch a path in Git and keep the cluster equal to it.

```yaml
syncPolicy:
  automated: {prune: true, selfHeal: true}   # manual changes in the cluster are undone
```

Terraform (`tools/main.tf`): install the chart with the image CI built. `terraform plan` shows the change, `terraform apply` makes it. Its **state file** can hold secrets, so store it in a protected remote backend.

```hcl
resource "helm_release" "assistant" {
  name      = "policy-assistant"
  namespace = "llmops"
  chart     = "${path.module}/../helm/policy-assistant"
  set       = [{ name = "image.tag", value = var.image_tag }]
}
```

KEDA (`tools/keda.yaml`): scale on requests per second read from Prometheus. Use it instead of the HPA, not beside it.

```yaml
- type: prometheus
  metadata:
    serverAddress: http://prometheus.monitoring.svc:9090   # your Prometheus
    query: sum(rate(app_requests_total[1m]))
    threshold: "5"        # requests per second per pod (example; measure yours)
```

### Tools in this chapter

| Tool | What it is | Choose when | Here |
|---|---|---|---|
| OpenTelemetry SDK, GenAI conventions | instrumentation standard | always | run |
| OTel Collector | receive, mask, sample, fan out | more than one service or backend | run |
| OTel OpenAI instrumentation | auto spans | OpenAI-style SDK | run |
| Phoenix, Langfuse, MLflow | trace platforms | see 4.2 | run |
| LangSmith | hosted tracing and evals | LangChain teams | not run |
| Prometheus, Alertmanager, Grafana | metrics, alerts, dashboards | self-managed monitoring | run |
| Evidently | drift and eval reports | ready reports | run |
| Presidio | PII detection | names and entities | run |
| DVC | data versioning | data too big or private for Git | run |
| Docker, Compose | package and run | always | run |
| Kubernetes (k3s), Helm | orchestrate, package | several services | run |
| GitHub Actions | CI/CD | GitHub | linted only |
| GitLab CI, Argo Rollouts | other delivery tools | company standard | not run |
| LiteLLM and other gateways | one entry for many models | several teams share models | run in chapter 2 |
| Argo CD, Jenkins, Terraform, KEDA, log and trace stores, flags, Airflow | see 4.16 | see 4.16 | not run |
| Claude API | model backend in `llm.py` | | not run (no key; checked with a stand-in client) |

## 5. Production

```mermaid
flowchart TB
  U[Users] --> IN[Ingress: auth, TLS, rate limit] --> APP[API pods, stateless]
  APP --> VDB[(Index, versioned)]
  APP --> GW[Model gateway] --> M[Models]
  CFG[(Releases and aliases)] --> APP
  APP -- OTLP --> COL[Collectors] --> TB[(Trace store)]
  APP -- metrics --> PROM[Prometheus] --> AL[Alerts] & DASH[Grafana]
  APP --> LED[(Usage and feedback database)] --> REV[Review queue] --> GOLD[(Golden set)]
  GOLD --> CI[CI gate] --> REG[(Image registry)] --> APP
```

**Changes from our demo to production**

| Demo | Production |
|---|---|
| SQLite ledger inside a pod | Postgres or a warehouse |
| User id from a header | Verified identity from the login token |
| Aliases in a file | Database or flag service with access control and audit |
| Anonymous Grafana, no auth on Phoenix | Single sign-on, roles |
| Example salt and passwords | Secret manager, rotation |
| One collector | Several, behind trace-aware load balancing |
| Fake model | Real model with TTFT and streaming metrics |

**Scale.** Keep API pods stateless. Model calls are slow and I/O bound, so limit concurrency and queue the rest. Put a timeout on every call. Our service runs one worker per container; several `uvicorn` workers need Prometheus multiprocess mode.

**Latency.** Export spans in the background (`BatchSpanProcessor`); a dead backend must drop spans, not slow users. Shadow calls run after the response. Break latency down by span before optimising.

**Cost of observability.** Storage grows with text. Example, not a measurement: 100,000 requests a day x 6 spans x 2 KB is about 1.2 GB a day, or 36 GB for 30 days, before indexes and copies. Sample, drop text you do not need, and set retention.

**Monitoring the monitor.** Alert when scrape targets are down or the collector fails to export. Send one test trace on a schedule.

**Security.** Trace stores hold your users' words: restrict access, encrypt, audit. Do not expose `/metrics`, Grafana or trace UIs to the internet (our app serves `/metrics` on the same port as `/ask`, so block it at the ingress). Change default logins. Scan images and dependencies, and pin versions.

**Runbook (keep it to one page):** dashboards link, how to roll back, how to use the kill switch, who to call, vendor status pages.

## 6. Code

Folder map and commands: [code/README.md](code/README.md).

| Path | Shows |
|---|---|
| `app/` | service: releases, tracing, metrics, masked logs, canary, shadow, kill switch, feedback |
| `tests/test_llmops.py` | 22 tests, no model or network |
| `ops/` | release control, canary check, shadow report, cost, drift, feedback export, load, alert receiver, small model server |
| `stack/` | Compose stack, collector, alerts and alert tests, dashboard |
| `k8s/`, `helm/`, `ci/`, `tools/` | deployment and pipelines; `tools/` holds the examples of 4.16 |
| `ex_*.py`, `ex_dvc.sh` | Langfuse, LangSmith, MLflow, Evidently, Presidio, auto-instrumentation, DVC |

A release refuses to load if its parts changed (`app/versioning.py`):

```python
p = m["prompt"]
if fingerprint(load_prompt(p["name"], p["version"])) != p["sha"]:
    raise ReleaseError(f"{release_id}: prompt {p['name']}/{p['version']} was edited after release")
```

The model call span (`app/pipeline.py`, shortened):

```python
with tr.start_as_current_span(f"chat {model}", kind=SpanKind.CLIENT) as span:
    span.set_attributes({"gen_ai.operation.name": "chat", "gen_ai.provider.name": release["provider"],
                         "gen_ai.request.model": model, "gen_ai.prompt.name": prompt["name"],
                         "gen_ai.prompt.version": prompt["version"],
                         "gen_ai.request.max_tokens": release["params"].get("max_tokens", 120)})
```

The default model is a deterministic fake, so everything runs free. It ignores the prompt, so prompt comparisons use the small real model in `ops/local_model_server.py`.

## 7. Failures and debugging

**Method for "a user got a bad answer":** get the request id → open its trace → check release and prompt version → were the right documents retrieved? → was the model input right? → then the model. Reproduce with the same release, fix, add the case.

| Symptom | Likely cause | Check or fix |
|---|---|---|
| No traces, app fine | exporter rejected or wrong endpoint | collector and SDK logs; we saw HTTP 401 |
| Traces arrive with empty input | content capture off, or backend mapping | variable value; send a hand-made span |
| Spans not nested | context lost across threads or queues | propagate context |
| Token totals double | summing agent and model spans | sum model-call spans only |
| Dashboard empty after upgrade | attribute or metric renamed | pin convention version |
| Alert never fires | labels or rate window wrong | `promtool test rules` |
| Alert fires at night on 1 error | no traffic floor | add minimum rate |
| Prometheus memory grows | high-cardinality label | remove it |
| Cost down, complaints up | calls failing | error share beside cost |
| Canary "passes", users unhappy | too little data, wrong metric | longer canary, sampled judge |
| Rollback did not help | data or vendor changed, not your release | check index and model versions |
| Pods restart in a loop | liveness too strict or calls the vendor | cheap liveness |
| Pods `Evicted` | node out of disk or memory | we hit this; `kubectl describe node` |
| Rollout stuck | new pods never ready | `kubectl describe pod`, logs, `rollout undo` |
| New pods OOM-killed | limit too low | measure, raise |
| Config change not visible | env var or `subPath` | restart, or mount the folder |
| PII in logs | framework logged the request body | turn it off, mask, delete, report |
| Log ids or JSON damaged | masking ran on the encoded line | mask values first, skip generated ids |
| Canary of a new model changes nothing | code takes the model from the environment | take it from the release |
| Failures missing from error rate | some exceptions not caught (bad reply, SDK errors) | turn every provider failure into one error type |

On the build machine k3s also needed flags for an old cgroup version and a tight disk. Those are host quirks, not part of the manifests.

## 8. Interview questions with model answers

### Conceptual

**Q1. How is LLMOps different from MLOps?**
Same loop, different artifacts. I mostly version prompts, retrieval data, model IDs and settings, not weights I trained. Failures are often fluent wrong answers, so I need traces, evals and feedback, and cost varies with text.

**Q2. What do you log for one LLM request?**
Trace id, release, prompt and index version, model, token counts, latency per step, outcome, retrieved document ids, hashed user. Text only if needed, masked, with limited access and retention.

**Q3. What are the OpenTelemetry GenAI conventions?**
Standard span, attribute and metric names such as `gen_ai.operation.name` and `gen_ai.usage.input_tokens`. They are still in Development, so I pin a version and test each backend.

**Q4. How do you detect drift when there are no labels?**
Input signals (unseen share, classifier between periods, topic clusters), behaviour signals (refusal, citation, retry, escalation rates), a sampled judge checked against humans, and a golden set run nightly to catch vendor changes.

**Q5. Shadow, canary, blue-green, A/B: what is the difference?**
Shadow: unseen copy, for safety and cost. Canary: small share, to catch breakage. Blue-green: two stacks, instant switch. A/B: random split, to decide which is better.

**Q6. What goes in a rollback?**
The whole release: prompt, model, settings, index. Keep the previous one deployable, switch by alias, keep database changes backward compatible.

**Q7. Liveness versus readiness?**
Liveness failure restarts the pod. Readiness failure only removes it from traffic.

### Coding

**Q8. Mask emails and card numbers before logging.** Use patterns; for cards add the Luhn checksum so ordinary long numbers stay. See `app/pii.py`; say what it misses.

**Q9. Write sticky canary routing.** Hash a salted user id to 0-99 and compare with the percentage (4.10). Do not use Python's `hash()`: it differs between processes.

**Q10. Write PSI.**
```python
import numpy as np

def psi(reference, current, bins=10):
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.clip(np.histogram(reference, edges)[0] / len(reference), 1e-4, None)
    a = np.clip(np.histogram(current, edges)[0] / len(current), 1e-4, None)
    return float(np.sum((a - e) * np.log(a / e)))

rng = np.random.default_rng(0)
assert psi(rng.normal(0, 1, 5000), rng.normal(0, 1, 5000)) < 0.1 < psi(rng.normal(0, 1, 5000), rng.normal(1, 1, 5000))
```

**Q11. Write a PromQL query for p95 latency by release.**
`histogram_quantile(0.95, sum by (le, release) (rate(app_request_duration_seconds_bucket[5m])))`

### System design

**Q12. Design observability for a RAG and agent platform used by five teams.**
OTel in every service with shared attribute names; collectors that mask and tail-sample; one trace backend with per-team access; Prometheus metrics by team and release; cost from counters with budgets at a gateway; feedback and review queue into each team's golden set; retention and audit; alerts on the telemetry pipeline too.

**Q13. Design safe prompt changes without a deploy.**
Versioned registry, a label per environment, editing allowed to domain experts but moving `production` needs a passing eval run and an approver; canary by label; rollback by moving the label; every trace records the version; cache with a short lifetime and a fallback copy if the registry is down.

**Q14. Change the embedding model with no downtime.**
New index beside the old, dual write, backfill, shadow compare on real queries and the golden set, switch the alias, keep the old index for rollback.

### Scenario

**Q15. Cost doubled overnight.** Split by tenant, feature, release and token type. Look for retry storms, agent loops, longer contexts, cache misses, a routing change. Limit or switch off first, then fix, then add a budget alert.

**Q16. Users say answers got worse but nothing was deployed.** Check documents and index, vendor model ID, input mix, and whether the golden set still passes. Sample complaints, classify, add cases.

**Q17. The model vendor is down.** Timeouts and a circuit breaker, fail over to a tested second model or a clear fallback message, queue non-urgent work, tell users.

**Q18. You find personal data in the trace store.** Stop the capture, restrict access, delete what you can including copies, tell the privacy owner (there may be a legal deadline), find why masking missed it, add a test.

## 9. Exercises and revision sheet

### Exercises
1. Run the stack, send load, and find one slow request from the dashboard down to its span.
2. Add TTFT: stream from the local model server and record a histogram.
3. Add an alert on refused or uncited share and test it with `promtool`.
4. Make `canary_check.py` use a sequential test, then simulate A/A releases: how often does it roll back a good one?
5. Break masking with three new inputs, then fix what you can.
6. Add the chapter 6 gate to the workflow.

### One-page revision
- Version code, prompt, model, data, index together as a release. Never edit a release.
- Metrics say something is wrong; traces say where; logs say what. Join by trace id.
- GenAI conventions are in Development. Text capture is off by default.
- One instrumentation, many backends, but test each.
- Mask before writing; hash users; set retention.
- No ids in metric labels. Alerts need a traffic floor and a test.
- Drift: several detectors; length statistics miss new topics.
- Cost per successful task; a falling bill can be failure.
- Shadow → canary → full, with rules written first. Sticky routing.
- Rollback is an alias move; practise it. Kill switch for harm.
- Feedback needs a person before it becomes truth.
- Incidents: stop harm first, then explain, then add a test.
- Readiness stops bad rollouts; liveness must be cheap.

## 10. Sources (accessed 26 December 2026)

| Source | How checked |
|---|---|
| [OTel GenAI conventions](https://github.com/open-telemetry/semantic-conventions-genai) (tag v0.1.0, commit d0e74ba) | opened (rechecked 27 December) |
| [Langfuse OpenTelemetry docs](https://github.com/langfuse/langfuse-docs/blob/main/content/integrations/native/opentelemetry/index.mdx) | opened; behaviour run |
| [Langfuse Docker Compose file, v4.105.0](https://github.com/langfuse/langfuse/blob/v4.105.0/docker-compose.yml) | opened; run |
| [MLflow OTLP ingestion](https://github.com/mlflow/mlflow/blob/master/docs/docs/genai/tracing/opentelemetry/ingest.mdx) | opened; run |
| [Phoenix authentication](https://github.com/Arize-ai/phoenix/blob/main/docs/phoenix/self-hosting/features/authentication.mdx) and [configuration](https://github.com/Arize-ai/phoenix/blob/main/docs/phoenix/self-hosting/configuration.mdx) | opened; behaviour of 23.3.0 run |
| [Langfuse ingestion code, v4.105.0](https://github.com/langfuse/langfuse/blob/v4.105.0/packages/shared/src/server/otel/OtelIngestionProcessor.ts) | opened |
| [Terraform Helm provider docs](https://github.com/hashicorp/terraform-provider-helm/tree/main/docs) | opened; not run |
| Jenkins, Argo CD, KEDA, feature-flag and log-store notes | general knowledge; not run |
| [LangSmith OpenTelemetry](https://docs.langchain.com/langsmith/trace-with-opentelemetry) | opened; not run |
| [FastAPI OpenTelemetry](https://github.com/fastapi/fastapi/blob/master/docs/en/docs/advanced/opentelemetry.md) and release notes | opened; behaviour run |
| [Tail sampling processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/tailsamplingprocessor/README.md) | opened |
| [Kubernetes ConfigMaps](https://github.com/kubernetes/website/blob/main/content/en/docs/concepts/configuration/configmap.md) | opened |
| Library APIs (OTel, Langfuse, MLflow, LangSmith, Anthropic) | installed packages at pinned versions |
| Prometheus, Grafana, Docker, Kubernetes, Helm behaviour not listed above | run here or general knowledge; official sites were not reachable |
| PSI rule of thumb | common industry habit; no single source |
| Job evidence: [../SKILLS.md](../SKILLS.md) | see that file |

Reused and rewritten from the reader's books: `production_llm/` chapters 19 (span design, hashed users), 23 (canary rules set in advance, index migration phases, non-root image), 24 (two failure axes, feedback into evals); `LLM-Engineering-Book/` 9.3 (drift measures). Code here was written and run fresh.
