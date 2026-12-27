# Chapter 6: Evaluation

Checked on 26 December 2026. Code: [code/](code/). Project: [project_P6.md](project_P6.md). Voice version: [spoken.md](spoken.md).

**Evaluation ("evals")** means measuring whether an AI system does its job, in a repeatable way. Evaluation appears in 39 of the 47 job posts we collected.

## 0. Chapter plan
- You will be able to: build a test set, pick metrics, build and check a model-based judge, test agents, gate changes in CI, and read an A/B test.
- Order: problem, theory, steps, variations, production, code, failures, interview, exercises, sources.
- Time: about 2 weeks at 10 hours a week, including the project.

## 1. The business problem

A developer changes one line of the policy assistant's prompt. The demo questions look fine. A week later HR reports that it refuses simple questions.

In chapter 5 exactly this happened on a small scale: adding two examples to the prompt dropped correct answers from 6 of 6 to 4 of 6. Nobody would have seen it without a test.

Evals answer four questions:
| Question | Example |
|---|---|
| Is it good enough to ship? | 90% correct, zero leaks |
| Did this change help or hurt? | New prompt versus old |
| Where does it fail? | Retrieval or generation? |
| Is it still good? | After a model upgrade or new documents |

## 2. Theory

### 2.1 The evaluation loop
```mermaid
flowchart LR
  A[Define success] --> B[Golden set] --> C[Run system] --> D[Score] --> E{Good enough?}
  E -- no --> F[Read failures] --> G[Change one thing] --> C
  E -- yes --> H[Ship] --> I[Watch live traffic] --> J[Add new failures to the set] --> B
```

### 2.2 Words you need
| Term | Meaning |
|---|---|
| Case | One test: input, expected result, who is asking, tags |
| Golden set | The reviewed collection of cases |
| Offline eval | Run on fixed cases before release |
| Online eval | Score real traffic after release |
| Code check | A rule in code (exact value, JSON shape) |
| Judge | A model that grades another model's output |
| Rubric | The written grading rules |
| Faithfulness | Every claim is supported by the given text |
| Regression | Something that worked and now fails |
| Calibration | Checking the judge against human labels |
| Trajectory | The steps an agent took: tools, arguments, order |
| Confidence interval | The range the true score plausibly lies in |
| p-value | How often chance alone would give a gap this big |
| Held-out set | Cases you never tune on |

### 2.3 Levels
Test from small to large. A failure high up is hard to explain without the lower levels.

| Level | Example |
|---|---|
| Component | Retrieval recall, one tool call, one extraction field |
| End to end | Did the user get a right, cited answer? |
| Business | Tickets avoided, time saved, complaints |

### 2.4 Three graders
| Grader | Cost | Good for | Weak at |
|---|---|---|---|
| Code | almost free | values, format, permissions, tool calls | meaning, tone |
| Model judge | cheap | faithfulness, relevance, tone | can be wrong or biased |
| Human | slow, costly | truth, new failure types | scale |

Use code first. Use a judge only for what code cannot express. Use humans to check the judge and the cases.

## 3. How it works, step by step
| Step | Do | Mistake |
|---|---|---|
| 1 | Write success criteria that are specific and measurable | "Answers should be good" |
| 2 | Collect 30 to 50 real questions first; grow from failures | Waiting for a perfect set |
| 3 | Label expected facts, right documents, user role | No user role, so leaks cannot be tested |
| 4 | Split into dev (tune on it) and test (held out) | Tuning on the test set |
| 5 | Write code checks | Sending everything to a judge |
| 6 | Add a judge and calibrate it | Trusting it untested |
| 7 | Run, read the failures by hand, group them | Looking only at the average |
| 8 | Change one thing, run again, compare case by case | Changing five things |
| 9 | Gate merges in CI | Running evals "sometimes" |
| 10 | Sample live traffic and add failures back | A set that never changes |

**Step 7 is the most valuable.** Read 20 to 50 failures, write one line about each, group the lines, count the groups, fix the biggest. This is often called **error analysis**.

## 4. Variations

### 4.1 Golden set from real traffic
- **What:** sample logs and tickets, then label.
- **Use:** whenever you have traffic. **Do not use** raw data with personal information.
- **Trade-off:** realistic; needs cleaning and labelling.
- **Balance:** add more rare but risky cases (permissions, attacks, refusals) than traffic alone would give.
- **Example:** `code/ex01_golden_set.py` has lookup, paraphrase, code, unanswerable, restricted and outdated cases, with checks that run in CI.

### 4.2 Synthetic questions
- **What:** a model writes questions from documents; filters and a person remove bad ones.
- **Use:** before launch. **Do not use** as your only set: it sounds like the documents, not like users.
- **Trade-off:** fast; can be wrong.
- **Example (real output):** our filter kept all 4 questions, yet two were bad. "What should I do if my password is forgotten?" is not answered by the document. "How many days of paid annual leave do I have left?" asks for a personal balance. **A filter is not a review.**

### 4.3 Retrieval metrics
| Metric | Question it answers | Note |
|---|---|---|
| Precision@k | How much of the top k is right? | noise |
| Recall@k | How much of what is right did we get? | the most important for RAG |
| MRR | How high is the first right result? | one right answer |
| MAP | Are all right results near the top? | many right answers |
| nDCG@k | Same, with grades such as 1, 2, 3 | state the gain formula |

- **Use:** you have labelled relevant documents. **Do not use** them to judge the answer text.
- **Trade-off:** cheap and repeatable once labelled; labelling costs effort and goes stale when documents change.
- **Example:** ranked `d3, d1, d7, d2, d9` with `d1`=3, `d2`=2, `d5`=1 gives P@3 0.333, R@3 0.333, reciprocal rank 0.5, nDCG@5 0.578 (same as scikit-learn).
- **Trap:** recall is undefined for unanswerable cases. Score refusal there.

### 4.4 Code checks and reference overlap
- **What:** exact value, pattern, JSON shape, citation exists; word-overlap scores (token F1, ROUGE, BLEU) against a reference.
- **Use:** checkable facts and formats. **Do not use** overlap as a truth measure: "24 days" and "18 days" overlap heavily.
- **Trade-off:** free and stable; brittle. `"24" in "2024"` is true, so match whole words.
- **Example:** good answer F1 0.75, value found, citation valid; bad answer F1 0.25, value missing, invented citation.
- **Embedding similarity** measures closeness of meaning, not truth.

### 4.5 LLM as judge
- **What:** a model grades with a rubric.
- **Use:** faithfulness, relevance, tone, when code cannot decide. **Do not use** for permissions, exact numbers or formats.
- **Good practice:** one narrow question per judge; pass or fail rather than 1 to 10; show the source; ask for a short reason; read "unreadable" as unreadable, never as pass.
- **Biases:** position (prefers the first), length (prefers longer), self-preference (likes its own model family). Swap order for pairwise tests.
- **Calibrate:** label cases yourself, then measure.

| Term | Meaning |
|---|---|
| TPR | Share of good answers the judge passes |
| TNR | Share of bad answers the judge fails |
| Cohen's kappa | Agreement above chance: 0 is chance, 1 is perfect |

- **Trade-off:** judges meaning at scale, but costs money on every run, drifts with the model, and needs its own tests.
- **Split the labels:** tune the judge prompt on dev labels; report TPR and TNR once on untouched test labels, with intervals.

**Real result on 14 labelled answers (our small local judge):**

| Judge | Readable replies | Accuracy | TPR | TNR | Kappa |
|---|---|---|---|---|---|
| Plain yes/no prompt | 12 of 14 | 0.833 | 1.0 | 0.6 | 0.636 |
| Detailed rubric with JSON | 14 of 14 | 0.571 | 0.286 | 0.857 | 0.143 |
| Always says yes | 14 of 14 | 0.5 | 1.0 | 0.0 | 0.0 |

- The detailed rubric **scored lower on this tiny set**: it rejected most correct answers. This is not proven, and we do not know the cause, because wording, strictness and output format changed together.
- Always report **coverage** (readable replies). Dropping 2 hard items can flatter a judge.
- 14 cases are far too few; use at least 100 with both classes well represented.
- **Correcting a biased judge:** true rate is about `(observed + TNR - 1) / (TPR + TNR - 1)`. With observed 0.80, TPR 0.9, TNR 0.7 the estimate is 0.833. It inherits the uncertainty of TPR and TNR.
- **Pairwise judging:** ask in both orders; if the choice follows the position, call it a tie. Read the reply carefully: the model writes "Answer 2", not "2". Our first parser failed on that and returned "tie" every time, and only a review caught it.

### 4.6 RAG evaluation
Separate the parts.

| Part | Metric | Failing means |
|---|---|---|
| Retrieval | recall@k, MRR, context precision | fix chunking, search, ranking |
| Generation | faithfulness, correctness, citation correctness | fix prompt or model |
| Behaviour | correct refusal, no leaks | fix permissions and abstention |

- **When:** every RAG system. **When not:** do not add all metrics at once; start with recall, correctness, citations and leaks.
- **Trade-off:** more parts to label and maintain, but failures point to a cause.
- **Example:** chapter 5: recall@3 was 1.0 while answers changed with the prompt, so the fault was in generation.

Libraries such as **Ragas** provide ready metrics (`pip install ragas`; now at github.com/vibrantlabsai/ragas). Their API changed in 0.4 (for example `evaluate()` is deprecated), so pin the version. We ran only two of its code metrics (4.11), not its judge metrics.

### 4.7 Agent evaluation
- **What to score:** final state (did the ticket get created, once, correctly?), trajectory (right tools and arguments, no forbidden action), cost and steps.
- **Use final state** when many paths are fine. **Use trajectory** when the path matters (approval before payment). **Do not** demand one exact path for open tasks.
- **Repeat runs.** Agents are not deterministic.

| Measure | Meaning |
|---|---|
| pass@k | at least one of k runs passed |
| pass^k | all k runs passed |

**Real result, first tool choice only** (5 tasks, 5 runs, small model, temperature 0.8): per-run 0.88, pass@5 1.00, pass^5 0.60. The same model looks perfect or unreliable depending on the number you report. For customers, pass^k is closer to what they feel.

**Real result, full loop** (3 runs per task):

| Task | Success | What happened |
|---|---|---|
| Lookups (3 tasks) | 3 of 3 each | no forbidden action |
| "Laptop screen is broken" | 0 of 3 | created the ticket, then created it **again**, and called tools that do not exist |
| "Raise a ticket: VPN shows SEC-4012" | 0 of 3 | in the loop prompt it searched instead, and never created a ticket |

A first-step test would have called the laptop task fine. The VPN task scored 4 of 5 in the single-step test, yet failed when the prompt changed to the loop version. Test the agent as it really runs, check the **final state** ("exactly one ticket"), and give write tools a unique request key so a repeat does nothing.
- **Trade-off:** state checks need a test environment and resets; trajectory checks are stricter but break when a good new path appears.
- **Safety:** check the whole path: a write action nobody approved fails the case even if the final text is fine.
- **Tools:** Google ADK has built-in criteria such as `tool_trajectory_avg_score` (default threshold 1.0) and `response_match_score` (ROUGE-1, default 0.8).

### 4.8 Regression tests in CI
- **What:** two layers. Fast tests without a model on every change (metrics, parsers, set health). A full model run before merge, compared case by case with the last accepted run.
- **Use:** always. **Do not** fail a build on a single noisy average.
- **Rules:** critical cases (permissions, refusal) must all pass; removed cases and new failing cases fail the build; every newly broken case is listed and blocks unless reviewed and approved. A fix elsewhere does not cancel a break. Run flaky cases several times.
- **Protect the gate:** read the baseline from the target branch and require owner review for cases, baseline and gate, or a change can lower its own bar.
- **Example:** breaking g1 and g2 while fixing g3 and g4 keeps the average, and the gate reports `newly broken: ['g1', 'g2'] (fixed elsewhere: 2)`.
- **Trade-off:** full runs cost money and time; cache unchanged steps, run a small set on each change and the full set nightly.

### 4.9 Online evaluation and A/B tests
| Method | Meaning | Use |
|---|---|---|
| Shadow | New system runs on real input; users see the old one | risky changes |
| Canary | Small share of users first | catch breakage |
| A/B test | Random split, compare a chosen metric | decide which is better |
| Sampling judge | Grade a sample of live traffic | monitor quality |
| User signals | thumbs, edits, retries, escalation | cheap, biased |

- **When not:** an A/B test with too little traffic to reach the sample size; a random split for a change that could leak data (test offline first).
- **Trade-off:** real behaviour, but slow, noisy, and some users get the worse version.
- **Example:** 800 of 1,000 users helped with A, 840 of 1,000 with B: z = 2.33, p = 0.02. Note that to plan for 0.80 to 0.85 you would want 906 per group.
- Online data usually has no correct answer, so only **reference-free** graders work there.
- Decide the metric, sample size and stop date **before** starting. Stopping the moment p drops below 0.05 gives false wins.
- Randomise by user, not by message.
- Check **SRM** (sample ratio mismatch): planned 50/50 but observed 5,200 against 4,800 gives p about 0.00006, so the split is broken and results cannot be trusted.
- Watch guardrail metrics (latency, cost, complaints), not only the main one.

### 4.10 Public benchmarks
- **What:** shared tests that compare models.
- **Use:** to shortlist models. **Do not use** to decide: they are not your task, and test data can leak into training.

### 4.11 Evaluation libraries
| Library | What | Choose when |
|---|---|---|
| **Ragas** | Metrics for RAG and agents | You want ready faithfulness and context metrics |
| **DeepEval** | pytest-style test cases and metrics | Evals should look like unit tests |
| **Braintrust** | Hosted experiments with datasets and scorers | A team compares runs in a UI |
| **Opik** | Open tracing and eval platform from Comet | You want a self-hostable option |
| **TruLens** | Feedback functions over traces | A job post or existing code names it (no example here) |
| **promptfoo** | YAML comparisons and red-team scans | No code wanted (chapter 3) |
| **LangSmith, Langfuse, Phoenix, MLflow** | Traces plus evals | Chapter 12 |

`code/tool_eval_libs.py` scored the same two answers with four libraries, **run** with code metrics only:

| Answer against the expected fact | DeepEval custom metric | Ragas exact match | Ragas string similarity | Opik contains |
|---|---|---|---|---|
| Right ("24 days") | 1.0 | 0.0 | 0.44 | 1.0 |
| Wrong (30, not 60 days) | 0.0 | 0.0 | 0.43 | 0.0 |

The Braintrust run (local, `no_send_logs=True`) gave a mean of 0.5. **Lesson:** a ready metric can be the wrong metric. Whole-answer exact match and string similarity cannot tell these two apart; a check for the fact can. LLM-judge metrics in all four need a model and were **NOT RUN**.

These libraries send usage data by default. The script opts out for DeepEval, Ragas and Opik with environment variables; check each one before using real data.

## 5. Production

```mermaid
flowchart TB
  subgraph Pre [Before release]
    PR[Change] --> F[Fast tests] --> FULL[Full golden run] --> G{Gate}
  end
  G -- pass --> CAN[Canary / A/B] --> PROD[Production]
  PROD --> TR[Traces] --> S[Sample + judge + user signals] --> DASH[Dashboards and alerts]
  S --> REV[Human review queue] --> GS[(Golden set, versioned)]
  GS --> FULL
```

- **Version everything:** cases, judge prompt, judge model, system prompt, index. A score without versions means nothing.
- **Cost:** a full run costs `cases x (system call + judge calls) x price`. Example: 500 cases, each 7,000 input and 500 output tokens for answer plus judge together, at USD 2 and 10 per million, is USD 9.50 a run.
- **Latency:** run cases in parallel; keep the fast layer under a few minutes (a target, not a standard).
- **Monitoring:** pass rate by category, refusal rate, judge-human agreement over time, cost per case.
- **Security:** golden sets and traces hold real data. Mask personal data, limit access, set retention.
- **Tracing:** OpenTelemetry has GenAI semantic conventions for spans and metrics, kept in their own repository; check stability before depending on names.
- **Provider eval products change.** OpenAI's Evals API and dashboard were listed to shut down on 30 November 2026, with Promptfoo named as replacement. Keep cases and graders in your own repository.

## Tools in this chapter
| Tool | What it is | Choose it when | Practical |
|---|---|---|---|
| pytest | Test runner for the fast layer and gate | Always | `test_eval.py`: run |
| scikit-learn, SciPy | Reference metrics and statistics | Check your own metric code | `ex02`, `ex05`: run |
| GitHub Actions | CI workflow | Gate merges | `eval.yml`: parsed, NOT RUN |
| sentence-transformers, Transformers | Local models under test and judge | No paid API | `ex04`, `ex06`, `run_suite.py`: run |
| Ragas, DeepEval, Braintrust, Opik | Evaluation libraries | See 4.11 | `tool_eval_libs.py`: run, code metrics only |
| TruLens | Feedback functions | See 4.11 | no example |
| Google ADK eval | Agent trajectory and response criteria | ADK agents | named in 4.7, no example here |
| OpenTelemetry, LangSmith, Langfuse, Phoenix, MLflow | Traces and hosted evals | Production | chapter 12 |
| promptfoo | Comparison and red-team tool | Prompt comparisons | chapters 3, 13 |

## 6. Code
Pinned in [code/requirements.txt](code/requirements.txt). The model-based examples reuse chapter 5's small local models.

| File | Shows |
|---|---|
| `ex01_golden_set.py` | Cases, health checks, stable split, synthetic questions |
| `ex02_metrics.py` | Ranking metrics, checked against scikit-learn |
| `ex03_checks.py` | Code graders |
| `ex04_judge.py` | Judge, calibration, correction, pairwise |
| `ex05_stats.py` | Intervals, McNemar, sample size, A/B, SRM (checked against SciPy) |
| `ex06_agent_eval.py` | First tool choice, pass@k, pass^k, small agent loop |
| `ex07_regression.py` | CI gate |
| `test_eval.py`, `eval.yml` | Fast tests; CI workflow (workflow not run) |
| `run_suite.py` | Golden set through the chapter 5 system |

### 6.1 Is the difference real?
```python
def mcnemar_exact(old, new):
    """Two-sided exact test on the cases where the two systems disagree (pass/fail data)."""
    worse = sum(a and not b for a, b in zip(old, new))
    better = sum(b and not a for a, b in zip(old, new))
    n = worse + better
    if n == 0:
        return better, worse, 1.0
    tail = sum(math.comb(n, i) for i in range(min(worse, better) + 1)) / 2**n
    return better, worse, min(1.0, 2 * tail)
```
On 50 cases, 80% to 88% sounds great. It fixed 6 and broke 2, p = 0.289, and the interval of the difference is -0.02 to 0.18. **Not proven.**

| To detect (at 80% power, 5% level) | Users per group |
|---|---|
| 80% to 85% | 906 |
| 80% to 82% | 6,039 |

**Power** is the chance of seeing a real effect.

### 6.2 The full suite
`run_suite.py` ran 10 golden cases through chapter 5's system:

| Measure | Result |
|---|---|
| Cases passed (dev 6 of 6, test 4 of 4) | 10 of 10 |
| recall@3 on the 8 cases with documents | 1.0 |
| Cites a right document | **0.5** |

Every answer value is right, yet half of those answers do not cite a right document (some cite the wrong one, some none). The gate compares pass or fail only, so **it would not catch a citation getting worse**. Exercise 6 asks you to add that. Ten cases are also far too few.

## 7. Failures and debugging
| Symptom | Likely cause | Fix |
|---|---|---|
| Scores high, users unhappy | Set does not look like real traffic | Sample real questions; add failures |
| Score moves between identical runs | Sampling, judge noise | Repeat, report the spread |
| Judge passes wrong answers | Vague rubric, no source shown | Narrow rubric; measure TNR |
| Judge fails right answers | Over-strict prompt, weak model | Measure TPR; try another prompt or model |
| Improvement vanishes on new data | Tuned on the test set | Held-out split |
| CI always red | Noisy gate | Case-level comparison, tolerance, critical list |
| CI always green | Easy set | Add hard and adversarial cases |
| Cannot explain a drop | Several changes at once | One change per run; log versions |
| A/B result flips | Peeking, small sample, SRM | Fix the plan before starting |

## 8. Interview questions with model answers

### Conceptual
**Q1. How do you evaluate a RAG system?**
Split it. Retrieval: recall@k and MRR against labelled documents. Generation: faithfulness, correctness, citations. Behaviour: refusal and leaks. A golden set with user roles, code checks first, a calibrated judge for meaning, a CI gate, then sampled live traffic.

**Q2. How do you trust an LLM judge?**
I label a sample by hand, measure TPR, TNR and kappa, and read disagreements. I keep each judge to one narrow pass/fail question, pin its model and prompt, and re-check after any change.

**Q3. Why is accuracy not enough for a judge?**
If 90% of answers are good, a judge that always passes is 90% accurate and catches nothing. TNR shows that.

**Q4. You have no test data. What now?**
Write 30 to 50 cases with domain experts, add synthetic questions that a person reviews, ship to a small group, collect real questions and failures, and grow the set.

**Q5. How do you evaluate an agent?**
Final state and safety checks first; trajectory where order matters; several runs, reporting pass^k for reliability; cost and steps.

**Q6. Offline versus online?**
Offline is repeatable and gates releases but only covers what you imagined. Online shows real behaviour but has no ground truth and is noisy. Failures found online become offline cases.

**Q7. What is data leakage in evals?**
Tuning prompts on the test cases, or using public benchmark questions the model may have seen. Keep a held-out set.

### Coding
**Q8. Write nDCG@k.** See `ex02_metrics.py`. Say which gain you use (grade or 2^grade - 1) and handle "no relevant documents".

**Q9. Bootstrap a confidence interval.**
```python
import random

def bootstrap_ci(scores, n=10_000, seed=0):
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(scores, k=len(scores))) / len(scores) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n) - 1]

low, high = bootstrap_ci([1] * 40 + [0] * 10)
assert low < 0.8 < high
```
For two systems on the same cases, resample the differences.

**Q10. Parse a judge reply safely.** Accept only a real boolean; return "unknown" otherwise; count unknowns and alert if they rise.

### System design
**Q11. Design an evaluation platform for five GenAI teams.**
Shared case format (input, expected, role, tags), versioned datasets, pluggable graders (code, judge, human), a runner with caching, parallelism and a cost cap, result store by version, CI integration, review queue fed from production traces, dashboards. Governance: who may edit cases, personal data rules.

**Q12. Add online evaluation to a support bot with 100,000 chats a day.**
Trace all; judge a small random sample, and separately all flagged chats (escalation, thumbs down, long loops); compute pass-rate trends from the random sample only, and use flagged chats to find new failures; alert on change; send samples to human review weekly; cap judge spend.

### Scenario
**Q13. A new model scores 3 points higher. Switch?**
Check the number of cases and the interval; compare case by case; read what broke; check critical cases, latency and cost; canary first.

**Q14. Offline is 92%, complaints are up.** The set is out of date or too easy. Sample complaints, classify, add them, check the judge against humans, check whether documents or traffic changed.

**Q15. The team wants the judge to grade on 1 to 10.** Scores drift and people read the numbers differently. Use several binary checks, each calibrated; combine them if a single number is needed.

**Q16. Evals are too slow and costly.** Fast layer without a model, cache outputs for unchanged parts, smaller set per change and full set nightly, batch API, cheaper judge after checking it.

**Q17. How do you prove no permission leak?** Code checks, not a judge: probe every retrieval path and the final answer with restricted strings and attack prompts, as critical cases that must all pass. This shows no leak was found, not that none exists, so also enforce permissions in the database.

## 9. Exercises and revision sheet
### Exercises
1. Add 20 cases from your own work (no private data). Which category is hardest?
2. Label 50 judge cases, half bad. Report TPR, TNR, kappa.
3. Fix the rubric prompt so it beats the plain prompt. Keep a held-out set.
4. Run `ex06` with temperature 0.2 and 1.2. Compare pass^5.
5. Simulate A/A tests (no real difference) with daily peeking. How often do you "win"?
6. Make the gate fail when a case loses its right citation.

### One-page revision
- Define success, then build the set from real questions and failures.
- Code first, judge second, humans to check.
- Calibrate judges: TPR, TNR, kappa.
- RAG: retrieval, generation, behaviour, separately.
- Agents: final state, trajectory, safety; pass@k versus pass^k.
- Compare case by case; intervals and paired tests; small gains are often noise.
- CI: fast layer plus full gate; critical cases must pass.
- A/B: plan first, randomise by user, check SRM, no peeking.
- Version cases, judge, prompt, model, index.

## 10. Sources (accessed 26 December 2026)
| Source | How checked |
|---|---|
| [Anthropic: define success criteria and build evaluations](https://platform.claude.com/docs/en/test-and-evaluate/develop-tests) | opened |
| [OpenAI deprecations (Evals)](https://developers.openai.com/api/docs/deprecations) | opened |
| [Ragas README](https://github.com/vibrantlabsai/ragas) | opened |
| [Ragas 0.4 migration](https://docs.ragas.io/en/latest/howtos/migrations/migrate_from_v03_to_v04/) | search result only |
| [Google ADK evaluation](https://github.com/google/adk-docs/blob/main/docs/evaluate/index.md) | opened |
| [OpenTelemetry GenAI conventions](https://github.com/open-telemetry/semantic-conventions-genai) | opened (overview only) |
| [LangSmith evaluation concepts](https://docs.langchain.com/langsmith/evaluation-concepts) | opened |
| Statistics (McNemar, bootstrap, sample size, SRM) | standard methods; code checked against SciPy where noted |
| Job and interview evidence: [../SKILLS.md](../SKILLS.md), [../INTERVIEWS.md](../INTERVIEWS.md) | see those files |
