# Project P6: evaluation harness for your policy assistant

Build it yourself on top of P5. No full solution unless you ask.

## Business problem
The compliance team will not use the assistant until you can show how often it is right, that it leaks nothing, and that changes do not make it worse.

## Data
Your P5 circulars. Questions: your own, colleagues' if allowed, and reviewed synthetic ones.

## Architecture
Versioned cases (JSONL), then runner (parallel, cached, cost cap), then graders (code, judge, human queue), then results store, then report and CI gate.

## Milestones
| # | Deliverable |
|---|---|
| 1 | 100 cases with role and category; 20% held out |
| 2 | Retrieval and code graders |
| 3 | 100 human labels for faithfulness, both classes represented |
| 4 | Judge with measured TPR, TNR, kappa |
| 5 | Error analysis: failure groups with counts |
| 6 | One fix for the biggest group, compared case by case |
| 7 | CI gate with critical cases |
| 8 | One-page report a manager can read |

## Acceptance tests
- Same code and data give the same code-grader results.
- A planted permission leak fails CI.
- Deleting a case fails CI.
- A planted bad prompt fails CI and the report names the broken cases.
- Judge results show versions of judge prompt and model.
- Unreadable judge replies are counted, not passed.

## Metrics to report
Pass rate by category with a 95% interval, recall@k, judge TPR/TNR/kappa, run cost and time, leak count.

## Hints
- Write the report first, then build what fills it.
- Store every output with its versions.
- Read failures before adding metrics.

## Stretch goals
Online sampling from traces, a second judge model compared on the same labels, inter-rater agreement with a friend, a sequential-testing method for A/B.

## Mock interview questions
1. How did you choose the cases?
2. Where did your judge disagree with you, and why?
3. What did error analysis find that metrics did not?
4. Was your improvement real? Show the test.
5. What does your suite not cover?

## Resume bullet template (only numbers you measured)
- Built an evaluation harness with ___ cases and ___ graders for a RAG assistant; calibrated an LLM judge to kappa ___ against ___ human labels.
- Error analysis found ___; fixing it moved pass rate from ___ to ___ (95% interval ___).
- Added a CI gate that blocked ___.

State that it is a personal project.
