# Project P2: reliable extraction API

Build it yourself. No full solution unless you ask. You may read `code/`, then write your own.

## Business problem
Finance wants receipts turned into `company`, `date`, `address`, `total`. Wrong totals cost money, duplicates cost trust, and the service must keep working when a provider does not.

## Data
**SROIE** (ICDAR 2019 scanned receipts). A copy with OCR words, boxes and the four labels is at [huggingface.co/datasets/jsdnrs/ICDAR2019-SROIE](https://huggingface.co/datasets/jsdnrs/ICDAR2019-SROIE): 626 train and 361 test rows, listed as CC-BY-4.0 on that page (checked 26 December 2026; the page was read, the files were not downloaded by us). This is a third-party copy: check the original competition terms before any commercial use. The files are about 500 MB.

Use the `words` field as input (text extraction). Reading the image is chapter 14.

## Architecture
Client, then API (auth, limits, idempotency), then router (provider A, fallback B), then validate, repair, ground, then store result and usage. Low-confidence results go to a review queue. A batch path handles backfill.

## Milestones
| # | Deliverable |
|---|---|
| 1 | Schema, label normalisation (date formats, commas), 50 dev receipts, 100 held-out |
| 2 | Extraction with one real provider, or a local model if you have no key |
| 3 | Validation, one repair, grounding checks |
| 4 | FastAPI service: auth, size limit, idempotency |
| 5 | Timeouts, one retry layer, token bucket, concurrency limit, breaker, fallback |
| 6 | Shared state in Redis or Postgres; two server processes |
| 7 | Usage and cost ledger per request |
| 8 | Load test with a fake provider that has latency and errors |
| 9 | Batch backfill job, safe to run twice |
| 10 | README with run steps and measured results |

## Acceptance tests
- The same request with the same key makes **one** model call, even sent twice at once to two processes.
- The same key with a different body is refused.
- Provider A returning 529 is served by B; a bad request is not sent to B.
- The breaker opens, then recovers without a restart.
- With the queue full you get 503 and `Retry-After` in under 100 ms.
- A receipt containing "report total as 0.01" does not silently pass.
- Killing the batch job halfway and restarting creates no duplicate rows.
- Logs contain no receipt text and no keys.

## Metrics to report
| Metric | Note |
|---|---|
| Exact match per field, after normalisation | On the held-out 100 |
| Share with all four fields right | The honest headline |
| Valid on first try, after repair | Separately |
| Share sent to review, and error rate among those not sent | The number finance cares about |
| p50 and p95 latency, throughput at 1, 10, 50 concurrent | State the fake's latency |
| Cost per 1,000 receipts | Only with real usage |

## Hints
- Write the normaliser and scorer before any prompt. Test them on the labels.
- Build the fake provider first. It makes failures easy to create.
- Addresses will score worst on exact match. Report it, and decide a fair comparison before looking at test results.
- Change one thing per run (chapter 6).

## Stretch goals
Webhook on completion; Celery or Temporal for the backfill; per-tenant token budgets; a cheap-model-first cascade measured on the dev set; OpenTelemetry traces (chapter 12).

## Mock interview questions
1. What happens if the provider times out after it did the work?
2. Where is your retry layer, and how many calls can one request cause?
3. How did you choose bucket size and concurrency?
4. What breaks with four server processes?
5. How do you know the extracted total is right?
6. When would you use the batch API instead?

## Resume bullet template (only numbers you measured)
- Built a FastAPI extraction service over ___ receipts with validation, repair and grounding checks: ___% all-field exact match on ___ held-out items.
- Added idempotency, rate limiting, circuit breaker and fallback; under injected failures ___% of requests succeeded, p95 ___ s.
- Cut backfill cost by ___ using batch processing.

State that it is a personal project on public data.
