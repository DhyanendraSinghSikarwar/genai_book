# Project P16: write and defend a design document

This is a writing and speaking project. No system is built and no full solution is given.

## Business problem
Pick **one** prompt. Do not pick a design you can copy straight from the chapter.

| Option | Brief (the made-up company says) |
|---|---|
| A | "Our 500 field engineers need answers from equipment manuals on phones, with poor network, in two languages." |
| B | "Help our claims team: read claim documents, check policy rules, draft a decision. A person signs." |
| C | "Our bank wants an assistant that reviews loan files and flags missing or inconsistent items." |
| D | A problem from your own work, with all private details removed. |

## Data
No real data is needed. Describe the data you assume: sources, sizes, owners, permissions, freshness. Label every number as measured, cited or assumed. If you can, measure one thing for real, for example tokens per page of a public document.

## Architecture
Your choice. It must show the online path, the offline path, where permissions are enforced and where humans act.

## The document
Markdown, at most 6 pages (about 2,500 words). Use exactly these `##` headings:

Requirements, Out of scope, Assumptions, Data, Success metrics, Evaluation, Capacity and cost, Architecture, Model choice, Retrieval, Agents, Guardrails, Latency budget, Failure modes, Rollout, Monitoring, Alternatives rejected, Open questions.

If a section does not apply (for example Agents), say why. That is an answer.

## Milestones
| # | Deliverable |
|---|---|
| 1 | One page: questions you would ask, your assumed answers, requirements and out of scope |
| 2 | Metrics and evaluation plan, with 20 example golden cases including 5 that must be refused or escalated |
| 3 | Your own sheet in `code/designs.py` (add `my_design()` to `ALL`), with the tables pasted into the document |
| 4 | Architecture diagram and the walk-through of one request and one failure |
| 5 | Failure table, rollout with a rollback number, monitoring |
| 6 | Review: give it to a colleague or a model with the instruction "find what is wrong"; record what you changed and what you rejected |
| 7 | Defence: a 10-minute talk and 20 minutes of questions, recorded |

## Acceptance tests

| # | Test | How to check |
|---|---|---|
| 1 | All sections, a diagram, a p95 target, a cost table, a rollback rule and 5 or more failures | `python code/check_design.py my_design.md` prints `structure OK` |
| 2 | Every number in the capacity section is reproduced by your sheet | In `code/`, run `python report.py my_design` and compare; `python -m pytest -q` still passes |
| 3 | Each requirement has a metric or a test | Make a two-column table and look for gaps |
| 4 | Every non-functional requirement is met by a named part of the diagram | Trace each one |
| 5 | For each box, you say what happens when it is slow, down and wrong | Failure table |
| 6 | Doubling traffic and halving cache hits are both computed | Two extra rows in your sheet |
| 7 | Nothing sensitive reaches the model or logs without a stated rule | Follow one record through the diagram |
| 8 | A reader can say what you will **not** build in version 1 | Ask one |
| 9 | Permission and safety checks fail closed | For each check, say what the user sees when it is down |

## Metrics to report
Rubric score, number of review findings (accepted and rejected), words, minutes to present, questions you could not answer.

## Self-scoring rubric
Score each row 0 (missing), 1 (named), 2 (specific, with numbers or a mechanism), 3 (specific and defended against an alternative).

| Area | Weight | What a 3 looks like |
|---|---|---|
| Problem and scope | 2 | Users, cost of errors, clear out of scope, simplest version first |
| Metrics and evaluation | 3 | Business, quality and guardrail metrics; golden set; baseline; release gate with margin |
| Numbers | 2 | Peak, tokens vs limits, cost per successful task, sensitivity |
| Architecture and choices | 3 | Every box justified; a rejected alternative for each major choice |
| Safety and permissions | 3 | Enforced in code and data; threats and tests named |
| Failure, rollout, monitoring | 2 | Fallbacks, rollback number, owner of alerts |
| Communication | 1 | A newcomer can follow it; no unexplained term |

Maximum: 16 weight points × 3 = 48. My suggested reading (not an industry standard): 38 or more, interview ready; 28 to 37, fix the lowest rows; below 28, redo milestones 1 to 3. **Automatic fail**, whatever the score: a permission or safety control that lives only in a prompt, or an irreversible action with no approval, limit or undo.

Score yourself the next day, not the same hour. Then have one other person score it and discuss rows that differ by 2 or more.

## Hints
- Write milestone 1 before looking at any design in the chapter.
- Start with the version that has no agent. Add one only when you can name what it must decide.
- Cost per successful task matters more than cost per request.
- Put one honest weakness in Open questions.

## Stretch goals
- Build the riskiest part as a one-day spike and replace an assumption with a measurement.
- Write the same design for a data-must-stay-inside constraint and compare cost.
- Rewrite it as a one-page decision record for a manager.

## Mock interview questions
1. What is the one requirement that shaped the design most?
2. Which number are you least sure of? What if it is 10 times higher?
3. What did you reject, and what would make you choose it?
4. How does a user who should not see something get blocked? Show the exact point.
5. What is your release gate, and why can your test set detect that difference?
6. It is 3 a.m. and quality dropped. Walk me through it.
7. What would you ship in two weeks?

## Resume bullet template
Only if it is true and you say it is a design exercise.

> Design exercise: wrote and defended a system design for ___ (___ users, ___ requests a day assumed), covering evaluation, cost (___ per successful task, estimated), access control and rollout.
