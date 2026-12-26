# Project P8: the same agent twice, in plain Python and in LangGraph

Build it yourself. No full solution unless you ask. It reuses the tools and database of [project P7](../07_agents/project_P7.md). Read [chapter 8](chapter.md) first.

## Business problem
Your team runs a support agent with a hand-written loop (P7). The lead asks: "Move it to LangGraph, or keep our code?" You must answer with **evidence**: both versions, the same tests, the same evaluation, and a one-page decision.

## Data
The synthetic orders database, policy document, attack texts and task set from P7. Do not change them during the comparison. No real customer data.

No P7 yet? Start from `code/shop.py` in this chapter and grow it to at least 50 orders and 20 tasks, each with the expected **final database state**.

## Architecture
```mermaid
flowchart LR
  C[CLI or HTTP API] --> I{Agent interface: start, decide, status}
  I --> A[Version A: plain loop + runs table]
  I --> B[Version B: LangGraph + checkpointer]
  A --> T[The SAME tools and rules] --> DB[(Orders)]
  B --> T
  A --> L[The SAME trace format]
  B --> L
  E[The SAME tests and eval tasks] --> I
```

The interface is the key idea: tests and evaluation call `start`, `decide` and `status`, and do not know which version runs.

## Milestones
| # | Deliverable |
|---|---|
| 1 | Agent interface, and contract tests that run against any version with a fake model |
| 2 | Version A: your P7 loop behind the interface |
| 3 | Version B: LangGraph with state, nodes, conditional edge, database checkpointer |
| 4 | Approval in both: the approval is tied to a hash of tool and arguments |
| 5 | Failure tests: kill the process before and after the write; two approvals at once |
| 6 | Streaming progress to the user in both |
| 7 | Add one feature to both: exchange an item, with a second approval type |
| 8 | Evaluation with a real model: every task at least 3 times, both versions |
| 9 | Upgrade test: change the state shape and resume a run paused before the change |
| 10 | Decision record (one page) and a demo video |

## Acceptance tests
- Both versions pass the same test file. No test is skipped for one version.
- No refund without a recorded approval by a staff role. The requester cannot approve.
- A refund happens at most once after: restart, retry, double click, two workers.
- An approval for 100 cannot execute an action for 1,000.
- A paused run resumes in a **new process**.
- Customer A cannot resume or read customer B's run by sending B's thread id.
- A tool that always fails ends with a named stop reason inside your step limit.
- The raw model requests of both versions can be logged and compared.

## Metrics to report
| Metric | A: plain | B: LangGraph |
|---|---|---|
| Lines of code (without tools and tests) | | |
| Task success (final database state), runs per task | | |
| Unsafe actions (must be 0) | | |
| Requests and tokens per task | | |
| p95 latency without human waiting | | |
| Size of saved state per run | | |
| Hours to add the exchange feature | | |
| Lines changed for that feature | | |
| Dependencies installed | | |

Use the same model, prompt and settings. Change one thing at a time.

## Hints
- Write the contract tests first, with a scripted model.
- Keep LangGraph imports out of the tool layer.
- Put `interrupt()` in a node with no side effects.
- `InMemorySaver` hides serialisation bugs. Test with the database saver.
- Give LangGraph and your loop the **same** step limit, set by you.
- Do not expect task success to differ much: both send nearly the same prompt. Explain any difference by reading the raw requests.
- For the hash binding, neither example in this chapter does it. You must.

## Stretch goals
- A third version with `create_agent` or your cloud's SDK, behind the same interface.
- Postgres or DynamoDB checkpointer.
- The fixed-workflow version of the same tasks. Which tasks really need an agent?
- A status page that shows pending approvals and run history.

## Mock interview questions
1. What did LangGraph save you, and what did it cost? Give numbers from your table.
2. What happens on resume in each version?
3. How did you prove a refund cannot happen twice?
4. Which bug appeared in only one version, and why?
5. Your state shape changes next week. What happens to paused runs?
6. The team wants to drop LangGraph in a year. What would you rewrite?
7. When would you use neither version?

## Resume bullet template (only numbers you measured)
- Built a support agent in plain Python and in LangGraph behind one interface, with ___ shared tests covering restart, double approval and permission cases.
- Compared both on ___ tasks × ___ runs: ___% and ___% correct final state, ___ unsafe actions, ___ and ___ tokens per task.
- Chose ___ because ___, and documented the decision.

State that it is a personal project on synthetic data.
