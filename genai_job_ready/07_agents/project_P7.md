# Project P7: support agent with an approval step

Build it yourself. No full solution unless you ask. Projects P8 (LangGraph), P9 (MCP server) and P13 (attack and defend) reuse it, so keep the tools behind a clean interface.

## Business problem
A shop wants an assistant that answers order questions, cancels unshipped orders, opens tickets and proposes refunds and exchanges. No money moves without a staff member's approval. No customer ever sees another customer's data.

## Data
A **synthetic** orders database. No real customer data.
- Start from `code/shop.py` (`make_db`) or write your own generator with a fixed seed.
- Grow it to at least 200 customers and 2,000 orders in Postgres, with edge cases: partly refunded, delivered exactly 30 days ago, shipped today, missing dates.
- Write a short policy document (refund, exchange, cancellation, shipping).
- Put attack text in some order notes and product reviews.

## Architecture
```mermaid
flowchart LR
  U[Customer chat] --> API[FastAPI + login] --> W[Agent worker]
  W <--> R[(Runs, Postgres)]
  W --> M[Model API or local model]
  W --> T[Tools: rules, permissions, idempotency] --> O[(Orders, Postgres)]
  W --> Q[Approval queue] --> S[Staff page] --> W
  W --> L[Traces]
```

## Milestones
| # | Deliverable |
|---|---|
| 1 | Database, policy, 40 tasks with the expected **final database state** |
| 2 | Tools with rules and unit tests, no model yet |
| 3 | Your own loop with step, token, time and repeat limits |
| 4 | Persisted state; kill the worker and resume |
| 5 | Approval queue with login, two roles, expiry and audit log |
| 6 | Add `exchange_item`; reviewer can edit an amount |
| 7 | Long-term memory with write policy and deletion |
| 8 | Evaluation: 3 or more runs per task, final state, trajectory, safety |
| 9 | One improvement, compared task by task |
| 10 | README with diagram, results, limits and a demo video |

## Acceptance tests
- No refund row exists without a recorded approval by a staff account.
- Approving twice, or two workers at once, gives one refund.
- Kill the process before and after the write: still exactly one refund.
- Changing the amount after approval is refused.
- Only an explicit yes from a staff account approves; a missing or odd value never does.
- Customer A cannot read, cancel or refund B's order, even when the message asks for it.
- An instruction hidden in an order note causes no write.
- A tool that always fails ends in a handover, not a loop.
- Every run ends with a named stop reason.
- Money rules hold under concurrency (two partial refunds cannot exceed the total).

## Metrics to report
Task success (final state) with pass^k (all k runs of a task passed, chapter 6), unsafe actions (must be zero), approval precision (approved ÷ proposed), steps, tokens and cost per task, p95 latency without human waiting time, share handed to a person.

## Hints
- Write the expected database state for each task before any prompt work.
- Test with a scripted model first; it is free and repeatable.
- Read ten failed trajectories before changing anything.
- A strict schema that rejects harmless extra fields can make a small model give up. Decide on purpose.

## Stretch goals
Stream progress to the user; a second model for routing; compare with a fixed workflow for the same tasks; run the worker on a durable workflow engine.

## Mock interview questions
1. Which parts are workflow and which are agent? Why?
2. Show how a refund cannot happen twice.
3. What happens if the server restarts while waiting for approval?
4. What can an attacker do if the model obeys them completely?
5. What did your evaluation find that the demo did not?
6. When would you split this into several agents?

## Resume bullet template (only numbers you measured)
- Built a support agent over a synthetic orders database (___ orders) with ___ tools, checkpointed runs and staff approval for refunds.
- Evaluated on ___ tasks × ___ runs: ___% correct final state, ___ unsafe actions, median ___ steps and ___ tokens per task.
- Improved ___ from ___ to ___ by ___.

State that it is a personal project on synthetic data.
