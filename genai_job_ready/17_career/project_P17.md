# Project P17: your interview evidence pack and mock loop

No model is built here. You turn the earlier projects into proof, then test yourself. No full solution is given.

## Business problem
The "business" is your job search. A hiring team must decide in a few hours whether you can build and run GenAI systems. You must give them evidence they can check, and answers that hold under questioning.

## Data
| Data | Source | Care |
|---|---|---|
| 10 job posts you would really apply to | Company career pages and public job boards | Record the link and date; recheck before applying |
| Word counts across boards | [scan_jobs.py](code/scan_jobs.py) | A rough signal only |
| Your project results | Your P5, P6, P7 and later runs | Rerun them; no remembered numbers |
| Recordings and scores | Your own mock interviews | Ask permission before recording anyone; keep them private |

## Architecture

```mermaid
flowchart LR
  A[10 posts] --> B[Gap sheet] --> C[Portfolio and resume] --> D[Mock loop] --> E[Mistake log]
  E --> B
```

Keep the pack in a **private** folder or repository, apart from the public portfolio.

## Milestones
| # | Deliverable |
|---|---|
| 1 | Gap sheet: each requirement of 10 posts marked "evidence", "partial" or "gap" |
| 2 | Fact sheet for your main project: numbers, how measured, rejected options, three failures, cost, latency |
| 3 | Public portfolio: two or three projects with the README order from chapter section 9.2 |
| 4 | Resume, one version per role type, every number traced to the fact sheet |
| 5 | Eight stories written and recorded |
| 6 | Nine or more coding drills passed from stubs within your target times |
| 7 | Five mock rounds: two design, one coding, one deep dive, one behavioural; at least two with another person |
| 8 | Mistake log with a fix for each repeated mistake, and a second attempt |

## Acceptance tests
- A clean clone of each portfolio project runs from the README with one setup step and one test command.
- A scan finds no keys, employer data or personal data in public repositories, including their history.
- A friend picks any number on your resume; you show where it came from in under five minutes.
- `DRILL=1 python -m pytest -q -k <drill name>` passes for each drill you count in milestone 6.
- You explain your main project in 2 minutes and again in 10, without notes.
- For three gaps, you give an honest answer in under 45 seconds each.
- You answer "I do not know" at least once in a mock and follow it with how you would find out.

## Metrics to report
| Metric | How |
|---|---|
| Requirement coverage | Share of lines in your 10 posts marked "evidence" |
| Drill time and first-try pass | Timer and pytest |
| Mock score by criterion | The table in chapter section 8 |
| Repeated mistakes | Count in the log, week by week |
| Pipeline | Applications, replies, screens, later rounds |

Small counts are noisy. Five applications without a reply do not show that your resume is bad.

## Hints
- Start with the fact sheet. Most resume and interview material comes from it.
- If a project has no evaluation, add 30 cases before adding features.
- Score mocks from the recording, not from memory.
- Ask your mock partner to interrupt and to ask "why" three times.
- Fix the most frequent mistake first.

## Stretch goals
- A short public write-up of one failure and its fix.
- A small contribution to an open-source tool you used.
- Practise one design with a changed constraint: ten times the traffic, or no hosted model allowed.
- Do a mock as the interviewer; note what made answers convincing.

## Mock interview questions
1. Which requirement in our post can you not yet meet?
2. Pick any number on your resume. How was it measured, and on how many cases?
3. What did you build yourself, and what did an AI tool write?
4. Tell me about a result that was worse than you expected.
5. What would you remove from your best project?
6. Why this role and not a data science role?

## Resume bullet template (only numbers you measured)
- Built and published ___ GenAI projects (___, ___), each with tests and an evaluation set of ___ or more cases (personal projects).
- In ___, found that ___ ; changed ___ and moved ___ from ___ to ___ on the same ___ cases.
