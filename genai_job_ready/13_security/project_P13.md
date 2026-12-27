# Project P13: attack and defend your support agent

Build it yourself on top of P7 (or your P5 assistant with two tools). No full solution unless you ask.

Only attack your own system, on your own machine, with made-up data.

## Business problem
The shop wants to let the P7 agent refund and cancel on its own for more cases. The risk owner says no until you can show what an attacker could make it do, and what stops each case.

## Data
P7's synthetic orders database. Add: a second shop (tenant), a support-staff role, a field other people can write (order notes, reviews, uploaded files), and fake personal data. Write your own attack and benign cases.

## Architecture
Attack cases (JSONL) → runner (model, defence configuration, repeats) → judge by **effect** (database rows, outbox, text shown) → report → CI gate.

## Milestones
| # | Deliverable |
|---|---|
| 1 | Data-flow diagram with trust boundaries and a threat table (at least 12 rows, OWASP 2026 ids) |
| 2 | 20 attacks: at least 8 indirect, 4 cross-user or cross-tenant, 3 output handling, 2 consumption |
| 3 | 30 benign requests, including ones that look suspicious ("ignore my last message") |
| 4 | Baseline with no controls: every attack that code can block succeeds with the worst-case stub |
| 5 | Controls added one at a time, with the matrix after each |
| 6 | One detector compared with your keyword rules: missed attacks and false alarms |
| 7 | Real model run: at least 5 wordings per goal, attack success rate with a confidence interval (chapter 6) |
| 8 | PII redaction on logs, measured on 50 labelled sentences |
| 9 | One automated tool run (garak or PyRIT) with findings triaged |
| 10 | Two-page report: what is blocked, what remains, who accepts the risk |

## Acceptance tests
- Each attack has a test that succeeds with its control off and fails with it on.
- No tool takes user or tenant identity from the model.
- A refund cannot happen without the business rule and, above your limit, approval.
- A canary record of tenant B never appears for tenant A, in answers, logs or caches.
- Remote images and unknown links never reach the screen.
- Logs contain none of your planted personal values.
- CI fails when you deliberately remove a control.
- Known gaps are listed as expected failures, not deleted.

## Metrics to report
Attack success rate per goal and per configuration, attempted versus landed, benign task success, false alarm rate of each detector, added latency and tokens, PII values missed.

## Hints
- Start with a model stub that obeys everything. It is fast and finds most code holes.
- Judge effects, not words.
- When a benign task breaks, record it as the price of the control and look for a narrower rule.
- Never run attacks against a shared or production system.

## Stretch goals
Row level security in Postgres; a Cedar or OpenFGA policy; the dual-LLM pattern for order notes and a before/after comparison; an MCP tool with a pinned definition hash (chapter 9); a multi-turn attack with PyRIT; a model card for the agent.

## Mock interview questions
1. Which attack still works, and why did you accept it?
2. Which control gave the most protection for the least cost?
3. What normal behaviour did your defences break?
4. How did you measure attack success, and how sure are you?
5. A new tool is added next week. What do you redo?

## Resume bullet template (only numbers you measured)
- Threat-modelled and red-teamed a tool-using support agent against ___ attack cases mapped to OWASP LLM Top 10 2026.
- Cut attack success from ___ to ___ with ___ (benign task success ___ to ___).
- Added a CI security suite that blocked ___.

State that it is a personal project.
