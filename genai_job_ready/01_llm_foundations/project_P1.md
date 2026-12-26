# Project P1: choose a model with evidence

Build it yourself. No full solution unless you ask. `code/ex09_compare.py` is only a starting idea.

## Business problem
A support team wants to add an LLM to ticket handling: classify the ticket, pull out fields, and draft a two-line reply. The manager asks: which model, what will it cost per month, and is it fast enough? "It looked good in the demo" is not an answer.

## Data
Your own 50 items. Write them yourself or use text you have the right to use. No private or work data.

| Type | Items | Grading |
|---|---|---|
| Classification | 15 | exact label |
| Field extraction | 15 | exact value per field |
| Short reply drafting | 10 | a written rubric, graded by you |
| Traps (missing info, ambiguous, injection text, other language) | 10 | refuses or asks correctly |

## Architecture
```mermaid
flowchart LR
  T[tasks.jsonl] --> R[Runner] --> A[Adapters: local / API]
  A --> L[(results.jsonl: output, tokens, latency, versions)]
  L --> G[Graders] --> REP[Report: quality, cost, latency]
```

## Milestones
| # | Deliverable |
|---|---|
| 1 | 50 cases in JSONL with type and expected result; 15 held out |
| 2 | One adapter interface; at least 3 models (local ones are free) |
| 3 | Every call logged: model ID, prompt version, settings, tokens in and out, time to first token, total time, stop reason |
| 4 | Graders for each type; you read every failure |
| 5 | Cost model for 1,000,000 requests a month from **measured** token counts |
| 6 | Report: quality by type with intervals, p50 and p95 latency, cost, one recommendation |
| 7 | One improvement (prompt or routing), measured on the held-out cases |

## Acceptance tests
- Re-running greedy local models gives the same quality scores.
- A failed or timed-out call is counted as a failure, not dropped.
- Cost is computed from logged tokens and a dated price table.
- Adding a model needs one new adapter or config line, not changes elsewhere.
- The report names at least two things the test cannot tell you.

## Metrics
Accuracy by type (with a 95% interval), TTFT and total latency p50/p95, output tokens per second, cost per 1,000 requests, share of cut-off answers.

## Hints
- Fix the grading rules before you see any output.
- Set generation settings explicitly and log them. A local model's `generation_config.json` can add defaults you did not choose.
- Parse strictly: a right answer in the wrong format may break a real system.
- Local CPU latency says nothing about API latency. Never mix them in one column without a note.
- Warm up each local model once before timing, and close other heavy programs.
- Compare the same cases pair by pair (chapter 6, McNemar).

## Stretch goals
Route easy cases to a small model and measure quality and cost of the pair; a quantized model; batch API cost; a second grader person and agreement between you.

## Mock interview questions
1. Why these 50 cases? What do they miss?
2. Model A is 4 points better and 10 times the price. What do you do?
3. Your p95 latency is three times your p50. Why might that be?
4. How would you know the choice is still right in six months?
5. Would you self-host? Show the break-even reasoning.

## Resume bullet template (only numbers you measured)
- Built a model comparison harness over ___ tasks and ___ models, logging quality, latency and token cost.
- Recommended ___, with ___ accuracy (95% interval ___) at ___ USD per 1,000 requests.
- Routing ___ of requests to ___ changed cost by ___% with quality change ___.

State that it is a personal project.
