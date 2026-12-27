# Project P3: versioned prompt pipeline with tests

Build it yourself after [chapter 3](chapter.md). No full solution unless you ask.

## Business problem
A shop's support team receives thousands of messages a day. You must route each to one of 27 intents and draft a first reply. The team changes the wording every week and must know, before release, what a change breaks and how to undo it.

## Data
[Bitext customer support dataset](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset): 26,872 rows with `flags`, `instruction`, `category` (11), `intent` (27), `response`. Licence CDLA-Sharing-1.0; read it before reusing the data. It is **synthetic and template-based** (placeholders such as `{{Order Number}}`, tagged noise such as typos), so scores will not equal scores on your real traffic. `code/common.py` pins a revision.

## Architecture
```mermaid
flowchart LR
  M[Message] --> R[Route prompt vN] --> P{Parsed label?}
  P -- no --> H[Human queue]
  P -- yes --> D[Draft prompt vN] --> C[Code checks] --> OUT[Draft for agent]
  REG[(Prompt registry)] --> R
  REG --> D
  T[(Cases: dev, test, critical)] --> G[CI gate] --> REG
```

## Milestones
| # | Deliverable |
|---|---|
| 1 | Data loader, duplicates removed, dev and held-out test split by intent |
| 2 | Registry: files, hashes, variables as a contract, a production alias, rollback |
| 3 | Baseline router with code grading and a per-intent table |
| 4 | Three experiments, one change each (descriptions, examples, output constraint), compared case by case |
| 5 | Draft step (chain) with checks: no invented order numbers, no unfilled placeholders, length limit |
| 6 | Token budget and a cache-friendly message order; report tokens per case |
| 7 | 30 injection and out-of-scope cases |
| 8 | CI: fast tests on every change, model run before release |
| 9 | One optimiser run (DSPy), judged on the untouched test set |

## Acceptance tests
- Editing a released prompt file fails CI.
- A missing or extra variable fails before any model call.
- A planted bad prompt fails CI and the report lists the broken cases.
- An unreadable reply goes to the human queue; it is never counted as correct.
- Every logged answer carries prompt name, version, hash and model ID.
- Rolling back is one configuration change.

## Metrics to report
Accuracy overall and per intent with a confidence interval, unreadable rate, critical-case pass rate, injection success rate, input and output tokens per case, latency, cost per 1,000 messages at a stated price.

## Hints
- Look at the confusions before editing the prompt; several intents differ by one idea (`get_refund`, `track_refund`, `check_refund_policy`).
- Allow `unknown`. The dataset has no such class, so write those cases yourself.
- Use structured output with an enum if your provider offers it (chapter 2).
- Keep a changelog line for every version.

## Stretch goals
Dynamic nearest-neighbour examples; a second model compared on the same cases; MLflow or Langfuse as the registry; shadow run of v2 beside v1; per-message prompt cache statistics on a paid API.

## Mock interview questions
1. Why these splits, and how did you stop tuning on the test set?
2. What did your best change fix and what did it break?
3. A product manager edits the prompt on Friday. What protects production?
4. Where did the optimiser beat your hand-written prompt, or not? Why?
5. How would the design change with a reasoning model?

## Resume bullet template (only numbers you measured)
- Built a versioned prompt pipeline for ___-class support routing with ___ test cases and a CI gate.
- Moved accuracy from ___ to ___ on ___ held-out cases (95% interval ___) by ___.
- Reduced input tokens per request from ___ to ___.

State that it is a personal project on synthetic data.
