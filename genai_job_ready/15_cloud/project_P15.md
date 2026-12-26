# Project P15: put the P5 policy assistant on one managed cloud and compare cost

Build it yourself on top of P5. No full solution unless you ask.

## Business problem
The compliance team liked your laptop demo. Now it must run inside the company cloud, with company login, no public data path, and a monthly cost that someone has approved. You must also say what the same system would cost in one other way of running it.

## Data
- The P5 corpus: public RBI circulars with your made-up roles and restricted flags. Keep your list of URLs and dates.
- The P5/P6 golden set of questions, including unanswerable and restricted ones.

## Before you spend money
- Read the free-tier and pricing pages of your chosen cloud on the day you start. Do not rely on old blog posts.
- Set a budget alert first. Use a small subset of documents.
- Write the teardown commands (or `terraform destroy`) before you create anything. Vector stores, endpoints and provisioned capacity can bill while idle.
- No card or account? Do milestones 1, 2, 7 and 8 offline with fakes and `terraform test`, and say clearly in your README that nothing was deployed.

## Architecture
Object storage, ingest job, managed index (Knowledge Base, AI Search, Vector Search or pgvector), API in a container or function, hosted model with a guardrail, cloud login for users, roles for services, logs and alarms. Pick **one** cloud.

## Milestones
| # | Deliverable |
|---|---|
| 1 | Design page: requirements, diagram, region and processing type of every data flow, with links |
| 2 | Terraform for identity, storage, index, app and logging; `validate` and `test` pass |
| 3 | Ingest with metadata for groups and "current"; updates and deletes work |
| 4 | API with login; groups taken from the token; filter inside the search |
| 5 | Model call with retries, turn limit, guardrail, token logging |
| 6 | Golden set on the cloud version, compared with your P5 scores |
| 7 | Cost table: measured tokens per request, today's prices, at 1x and 10x traffic |
| 8 | Comparison: same workload on a second pricing option (provisioned, another model, another cloud or self-hosted), on paper |
| 9 | Teardown, and proof that nothing is left running |

## Acceptance tests
- A user without the restricted role never receives a restricted chunk, on 20 probes including injection attempts.
- A request with a forged group in the body changes nothing.
- A deleted document is not cited after the next sync.
- A forced 429 gives a clear message and no crash.
- No secret appears in code, Terraform variables files or logs.
- Calls work from inside your network; the public endpoint is refused (if you can deploy private networking; if not, state it).
- `terraform destroy` completes.

## Metrics to report
| Metric | P5 laptop | Cloud |
|---|---|---|
| Retrieval recall@5 | | |
| Answer faithfulness (chapter 6) | | |
| Correct refusals | | |
| Latency p50 and p95, time to first token | | |
| Input and output tokens per question | | |
| Cost per 1,000 questions | | |
| Fixed cost per month when idle | | |

Change one thing at a time between runs.

## Hints
- Start with the model call, then retrieval, then permissions, then networking. Networking first will block you for days.
- Log the model ID, region or profile, token counts and stop reason for every request.
- Compare the managed RAG service with your own chunking: same questions, same scorer.
- Include the cost of the evaluation runs themselves.

## Stretch goals
- Shadow or canary release of a second model with a rollback rule.
- Batch inference for the nightly evaluation.
- A Databricks or PySpark ingest path for 100,000 documents (generate them by copying and editing).
- The same app on a second cloud behind one interface.

## Mock interview questions
1. Why this cloud, and what would make you choose another?
2. Where exactly is a question processed? Show the evidence.
3. What happens when the model is throttled? When the region has an outage?
4. Which role can read the documents? Show the policy.
5. What costs money when nobody uses the app?
6. How would you know next month that quality dropped?
7. What did the cloud version do worse than your laptop version?

## Resume bullet template
Use only numbers you measured. State that it is a personal project.

> Personal project: deployed a permission-aware RAG assistant on ___ (___, ___, Terraform); ___ documents; recall@5 ___; p95 latency ___ s; cost ___ per 1,000 questions; ___ of ___ leak probes blocked.
