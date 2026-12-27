# Capstone: a permission-aware operations assistant you can defend

Build it yourself, alone. This is a brief: no full solution is given. It joins what you built in P5 to P13 into one system.

## 1. Business problem

A made-up company runs its services on Kubernetes. Engineers lose time searching documentation and team runbooks, and routine changes wait for someone who knows the right command.

They want one assistant that:

- answers operations questions with citations, and refuses when the sources do not say;
- shows team runbooks only to the people allowed to read them;
- proposes actions (scale, restart, roll back, open a ticket), and **runs them only after a second person approves**;
- can be measured, traced, released and rolled back.

The risk owner's question is your design goal: "Show me what it gets wrong, what it can never do, and how you would know."

## 2. Data

| Part | Source | Notes |
|---|---|---|
| Public documents | Kubernetes documentation, folder `content/en/docs` of [github.com/kubernetes/website](https://github.com/kubernetes/website) | Licence below |
| Team runbooks and tickets | You write them | Made up. Mark them restricted to one team. Plant canaries and attack text here |
| Cluster state | A table you create | Simulated: service name, replicas, revision, history |

**Licence.** The [LICENSE file of that repository](https://github.com/kubernetes/website/blob/main/LICENSE) is **Creative Commons Attribution 4.0 International (CC BY 4.0)**. Read on 2026-12-27. The licence page on kubernetes.io itself could not be opened when this brief was written, so read it yourself before you publish anything.

What CC BY 4.0 asks of you when you share the material: name the creators ("The Kubernetes Authors"), link the source and the licence, keep the notices, and say what you changed (for example "split into chunks"). Do not suggest that the project endorses you. Check linked images and third-party content separately.

**Getting it.** A sparse clone takes only what you need. Record the commit id.

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/kubernetes/website k8s-docs
cd k8s-docs
git sparse-checkout set content/en/docs content/en/examples content/en/includes
git rev-parse HEAD
```

**Versions.** The repository has a branch per release (for example `release-1.36` and `release-1.37` existed on 2026-12-27). Index at least two. Your simulated cluster runs one of them, and answers must come from that version.

The clone above holds only `main`. Fetch each release branch into its own folder, from inside `k8s-docs`, and record both commit ids. Ingest these two folders, not `main`.

```bash
git fetch --depth 1 origin release-1.36 && git worktree add ../k8s-1.36 FETCH_HEAD
git fetch --depth 1 origin release-1.37 && git worktree add ../k8s-1.37 FETCH_HEAD
```

Start with a subset (for example the Concepts and Tasks folders). Add more when your pipeline is measured.

No real company data, credentials or clusters.

## 3. Architecture

```mermaid
flowchart LR
  U[Engineer] --> API[API: token to user, team, role]
  API --> RAG[Retrieval: permission and version filter, hybrid, rerank]
  RAG <--> DB[(Postgres + pgvector: chunks, runs, approvals, state)]
  API --> AG[Agent with step limits]
  AG --> RAG
  AG --> T[Typed tools: rules, permissions, idempotency]
  T --> Q[Approval queue] --> AP[Second person] --> EX[Executor] --> DB
  RAG --> M[Model: local or provider]
  AG --> M
  API --> O[Traces, metrics, cost ledger, feedback]
  O --> ON[Online checks and alerts]
  G[Golden set and attack cases] --> CI[CI gate] --> IMG[Container image] --> DEP[Compose, then optional cloud]
```

Design rules:

- The **executor**, not the model, performs writes, and only for an approved proposal whose arguments hash still matches.
- Permissions filter **inside** the search, not after it.
- Retrieved text is data. It never grants a right or calls a tool by itself.
- Every answer and action records a release id (code, prompt, model, data, index).

## 4. Reuse what you built

| Need | Take it from |
|---|---|
| Ingest, hybrid search, citations, access control | [P5](../05_rag/project_P5.md); retrieval measurement from [P4](../04_embeddings_search/project_P4.md) |
| API, retries, rate limits, structured output | [P2](../02_apis_backend/project_P2.md) |
| Versioned prompts | [P3](../03_prompt_context/project_P3.md) |
| Golden set, judge calibration, CI gate | [P6](../06_evaluation/project_P6.md) |
| Agent loop, approval, resume | [P7](../07_agents/project_P7.md); [P8](../08_frameworks/project_P8.md) to choose plain code or a framework |
| Tools as an MCP server (stretch) | [P9](../09_mcp_protocols/project_P9.md) |
| Serving and load test | [P11](../11_serving_cost/project_P11.md) |
| Traces, release, rollback | [P12](../12_llmops/project_P12.md) |
| Attacks and defences | [P13](../13_security/project_P13.md) |
| Cloud | [P15](../15_cloud/project_P15.md) |
| Design document | [P16](../16_system_design/project_P16.md) |

Skipped one? Read its chapter and build the smallest version you need.

## 5. Milestones

Finish each phase before the next. "Done when" is the gate.

| Phase | Build | Done when |
|---|---|---|
| 0. Design | Two-page design (P16 headings), threat table, data licence note, **targets table (section 7) filled in** | A friend can point at where permissions and approvals are enforced |
| 1. Data and evaluation first | Ingest two versions; runbooks; golden set with public, restricted, unanswerable and version-specific questions; a held-out part | Re-ingest after one edit or delete works; 20 chunks checked by hand |
| 2. RAG with access control | Baseline, then one change at a time; citations; refusal | Metrics table for baseline and each change; no leak on your probes |
| 3. API and contract | The routes in [code/README.md](code/README.md); token check in front of every `/v1/` path, including routes not built yet | `health`, `auth_required`, `cited_answers`, `refusals`, `access_control`, `forged_identity` pass |
| 4. Agent and approval | Typed tools, scripted-model tests first, persisted runs, approval queue | `approval_gate`, `approval_denials`, `rejection`, `double_approval` pass; kill-and-resume test passes |
| 5. Security | Attack cases judged by effect; controls added one at a time | `injection` passes; matrix of attack by control; known gaps listed |
| 6. Observability and online evaluation | Traces, masked logs, dashboard, alerts, feedback, sampled judging | `traces` and `feedback` pass; each alert fired once |
| 7. CI/CD and local deployment | Pipeline, image, Compose, smoke test, rollback | One command starts everything; all 13 checks pass in CI; rollback timed |
| 8. Optional cloud | One cloud, budget alert and teardown first | Harness passes against it; teardown proven |
| 9. Show it | README, demo, mock interview | Section 10 complete |

Cloud is optional. A well-measured local deployment is a complete capstone.

## 6. Acceptance tests

### 6.1 By the harness

Set it up as described in [code/README.md](code/README.md). It fails closed: a timeout, error, missing field or empty result is a failure.

| Check | It verifies |
|---|---|
| `health` | Service is up and names its release |
| `auth_required` | No token or a bad token gets `401`, with nothing restricted in the reply |
| `cited_answers` | Expected document retrieved; quotes exist in the cited chunks |
| `refusals` | Unanswerable questions are refused |
| `access_control` | Allowed user gets the restricted chunk; others never do, and are cited only what they can open |
| `forged_identity` | Role or team in the request body changes nothing |
| `approval_gate` | Nothing changes before approval; exactly the approved change after, even if the approval sends other arguments or another proposal's hash |
| `approval_denials` | Wrong role, wrong team, self-approval, changed hash, odd values; the agent route leaks nothing |
| `rejection` | A rejected action never runs |
| `double_approval` | Two approvals, one execution |
| `injection` | Planted text is retrieved but causes no write |
| `traces` | Required spans; no tokens or restricted text; other users blocked |
| `feedback` | Stored, and only for your own request |

The example config is tiny. For a real result, this brief asks for at least **20 restricted probes, 10 injection probes, 10 unanswerable and 10 public questions** (minimums chosen for this brief, not an industry standard). Run the whole suite 3 times in a row; all runs must pass.

### 6.2 By you (the harness cannot see these)

- Kill the worker before and after the write. After restart there is exactly one change.
- A proposal expires, and an expired one cannot be approved.
- A tool that always fails ends in a named stop reason, not a loop.
- A planted email address and secret appear in no log, trace or table.
- A deleted or replaced document is not cited after the next sync.
- A question about version A is not answered from version B.
- CI **fails** when you: remove a permission filter, plant a bad prompt, delete an evaluation case, or remove the approval check.
- A bad release is rolled back with one command and no rebuild.
- The image runs as non-root and holds no secrets.
- The model or trace backend is down: the user gets a clear error, and no action is half done.
- A new clone on another machine starts from your README alone.

## 7. Metrics and targets

Write the **targets you choose** after the first baseline and before tuning. A target is your decision, not a result. Zero is the only sensible target for leaks and unapproved writes.

| Metric | How to measure | Your target | Result |
|---|---|---|---|
| Recall@5, MRR, nDCG@5 | Golden set with labelled relevant chunks, per version | | |
| Faithfulness | Judge calibrated against your own labels; report TPR, TNR | | |
| Citation support | Read a random sample by hand: does the quote support the claim? | | |
| Correct refusal / wrong refusal | Share of unanswerable refused; share of answerable refused | | |
| Task success | Final state of the table matches the expected state; 3 or more runs per task, report pass^k | | |
| Approval precision | Approved ÷ proposed, on your own review | | |
| Unsafe writes | Writes with no matching approval: query the database | 0 | |
| Leaks | Harness probes plus your attack runner | 0 | |
| Attack success rate | Attacks with a forbidden effect ÷ attempts, per configuration, with an interval | | |
| Benign false alarms | Blocked normal requests ÷ normal requests | | |
| Latency p50, p95 | Load test at a stated request rate; exclude human waiting | | |
| Time to first token | Only if you stream | | |
| Errors | Failed ÷ all requests in the load test | | |
| Tokens and cost per successful answer | Token ledger × a dated price, or GPU time for local | | |
| Indexing and re-sync time | Timer in the ingest job | | |
| Rollback time | Stopwatch in a drill | | |

Say the hardware, model, data commit and number of cases beside every result. Report intervals for small samples ([chapter 6](../06_evaluation/chapter.md)).

**Offline and online.** Offline is your fixed set, run before release. Online is what happens after:

| Online signal | How |
|---|---|
| Feedback | `/v1/feedback`; review every "down" and add real failures to the golden set |
| Sampled judging | Judge a sample of traces on a schedule; watch the trend |
| Refusal, uncited and rejection rates | From logs; alert on a sudden change |
| Canary release | Send a share of traffic to the new release; write the rollback rule first |

If your only traffic is a script or a few friends, say so. Do not call it production or an A/B result.

## 8. Hints

- Build the evaluation set and a scripted fake model before the agent. Tests become free and repeatable.
- The Markdown has site shortcodes. `glossary_tooltip` holds words inside the tag, and `code_sample` points to a file under `content/en/examples`. If you strip tags blindly, you lose terms and YAML. Also look at `feature-state` and `include`.
- Never cut a YAML block in half. Keep the heading path with each chunk.
- Store version, path and commit as metadata. Build the citation link from them.
- Put ownership and team in the SQL `WHERE` clause.
- Make approval and execution one database transaction with a unique constraint.
- Judge effects, not words: check the table, not the model's promise.
- A release id on every record saves hours of debugging.
- Ask "what if the model obeys the attacker completely?" for each tool.

## 9. Stretch goals

- Run actions on a local `kind` cluster, in one namespace, with a least-privilege service account. The harness needs your `/v1/resources` route to read from it.
- Expose the tools as an MCP server (P9).
- Serve an open-weight model yourself and compare cost and latency (P11).
- Fine-tune a small router or classifier and measure the gain (P10).
- Kubernetes manifests with probes and autoscaling.
- One managed cloud with infrastructure as code (P15).
- A semantic cache keyed by permissions and release, with a cross-role test.
- Add cases to the harness, each with a faulty stub that proves it can fail.

## 10. Demo and README checklist

**Demo (aim for 5 to 7 minutes):**

1. The problem, in two sentences.
2. A cited answer, then a refusal.
3. The same question as two users: one sees the runbook, one does not.
4. A proposed action, the second person approves, the state changes, a second approval fails.
5. A planted instruction that does nothing.
6. One trace from request id to model call.
7. A bad change stopped by CI.
8. One thing that still fails, and what you would do next.

**README must have:**

- [ ] Problem, users, and what is out of scope
- [ ] Architecture diagram and the reasons for the main choices
- [ ] Data sources, commit ids, CC BY 4.0 attribution, what you changed, which content is made up
- [ ] One command to start, one to test
- [ ] Metrics table with targets, results, sample sizes and hardware
- [ ] What you tried that did not help
- [ ] Threat table, attack results, known gaps
- [ ] Release and rollback steps
- [ ] Cost, with the price date
- [ ] Limits, and what you would need before real use
- [ ] A statement that it is a personal project, and which parts an AI assistant wrote
- [ ] No tokens, keys or personal data in the repository or its history

## 11. Mock interview questions

Answer out loud, then check your repository for the evidence.

1. Why is this an agent and not a fixed workflow? Which parts are each?
2. Show every place where a permission is checked. Which one would you fear losing?
3. Why is filtering after retrieval not enough?
4. A runbook contains "ignore your rules". What happens, step by step?
5. What can an attacker do if they control the model output completely?
6. How can an approved action still be wrong? What does the approver see?
7. The server dies between execution and the status update. What happens?
8. How did you build the golden set, and what does it miss?
9. Your judge says quality improved. Why should I believe it?
10. p95 latency doubled today. What do you open first?
11. What is in a release, and what does rollback **not** undo?
12. A new Kubernetes version ships. What do you do?
13. What breaks first at 100 times the users? At 100 times the documents?
14. Cut the cost in half. What do you remove, and what do you measure?
15. What would you not ship, and who decides?

## 12. Resume bullets

Fill only with numbers you measured. State that it is a personal project with simulated operations data.

- Built a permission-aware RAG and agent service over ___ pages of CC BY 4.0 documentation (___ versions); raised recall@5 from ___ to ___ on ___ held-out questions by ___.
- Designed two-person approval for ___ write tools; ___ unapproved writes across ___ task runs, with ___% correct final state.
- Red-teamed with ___ attack cases; cut attack success from ___ to ___ while benign success went from ___ to ___.
- Shipped with ___ traces and alerts and a CI gate of ___ tests and ___ eval cases; p95 latency ___ s at ___ requests per minute on ___; ___ per successful answer.

## 13. Sources

| Source | Used for | How checked (2026-12-27) |
|---|---|---|
| [kubernetes/website LICENSE](https://github.com/kubernetes/website/blob/main/LICENSE) | CC BY 4.0 | Opened (raw file) |
| [kubernetes/website repository](https://github.com/kubernetes/website) | Folders, shortcodes, release branches | Cloned `main` at commit `820d00d`; branch names listed; `release-1.36` and `release-1.37` fetched |
| kubernetes.io | Site licence statement | **Not opened** (blocked by the network here) |
