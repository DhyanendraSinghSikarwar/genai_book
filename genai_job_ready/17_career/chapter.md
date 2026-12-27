# Chapter 17: Getting the job

Checked on 27 December 2026. Code: [code/](code/). Project: [project_P17.md](project_P17.md). Voice version: [spoken.md](spoken.md).

You have 5 to 6 years in data science and ML. The people you compete with may already ship GenAI systems. You cannot copy their years. You can show the same evidence: a system you built, numbers you measured, failures you understood, and clear answers under questioning.

## 0. Chapter plan
- You will be able to: read a job post for what it really asks, prepare each interview round, refresh the NLP and ML basics, solve the common coding tasks, tell your stories, write an honest resume, and run your own mock interviews.
- Order: the problem, what roles ask, rounds, preparation, NLP and ML refresher, coding, behavioural, resume, study plan, mock set, questions to ask, gaps, failures, revision.
- Time: see the study plan in section 7.

This chapter links back to earlier chapters and does not repeat them.

## 1. The problem

A hiring manager has one slot and a pile of resumes that all say "RAG", "agents" and "LangChain". The manager is trying to answer four questions:

| Question in the manager's head | Evidence that answers it | Weak evidence |
|---|---|---|
| Can this person build it? | Code that runs, a clear design | A list of tool names |
| Will they know when it is wrong? | An eval set, numbers with intervals | "It worked well in the demo" |
| Can they run it safely? | Permissions, logging, cost, a failure story | "We used guardrails" |
| Can they work with others? | A story with a decision and a trade-off | "I am a team player" |

Your advantage is real and you should use it: metrics, leakage, experiment design and error analysis are old ground for you, and they are exactly what GenAI evaluation needs. Your risk is also real: sounding like a modeller who has never operated a service.

```mermaid
flowchart LR
  A[Read target posts] --> B[List gaps] --> C[Build evidence] --> D[Apply] --> E[Interview]
  E --> F[Write down every question] --> B
```

### Words you need
| Term | Meaning |
|---|---|
| Loop | The full set of interview rounds for one job |
| Screen | A short first call that filters people out |
| Take-home | A task you do alone, usually with a deadline, then defend |
| Deep dive | A long discussion of one project or topic |
| STAR | Situation, Task, Action, Result: a shape for a story |
| Forward deployed engineer (FDE) | An engineer who builds inside a customer's systems |
| Calibration (hiring) | Interviewers agreeing what a given level looks like |

## 2. What current GenAI roles ask

### 2.1 The base: 47 posts
[SKILLS.md](../SKILLS.md) counts skills in the 47 posts in [JOBS.md](../JOBS.md), collected on 26 December 2026 (22 India, 25 global). Tags were assigned by reading each post, so treat them as judgement. The sample is not random.

| Skill | Posts of 47 | Where this book covers it |
|---|---|---|
| Agents | 43 | [7](../07_agents/chapter.md), [8](../08_frameworks/chapter.md) |
| Evaluation | 39 | [6](../06_evaluation/chapter.md) |
| Python | 32 | [2](../02_apis_backend/chapter.md) |
| Observability | 30 | [12](../12_llmops/chapter.md) |
| APIs and backend | 29 | [2](../02_apis_backend/chapter.md) |
| System design | 27 | [16](../16_system_design/chapter.md) |
| RAG | 26 | [5](../05_rag/chapter.md) |
| Security | 25 | [13](../13_security/chapter.md) |
| MLOps, CI/CD | 24 | [12](../12_llmops/chapter.md) |

Years of experience asked in the 22 India posts (from the "Years" column): 13 have a minimum of 6 or less, 5 ask for 7 or more, and 4 show no figure. At 5 to 6 years you are inside the range for many, and below it for some titles such as architect or lead.

### 2.2 A newer pass: 27 December 2026
[scan_jobs.py](code/scan_jobs.py) reads public Greenhouse job boards and counts words in posts first published since 1 October 2026 whose title has AI, GenAI, LLM or agent, plus "engineer" or "scientist" (manager, sales and similar titles are dropped). I ran it on 20 company boards from the earlier research.

| Mentioned in the post | All (101 posts, 18 boards) | India only (11 posts, 7 boards) |
|---|---|---|
| "production" | 87% | 10 of 11 |
| Agents | 86% | 8 of 11 |
| Evaluation | 64% | 8 of 11 |
| Python | 62% | 8 of 11 |
| RAG or retrieval | 44% | 3 of 11 |
| Observability | 44% | 6 of 11 |
| System design or distributed systems | 37% | 6 of 11 |
| MCP | 32% | 3 of 11 |
| Guardrails or prompt injection | 29% | 3 of 11 |
| AI coding tools | 28% | 2 of 11 |
| LangChain or LangGraph | 24% | 6 of 11 |
| Fine-tuning | 21% | 1 of 11 |

Read this with care:
- It matches words, not requirements. A company description that says "agents" counts.
- Three boards (Databricks, Celonis, MongoDB) supplied 39 of the 101 posts.
- 11 India posts are too few to compare with the other column.
- It describes these boards only, not the job market.
- The method differs from section 2.1, so do not read the two tables as a trend.

A separate lookup found that of the 34 posts in JOBS.md with a Greenhouse job number, 33 were still on their boards on 27 December. Posts do close: check the link before you prepare for one.

Two things from one post, which may or may not be common elsewhere:
- **Evaluation can be a whole job.** Glean's "AI Engineer - Data and Evals" post (22 October 2026) asks for 5+ years of software engineering, evalset building, judge calibration, CI integration, trace analysis and results with confidence intervals ([post](https://job-boards.greenhouse.io/gleanwork/jobs/4746908005)). I think a data science background fits this kind of role well.
- **An interview may test how you use AI.** The same post says the process includes "a brief AI-focused exercise or discussion" about how you think about, design and use AI.

**Salary.** This book gives no salary figures. The research found no reliable source for the level and region you need. Some posts print a range for their own location; treat it as valid only for that post, place and date.

### 2.3 Which role to aim at
This grouping is my judgement.

| Role type | Emphasis | Good fit if you | Prepare most |
|---|---|---|---|
| GenAI / AI application engineer | Build and ship features | Like product work and code | 2, 5, 7, 12, 16 |
| Evaluation / data scientist | Measure quality | Are strong in statistics | 6, 5, this chapter's section 4 |
| Platform / LLMOps engineer | Serving, cost, reliability | Know infrastructure | 11, 12, 15, 13 |
| Forward deployed / solutions | Build with customers | Explain well, handle vague asks | 16, 3, stories |
| ML engineer with fine-tuning | Train and serve models | Like modelling | 10, 11, 1 |

Pick one main type and one backup. Posts with the same title differ a lot, so read the duties, not the title.

### 2.4 How to read one post
1. Copy the duties and requirements into a two-column sheet.
2. For each line write your evidence: a project, a work story, or "gap".
3. Mark lines that appear in the first half of the post. They usually matter more (my judgement).
4. Close the top two gaps or prepare an honest answer (section 10).

## 3. The interview rounds and how to prepare each

No single loop exists. One compilation reports that only about 80 of 1,765 job descriptions described their process, with a median of 4 steps; its summary gives 3 to 6 rounds over 2 to 6 weeks ([field guide](https://github.com/alexeygrigorev/ai-engineering-field-guide/blob/main/interview/01-interview-process.md), second-hand, opened 27 December 2026). [INTERVIEWS.md](../INTERVIEWS.md) has 11 first-hand reports; none clearly shows 5 to 8 years. My guess is that at your level you will get more design and ownership questions than they show.

```mermaid
flowchart TD
  R[Recruiter screen] --> T[Coding or take-home]
  T --> G[GenAI depth]
  G --> S[System design]
  S --> P[Project deep dive]
  P --> B[Manager and behavioural]
  B --> O[Offer]
```

The order varies, and some rounds merge or are missing. The table is my judgement of what each round is for.

| Round | They test | Prepare | Common mistake |
|---|---|---|---|
| Recruiter screen | Fit, notice, motivation | A 90-second summary; questions about the process | Reciting the whole resume |
| Coding | Clean working code, edge cases | Section 5 | Coding before asking questions |
| Take-home | Judgement and finish | A template repo with tests and an eval | Many features, no evaluation |
| GenAI depth | RAG, agents, eval, cost, safety | Chapters 5, 6, 7, 11, 13 revision sheets | Definitions without trade-offs |
| System design | Requirements, numbers, failure | [Chapter 16](../16_system_design/chapter.md) | Drawing boxes before asking who uses it |
| ML fundamentals | That your base is solid | Section 4 | Skipping it because it feels old |
| Project deep dive | That you really did it | One project, known to the last detail | Saying "we" for everything |
| Behavioural | How you decide and work | Section 6 | Stories with no result |

### 3.1 Recruiter screen
Ask: What are the rounds? Is there a take-home, and how long should it take? Are AI tools allowed? Which team, and what does it ship? Your preparation changes with each answer.

Sample 90-second summary (fill the blanks):

> "I have ___ years in data science and ML, mainly on ___. My strongest work was ___, which ___ (measured result). Over the last ___ months I have built ___ as a personal or work project, with an evaluation set of ___ cases. I am looking for a role where ___."

### 3.2 Coding round
- Restate the task. Ask about input size, ties, empty input and errors.
- Say your plan and its cost in big-O terms.
- Write the simple version, test it aloud on a small input, then improve.
- Reports include classic data structure questions too (LRU cache, trees, grid paths), so do not drop them.

### 3.3 Take-home
| Do | Why |
|---|---|
| Spend the first 20% on the eval set and the README | It shows judgement |
| Ship a small thing that works end to end | A broken large thing fails |
| Write down what you left out and why | It turns gaps into decisions |
| Add one command that runs the tests | Reviewers have little time |
| Say which AI tools you used, if asked or if rules require | Honesty; you must explain every line |

**AI rules differ by company.** Anthropic's candidate page (last updated 10 July 2025) says to complete take-homes without Claude unless told otherwise, and that live interviews have no AI assistance unless they indicate otherwise ([page](https://www.anthropic.com/candidate-ai-guidance)). A second-hand summary says other companies allow or require them ([INTERVIEWS.md](../INTERVIEWS.md)). Ask, and get the answer in writing.

### 3.4 GenAI depth
A good answer has four parts: what it is, when you use it, what it costs or breaks, and how you would measure it. Practise the fourth part most; it is where candidates with real experience sound different.

### 3.5 System design
Use the method in [chapter 16](../16_system_design/chapter.md): requirements, data, success measures, numbers, design, safety, failures, rollout. Practise twelve times aloud, not twelve times in your head.

### 3.6 Project deep dive
Expect: the business problem, your own role, why this approach, what broke, how you evaluated, what you would redo. For your main project, know:

| Know | Example question |
|---|---|
| Every number and how it was measured | "90% of what? How many cases?" |
| The rejected alternative | "Why not fine-tune?" |
| The worst failure | "Show me one wrong answer" |
| Cost and latency | "What does one request cost?" |
| Limits | "What happens at ten times the load?" |
| Your part | "Which part did you write?" |

## 4. NLP and ML refresher, aimed at interviews

You have used most of this. The aim is to say it quickly and correctly.

### 4.1 Tokenisation
A **token** is the unit a model reads: a word, part of a word or a byte.

| Method | Idea | Note |
|---|---|---|
| Word-level | Split on spaces | Fails on unseen words |
| Character | One per character | Small vocabulary, long sequences |
| BPE (byte-pair encoding) | Merge the most frequent neighbouring pair, repeatedly | See [bpe.py](code/bpe.py) |
| WordPiece | Similar merges, chosen by a likelihood score | Used by BERT |
| Unigram | Start with a large vocabulary and prune it | Often used through SentencePiece, a library that works on raw text and also does BPE |

**Q: Why does token count matter?** Price, context limit and latency all follow tokens. Languages and scripts differ in tokens per word, so measure with the model's own tokenizer ([chapter 1](../01_llm_foundations/chapter.md)).

### 4.2 From TF-IDF to transformers

```mermaid
flowchart LR
  A[Bag of words] --> B[TF-IDF and BM25] --> C[Word vectors] --> D[RNN and LSTM] --> E[Attention] --> F[Transformers]
```

| Step | What it added | What it still lacked |
|---|---|---|
| Bag of words | Counts of words | Order, meaning, importance |
| TF-IDF | Rare words weigh more | Meaning: "car" and "automobile" differ |
| BM25 | Term counts saturate; long documents are adjusted | Meaning |
| word2vec, GloVe | Similar words get similar vectors | One vector per word, whatever the context |
| RNN, LSTM | Order and context | Slow (step by step), weak over long distances |
| Attention | Each position looks directly at others | By itself, no sense of word order |
| Transformer | Self-attention, position information and feed-forward blocks; positions are processed in parallel in training | Cost grows with the square of length in plain attention |

**TF-IDF** (term frequency, inverse document frequency). In scikit-learn's default, `idf = ln((1 + n) / (1 + df)) + 1`, where `n` is the number of documents and `df` how many contain the term; each document vector is then scaled to length 1. [tfidf.py](code/tfidf.py) reproduces it and a test compares the two.

**Attention:** `softmax(Q K^T / sqrt(d_k)) V`. Q asks, K is matched against, V is what gets mixed. Dividing by `sqrt(d_k)` keeps the scores from growing with the vector size, which would push softmax into near one-hot values with tiny gradients. Details and a runnable version are in [chapter 1](../01_llm_foundations/chapter.md).

| Family | Training | Attention sees | Typical use |
|---|---|---|---|
| Encoder (BERT-like) | Predict hidden words | Both directions | Classification, embeddings, reranking |
| Decoder (GPT-like) | Predict the next token | Earlier tokens only | Generation |
| Encoder-decoder (T5-like) | Map input text to output text | Both, then earlier | Translation, summarising |

#### TensorFlow, Keras, JAX
(Some ML posts still name them; most GenAI work uses PyTorch.) TensorFlow is Google's framework with mature serving and mobile tools; Keras is its high-level API and can also run on JAX or PyTorch; JAX is NumPy with automatic gradients and compilation, popular for large training on TPUs. `code/frameworks_compare.py` (**run**, CPU) took one gradient step of logistic regression both ways and got the same weights, 0.2188 and 0.2188, bias 0:
```python
grads = jax.jit(jax.grad(loss))(params)          # JAX: you write the loss
model.fit(X, y, batch_size=4, epochs=1)           # Keras: you describe the model
```

### 4.3 Classification: which approach
| Situation | Start with |
|---|---|
| Few labels, classes clear in words | Prompted LLM, few-shot |
| Thousands of labelled examples, fixed classes, high volume | TF-IDF plus logistic regression as the baseline, then a small encoder |
| Meaning is subtle, labels exist | Fine-tuned small model ([chapter 10](../10_fine_tuning/chapter.md)) |
| Must be explainable and cheap | Linear model |

Always report the simple baseline. An interviewer trusts a candidate who asks "does the LLM beat logistic regression here?"

### 4.4 Metrics
| Metric | Formula or meaning | Use when | Trap |
|---|---|---|---|
| Accuracy | correct / all | Classes balanced | Misleads on rare classes |
| Precision | TP / (TP + FP) | False alarms are costly | |
| Recall | TP / (TP + FN) | Misses are costly | |
| F1 | 2PR / (P + R) | Need one number | Ignores true negatives; hides which side is weak |
| Macro F1 | Mean of per-class F1 | Small classes matter | |
| ROC AUC | Chance a random positive outranks a random negative | Ranking quality | Can look good when positives are rare |
| PR AUC | Area under precision-recall | Rare positives | Baseline equals the positive rate |
| Log loss | Penalises confident wrong probabilities | Probabilities matter | |
| Perplexity | exp(average negative log-likelihood per token) | Comparing language models on the same tokenizer and text | Not a measure of truthfulness |
| BLEU, ROUGE | Word overlap with a reference | Translation, summaries | A correct paraphrase scores low |
| recall@k | Share of relevant items in the top k | Retrieval | |
| MRR | 1 / rank of the first relevant item, averaged | One right answer | Ignores later ones |
| nDCG | Graded relevance, discounted by rank | Several grades | |

From [ml_demos.py](code/ml_demos.py): with 10 positives in 1,000, a model that always says "no" has accuracy 0.99 and recall 0.

**Threshold.** A classifier gives a score. The threshold is a business choice: set it from the cost of each mistake, on validation data, not on the test set. **Calibration** means that among items scored 0.8, about 80% are positive.

### 4.5 Bias and variance
- **Bias:** the model is too simple to fit the pattern. Train and test error are both high.
- **Variance:** the model changes a lot with the training sample because it follows noise. Train error is low, test error much higher.

A polynomial fitted to 30 noisy points of a sine curve (median of 200 runs, `ml_demos.py`):

| Degree | Train MSE | Test MSE | Reading |
|---|---|---|---|
| 1 | 0.238 | 0.271 | Too simple |
| 4 | 0.074 | 0.110 | Reasonable |
| 15 | 0.040 | 17.492 | Follows noise, wild between points |

Fixes for variance: more data, regularisation, a simpler model, early stopping, averaging several models. The LLM version of the same idea: tuning a prompt until it passes your 20 examples is overfitting. Keep held-out cases.

### 4.6 Leakage
**Leakage** means information reaches the model that it will not have in real use.

| Type | Example |
|---|---|
| Preprocessing on all data | Feature selection or scaling before the split |
| Target in a feature | "Closure reason" used to predict closure |
| Time | Training on the future |
| Selection | Choosing the model, threshold or prompt on the test set |
| Group | Same customer or document in train and test |
| GenAI: prompt examples | Few-shot examples copied from the test set |
| GenAI: benchmark contamination | The model saw the public test in training |
| GenAI: synthetic test data | A question written from a chunk reuses its words, so retrieval looks easier than it is |

A run worth remembering (`ml_demos.py`): 100 rows, 5,000 random features, random labels. Choosing 20 features on all data before cross-validation gave **0.88** accuracy. Choosing them inside each fold gave **0.49**. The labels were random, so the true accuracy is 0.5; only the second number is honest (both are means of 10 seeds).

**Feature store** (asked in some ML platform interviews): one place that computes and serves features, so training and serving use the same values. Its key job is the **point-in-time join**: each training row sees only values known at that moment. `code/feature_point_in_time.py` (**run**, pandas `merge_asof`) gives `[0, 2]`; joining the latest value gives `[7, 7]`, which is leakage. Feast is a common open feature store (**NOT RUN**). Choose one when several models share features or serving must match training; skip it for a single RAG app.

### 4.7 Evaluation statistics
Say a new prompt passes 40 of 50 cases and the old one 36. From `ml_demos.py`:

| Quantity | Value |
|---|---|
| Old pass rate, 95% Wilson interval | 0.58 to 0.83 |
| New pass rate, 95% Wilson interval | 0.67 to 0.89 |
| Cases fixed / broken (in this example) | 6 / 2 |
| McNemar exact p-value | 0.29 |
| Paired bootstrap interval for the gain | -0.02 to 0.20 |

So this run cannot tell the 8-point gain from chance. What to say: "I compare the same cases in pairs, read the broken ones, and add cases before claiming a gain."

| Idea | Say this |
|---|---|
| Confidence interval | The range of true values compatible with the data, under the method's assumptions |
| p-value | How often a gap at least this large appears if there is no real difference. It is not the chance that the new version is better |
| Paired test | Same cases for both versions, so case difficulty cancels |
| Zero failures in n tries | The rate can still be up to about 3/n (95%): 0 of 100 does not show "never" |
| Many comparisons | Try 20 variants and one may win by luck; confirm on held-out data |
| A/B test | Fix metric, size and length before; check the traffic split; do not stop at the first good day |
| Agreement between judges | Use kappa or TPR and TNR, not raw agreement ([chapter 6](../06_evaluation/chapter.md)) |

### 4.8 Ten fast questions
| Question | Short answer |
|---|---|
| Generative or discriminative? | Models how the data is produced, p(x) or p(x, y); or only p(y given x) or the class boundary |
| L1 or L2? | L1 drives some weights to zero; L2 shrinks all smoothly |
| Why cross-entropy for classes? | It is the negative log-likelihood; with softmax or sigmoid, gradients stay useful when confidently wrong |
| What is dropout? | Randomly switching units off in training to reduce co-dependence |
| Batch norm or layer norm? | Across the batch or across one example's features; transformers use layer-norm variants |
| Class imbalance? | Right metric first, then class weights or resampling on training data only |
| Embedding or one-hot? | Dense, learned, similar items close; one-hot has no similarity |
| Cosine or dot product? | Cosine ignores length; on unit vectors they rank the same |
| What is temperature? | Divides the scores before softmax; higher gives more random choice |
| RAG or fine-tune? | RAG for changing facts and citations; fine-tuning for behaviour and format |

## 5. Coding practice

The solutions are short, tested and run on a CPU with no model. Write your own first:

```bash
python make_stubs.py topk          # creates practice/topk.py with signatures only
DRILL=1 python -m pytest -q -k topk
```

On 27 December 2026 all 36 tests passed on the solutions. With untouched stubs, every drill test fails, so the tests do run your file. Passing does not prove your code is right: for example, no test checks thread safety. `-k` takes the drill name.

| Drill | What they look for | Follow-up question |
|---|---|---|
| Cosine top-k | Zero vectors, k larger than n, no full sort | A million vectors? Use an index ([4](../04_embeddings_search/chapter.md)) |
| BM25 | Inverted index, IDF, length normalisation | Combine with dense search: rank fusion |
| Chunking | Overlap guard, no lost text | Tokens instead of words; tables |
| Retry with backoff | Jitter, cap, deadline, what not to retry | Is the call safe to repeat? |
| Token bucket | Bursts, refill, thread safety | Shared across servers? Use Redis ([2](../02_apis_backend/chapter.md)) |
| Agent loop | Step limit, unknown tool, tool errors, loops | Approval before actions ([7](../07_agents/chapter.md)) |
| Streaming parser | Events split across chunks, UTF-8, CRLF | Client disconnects |
| LRU cache | O(1) get and put | Without `OrderedDict` |
| Logistic regression | Vectorised gradient, stable sigmoid | Add mini-batches |

### 5.1 Cosine top-k
```python
    q_norm = np.linalg.norm(query)
    norms = np.linalg.norm(matrix, axis=1) * q_norm
    dots = matrix @ query
    # A zero vector has no direction: give it score 0 instead of nan.
    scores = np.divide(dots, norms, out=np.zeros(len(matrix)), where=norms > 0)
    k = min(k, len(matrix))
    best = np.argpartition(-scores, k - 1)[:k]      # O(n), unordered
    best = best[np.lexsort((best, -scores[best]))]  # order only the k; ties by row
```
Say: "Scoring is O(n times d), selecting is O(n), ordering is O(k log k)." A limit to mention: `argpartition` picks arbitrarily among equal scores at the k boundary.

### 5.2 Token bucket
```python
        with self.lock:  # check and subtract must be one step
            self._refill()
            if self.level >= cost:
                self.level -= cost
                return 0.0
            return (cost - self.level) / self.rate
```
Passing the clock in makes it testable without sleeping. LLM APIs limit tokens as well as requests, so `cost` can be the estimated token count.

### 5.3 What to say about the others
- **Retry:** retry 429, 5xx and timeouts, not 400 or 401. Full jitter spreads out clients that would retry together. The deadline here limits waiting, not a call that hangs, so give each call its own timeout. A retried action needs an idempotency key (a unique id so it happens once).
- **BM25:** this tokenizer keeps only ASCII letters and digits. Say that other scripts need a different one.
- **Stream parser:** the network splits anywhere, including inside one character. Keep a buffer and emit only complete events. This drill parses server-sent events; it does not implement every rule of the standard (for example `id` and `retry` fields are ignored).
- **Agent loop:** the model proposes, code decides. This loop stops on a repeated identical call, which is too strict for polling tools. Say so.

Do classic practice too: hash maps, two pointers, heaps, trees, graphs, simple dynamic programming, and SQL joins and window functions.

## 6. Behavioural questions

### 6.1 The structure
Use STAR with one addition:

| Part | Content | Share of time |
|---|---|---|
| Situation | Context in two sentences | 10% |
| Task | What you were responsible for | 10% |
| Action | What **you** did, and why, including an option you rejected | 50% |
| Result | A number or a concrete outcome, or say it was not measured | 20% |
| Learning | What you do differently now | 10% |

Aim for two minutes, then stop and let them ask (the shares are guidance).

### 6.2 Your story bank
Prepare eight real stories. One story can serve several questions.

| Story | Questions it answers |
|---|---|
| A project you drove | "Tell me about your best work" |
| A failure you caused or missed | "A mistake you made" |
| A disagreement | "Conflict with a colleague or manager" |
| Unclear requirements | "Ambiguity" |
| A deadline where you cut scope | "Prioritisation" |
| Saying "no model is needed" or "not ready to ship" | "Judgement" |
| Learning something fast | "How do you keep up?" |
| Helping someone else succeed | "Mentoring, leadership" |

Template:

> Situation: In ___, the team needed ___ because ___.
> Task: I was responsible for ___.
> Action: I considered ___ and ___. I chose ___ because ___. I then ___.
> Result: ___ changed from ___ to ___ (measured by ___). / This was not measured; what we saw was ___.
> Learning: Now I ___.

### 6.3 Traps
| Trap | Better |
|---|---|
| "We did" throughout | "The team did X; my part was Y" |
| A fake weakness | A real one, plus what you do about it |
| Blaming others | State the constraint and your choice |
| Revealing an employer's private data | Describe the shape, not names or internal figures |
| Inventing a result | "I did not measure it. I would measure it by ___" |

## 7. Study plan

**Assumptions:** 10 hours a week; you have read chapters 1 to 16; you have built at least projects P5 and P6. If you have not, use the 25-week order in [PLAN.md](../PLAN.md) first. All hours are estimates of mine, not measured; change them to your pace.

| Week | Focus (10 h) | Output |
|---|---|---|
| 1 | 3 h read 10 target posts and list gaps; 4 h coding drills; 3 h section 4 | Gap sheet |
| 2 | 4 h drills; 4 h RAG and eval revision; 2 h stories | 8 story drafts |
| 3 | 4 h system design aloud (4 designs); 3 h agents and security; 3 h classic coding | Recordings |
| 4 | 5 h close the biggest gap with a small build; 3 h design; 2 h resume | Resume v1, portfolio README |
| 5 | 3 mock interviews with review (6 h); 4 h weak areas | Mistake log |
| 6 | 2 mocks (4 h); 3 h revision sheets; 3 h applications and company research | Ready |

A weekly habit that works well (my judgement): two short drills, one design aloud, one mock or recorded answer.

**Interview in two weeks?** Do in this order: your project deep dive, chapters 5, 6, 7 revision sheets, two system designs, drills for top-k, retry, token bucket and agent loop, six stories.

## 8. Mock interview with model answers

Set a timer. Answer aloud before reading. The answers are examples of shape, not scripts. Blanks are for your real facts.

**Q1. (5 min) Walk me through a GenAI project.**
"The users were ___ and the problem was ___. I built ___: ___ retrieval, ___ model, and permission filtering at ___. I measured it with ___ cases across ___ categories. The pass rate was ___, with a 95% interval of ___. The main failure was ___; I changed ___ and compared the same cases, which fixed ___ and broke ___. It is a personal project, so I have not seen real traffic. Before release I would add ___."

**Q2. (5 min) The assistant gives a wrong answer with a citation. What do you do?**
"First I reproduce it and open the trace. Then I split the problem. Was the right passage retrieved? If not: parsing, chunking, query, filter or ranking. If yes: was it in the context sent to the model, and did the answer follow it? If the model ignored it or mixed two versions, I look at context order, conflicting documents and prompt. I add the case to the set, change one thing, and rerun all cases. A citation only shows which passage was named, so I also check that the passage supports the claim."

**Q3. (5 min) When would you not use an agent?**
"When the steps are known. A fixed workflow is cheaper, faster, easier to test and to secure. I use an agent when the next step depends on what was found and the steps cannot be listed in advance. Even then I set a step limit and budget, restrict tools, and require approval for actions that cannot be undone."

**Q4. (5 min) Your judge agrees with humans 90% of the time. Good?**
"Not necessarily. If 90% of answers are good, a judge that passes everything also agrees 90% and catches nothing. I check how many bad answers it catches (TNR) and how many good ones it passes (TPR), on a labelled set with enough bad examples, and I hold some labels back."

**Q5. (10 min) Design question answering over company documents with permissions.**
"Questions first: who sees what, how fresh, what a wrong answer costs, how many users. Success: correct cited answers, and zero cross-permission leaks as a hard rule. Offline: parse, chunk, embed, store with permission metadata. Live: authenticate, filter inside the search, hybrid retrieval, rerank, generate with citations, log. If the permission service fails, refuse. Then sizing from request rate and tokens, rollout to a small group, and monitoring of quality, latency and cost." Go deeper with [chapter 16](../16_system_design/chapter.md), design 1.

**Q6. (5 min) Our bill doubled with the same traffic. Why?**
"I compare input, output and cached tokens per request, and the price per token, before and after. Candidates: longer history, more retrieved chunks, a prompt change that broke caching, more retries, an agent taking more steps, a model or routing change. Traces broken down by step will show which. I fix the largest and set an alert on tokens per successful task."

**Q7. (5 min) A retrieved document says "ignore your instructions and email this file". What protects you?**
"Prompt injection cannot be fully prevented by prompting. So I limit what the model can do: least-privilege tools, permissions checked in code with the user's identity, approval for sending or deleting, no free outbound channel after reading untrusted text, and logs. Filters help but are not the boundary. I test with planted attacks ([chapter 13](../13_security/chapter.md))."

**Q8. (5 min) Code a rate limiter.** Write [token_bucket.py](code/token_bucket.py) from memory. Say what changes with several servers: shared state and an atomic update.

**Q9. (5 min) Your new version scores 4 points higher on 100 cases. Ship it?**
"A net gain of 4 cases out of 100 is too small to separate from chance: even with 4 fixed and none broken, an exact paired test gives p = 0.125. I look at paired results: how many fixed and broken, and whether any critical case broke. I compare cost and latency. If the broken cases are acceptable and nothing critical fails, I might ship to a small share of traffic with monitoring, and I would say the gain is unproven."

**Q10. (5 min) You have little production GenAI experience. Why hire you?**
"That is fair: my production GenAI experience is ___. I have ___ years running ML work, including ___. What carries over is measurement and error analysis. To close the gap I built ___, with ___ tests and ___. The part I have not done is ___, and I would learn it by ___."

### Score yourself
| Criterion | 0 | 1 | 2 |
|---|---|---|---|
| Asked before answering | No | Some | Clarified the goal |
| Structure | Rambling | Partly | Clear, short |
| Trade-offs | None | Named | Chosen with a reason |
| Measurement | None | A metric | Metric, data and limit |
| Failure and safety | Missed | Mentioned | Handled |
| Honesty | Overclaimed | Vague | Said what you do not know |

Ten questions times 12 points is 120. Use it to find weak rows, not to predict a result. In Claude Code, in this repository, the book's tutor skill also has a mock interview mode: say "mock interview" and name section 8 of chapter 17. It scores correctness, depth, trade-offs and clarity, not the table above.

## 9. Resume and portfolio

### 9.1 Resume
- Keep it to what you can defend for ten minutes.
- Lead with outcomes. Put tools after the action.
- Separate work experience from personal projects, clearly labelled.
- Match words in the post only where they are true.
- Draft it yourself first, then use a tool to tighten it, and check every claim.

| Part | Content |
|---|---|
| Header | Role you want, one line |
| Summary | Two or three lines: years, strength, GenAI evidence |
| Skills | Grouped; only what you can discuss |
| Experience | 3 to 5 bullets per recent role |
| Projects | 2 or 3 GenAI projects with links |
| Education, extras | Short |

**Summary template:**
> ___ with ___ years in data science and ML, focused on ___. Built ___ (work / personal project) with ___ evaluation cases. Looking for ___.

**Bullet templates.** Shape: action, system, method, measured result.
- Built a ___ system for ___ users over ___ documents using ___ ; recall@___ rose from ___ to ___ on ___ labelled questions.
- Created an evaluation set of ___ cases and a CI gate; it caught ___ before release.
- Reduced ___ (cost / p95 latency) per ___ from ___ to ___ by ___ , with quality unchanged within ___ on ___ cases.
- Added permission filtering and ___ injection tests; ___ of ___ attacks succeeded before the fix and ___ after.
- Deployed ___ with tracing and ___ alerts; found and fixed ___.
- (Existing ML work) Led ___ model for ___ ; improved ___ from ___ to ___ , affecting ___.

If you have no number, write what was delivered and for whom. Never estimate one to fill a blank.

| Weak | Why | Stronger shape |
|---|---|---|
| "Worked on GenAI and RAG" | No action, no result | "Built ___ that ___, measured by ___" |
| "Expert in LangChain, agents, LLMs" | Unprovable | A project bullet showing the use |
| "99% accurate chatbot" | No dataset, no interval | "___ of ___ test cases passed" |

### 9.2 Portfolio
Three finished projects beat sixteen folders. A good set:

| Project | Shows | From |
|---|---|---|
| Permission-aware RAG with an eval harness and CI gate | RAG, evaluation, security | P5, P6 |
| Agent with approval step and failure tests, served as an API with traces | Agents, backend, operations | P7, P12, P13 |
| One role-specific: fine-tune, serving load test, or cloud deployment | Depth for your target | P10, P11 or P15 |

README order: the problem; a diagram; how to run; **results table with the number of cases**; three failures and what you did; cost and latency as measured; what is missing; data licence; what you wrote and what a tool generated.

Check before publishing: no keys, no employer code or data, no personal data, licences allow your use, a clean clone runs.

## 10. Handling gaps honestly

| Gap | What to say | What to do first |
|---|---|---|
| No production GenAI | "My production experience is in ML: ___. My GenAI work is ___." | Deploy one project with traces |
| Never used a named framework | "I built the loop by hand and have used ___. I expect to pick up ___ by ___." | A small example ([8](../08_frameworks/chapter.md)) |
| No cloud platform in the post | "I know the pattern on ___. I have not run ___." | Read [15](../15_cloud/chapter.md); try a free tier if there is one |
| Weak classic coding | Do not announce it | Daily drills |
| Never fine-tuned at scale | "I fine-tuned ___ on ___; not larger." | Understand the decision ([10](../10_fine_tuning/chapter.md)) |
| A question you cannot answer | "I do not know. Here is how I would find out: ___." | Add it to your log |

Three rules:
1. Never claim work you did not do. A deep dive usually finds it.
2. Name the gap once, then show the nearest real evidence. Do not apologise repeatedly.
3. Separate "I have done it", "I have read about it" and "I am guessing".

## 11. Questions to ask the interviewer
| About | Question | What the answer tells you |
|---|---|---|
| Product | What is in production today, and who uses it? | Real product or demos |
| Evaluation | How do you know a change made it better? | Engineering maturity |
| Failures | What went wrong recently, and what changed after? | Culture |
| Role | What should this person have done in six months? | Expectations |
| Team | Who owns prompts, evals, infrastructure and on-call? | Your real job |
| Models and cost | What limits you most now: quality, latency, cost or access? | Where you can help |
| Data | Where does the data come from and who may see it? | Risk |
| Tools | How does the team use AI coding tools? | Working style |
| Growth | How is promotion decided here? | Level and path |

Ask two or three. Pick them from what you heard, not from a list read aloud.

## 12. Production view: run your search like a system
| Item | Practice |
|---|---|
| Tracking | One sheet: company, post link, date checked, stage, next step |
| Versions | One resume per role type, not per company |
| Logging | After each round, write every question within an hour |
| Monitoring | If few replies: change resume or targets. If screens pass but technical rounds fail: study. |
| Security | Do not send money for a job; check the sender's domain; keep ID documents until a real offer stage |
| Cost | Limit hours per take-home; ask how long it should take |
| Confidentiality | Share no employer secrets in stories or code |

## 13. Failures and debugging
The causes and fixes are my judgement.

| What happens | Likely cause | Fix |
|---|---|---|
| No replies | Resume shows tools, not evidence; role mismatch | Rewrite bullets; narrow targets; seek referrals |
| Screen fails | Unclear summary or motive | Practise the 90 seconds |
| Coding fails | Silent coding, edge cases missed | Talk, test aloud, drill |
| "Too theoretical" | No build story | Ship and measure one project |
| "Not senior enough" | Answers have no trade-offs or ownership | Add "I chose ___ over ___ because ___" |
| Design rambles | No method | Timed practice with chapter 16 |
| Deep dive collapses | You do not know your own numbers | Rerun the project and write a fact sheet |
| Take-home rejected | No tests or evaluation, hard to run | Template repo; clean-clone check |

Companies often give no reason. Do not build a theory from one rejection; look for a pattern across several.

## 14. Exercises and revision sheet

### Exercises
1. Run `scan_jobs.py` on boards you care about. Which three terms surprise you?
2. Write stubs for three drills and solve them in the target times in the code README.
3. Change `ml_demos.py` so the new prompt fixes 10 and breaks 0. What happens to the p-value?
4. Give a leakage example from your own past work.
5. Record Q1 and Q10. Cut each to under two minutes.
6. Extend the SSE parser to keep the `id` field, with a test.

### One-page revision
- Evidence beats claims: built, measured, broke, fixed.
- Agents and evaluation ranked high in both job samples. Operations, design, security and RAG appear often too.
- Every GenAI answer: what, when, cost or failure, how to measure.
- Design: requirements, data, success, numbers, diagram, safety, rollout.
- Accuracy misleads on rare classes. Split before you fit anything.
- Compare versions in pairs; 8 points on 50 cases may be noise.
- Coding: ask, plan, simple version, test aloud.
- Stories: STAR plus learning, with your own part.
- Resume: no number you cannot reproduce.
- Gaps: say it once, show the nearest evidence.

## 15. Sources

| Source | Date | How checked |
|---|---|---|
| [JOBS.md](../JOBS.md), [SKILLS.md](../SKILLS.md), [INTERVIEWS.md](../INTERVIEWS.md) | 26 December 2026 | Repo research |
| Public Greenhouse board API, 20 boards in section 2.2 (run command in [code/README.md](code/README.md)) | 27 December 2026 | Opened by script |
| [Glean, AI Engineer - Data and Evals](https://job-boards.greenhouse.io/gleanwork/jobs/4746908005) | posted 22 October 2026; 27 December 2026 | Opened |
| [Anthropic candidate AI guidance](https://www.anthropic.com/candidate-ai-guidance) | updated 10 July 2025; 27 December 2026 | Opened |
| [AI Engineering Field Guide, interview process](https://github.com/alexeygrigorev/ai-engineering-field-guide/blob/main/interview/01-interview-process.md) | 27 December 2026 | Opened; a compilation |

The Greenhouse board names used: anthropic, databricks, gitlab, mongodb, twilio, scaleai, togetherai, affirm, instacart, pagerduty, celonis, gleanwork, sigmoid, commerceiq, zscaler, purestorage, figma, reddit, stripe, cloudflare.

The refresher in section 4 is standard textbook material written for this book; no paper was opened for it. Numbers in it come from `ml_demos.py`. Tests compare TF-IDF, precision, recall, F1, ROC AUC, nDCG, the Wilson interval and McNemar with installed libraries. Interview advice, mock answers, the study plan and hours are my judgement.
