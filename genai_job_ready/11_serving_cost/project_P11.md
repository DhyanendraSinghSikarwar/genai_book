# Project P11: serve a model and load test it

Build it yourself. No full solution is given unless you ask.

## Business problem
Acme's support assistant must answer 10,000 questions a day inside a latency target. Finance asks: API or our own GPU? Answer with measurements.

## Data and model
- An open-weight instruction model; check its licence and record the version (example: a Qwen2.5 7B variant).
- 300 to 1,000 prompts whose **lengths match your use case**. Build them from the Bitext customer support set used in P3 (check its licence), plus a long shared system prompt. Or generate your own and say so.
- A 100-item quality set from P6.

## Hardware
A rented or free GPU for a few hours. **Set a spending limit and a shutdown timer first.** No GPU: do milestones 1 to 6 with llama.cpp on CPU and say clearly that numbers are CPU numbers.

## Architecture
Load generator, then your gateway (key, limits, logging), then the engine (vLLM or SGLang), then metrics (Prometheus, a dashboard).

## Milestones
| # | Deliverable |
|---|---|
| 1 | Workload sheet and SLO, written before any test |
| 2 | Memory sizing on paper, then compared with what the engine reports |
| 3 | Server running behind a gateway with an API key |
| 4 | Baseline: rising request rate until the SLO breaks |
| 5 | Three changes, one at a time (for example prefix cache, quantized weights, speculative decoding or batch limit) |
| 6 | Quality set rerun for every change that could affect answers |
| 7 | Cost per request, break-even against an API, recommendation |
| 8 | Optional: two LoRA adapters, or autoscaling on queue depth |

## Acceptance tests
- One command starts the server; one command runs the load test.
- Every result table states hardware, model, format, engine version, flags, prompt and output lengths, request rate and number of requests.
- Each comparison changes one thing and is repeated at least three times; show the spread.
- At least one point beyond saturation is shown.
- A request without a key is refused; an oversized request is refused.
- Only your gateway is reachable from outside; the engine port is not, on any path.
- A cached answer or cached prefix of one tenant is never served to another, and a test shows it.
- The quality set does not drop below the limit you wrote in milestone 1.
- The GPU is shut down at the end; report what you spent.

## Metrics to report
TTFT and TPOT p50 and p95, latency p95, output tokens per second, goodput (requests meeting the SLO per second), errors, KV cache use, preemptions, prefix cache hit rate, quality score, cost per 1,000 requests.

## Hints
- Use open-loop (arrival rate) tests for capacity; closed-loop tests hide queueing.
- Warm up before measuring. Randomise prompts, or the prefix cache will flatter you.
- Check output lengths are the same across runs, or TPOT and throughput cannot be compared.

## Stretch goals
Compare vLLM and SGLang fairly; tensor against data parallel on two GPUs; a router between a small and a large model with an evaluation gate; scale from 1 to 2 replicas during a test and time the cold start.

## Mock interview questions
1. Where did the time go for one request?
2. Which change helped most, which did nothing, and why?
3. How did you choose the SLO and the request rate?
4. At what volume does self-hosting win? How sensitive is that to your assumptions?
5. What happens at 3 times the peak?
6. How would you roll out a new model version?

## Resume bullet template (fill only with numbers you measured)
- Served ___ on ___ with ___; sustained ___ requests/s at p95 TTFT ___ s (input ___ tokens, output ___).
- Raised goodput by ___% through ___, with quality ___ on a ___-item set.
- Built a cost model showing break-even against a hosted API at ___ requests a day under stated assumptions.

State that it is a personal project.
