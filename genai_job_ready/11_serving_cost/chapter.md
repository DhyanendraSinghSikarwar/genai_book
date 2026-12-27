# Chapter 11: Serving, cost and latency

Checked on 27 December 2026. Code: [code/](code/). Project: [project_P11.md](project_P11.md). Voice version: [spoken.md](spoken.md).

**Serving** means running a model so that many users can call it. This chapter is about making that fast and affordable, whether you host the model or call an API.

## 0. Chapter plan
- You will be able to: explain where time and money go, size a GPU, choose an engine, tune it, load test it, and decide API or self-host with numbers.
- Order: problem, theory, steps, variations, tools, production, code, failures, interview, exercises, sources.
- Time: about 2 weeks at 10 hours a week, including the project.
- What ran: everything on a 4-core CPU (shared with other work) with small models. **Every GPU command in this chapter is NOT RUN.** CPU timings show mechanisms, not production speed.

## 1. The business problem

Acme's support assistant works. Now 10,000 questions a day arrive. Three complaints follow:

| Who | Complaint | What they really mean |
|---|---|---|
| User | "It takes forever to start answering" | Time to first token is high |
| Finance | "The bill tripled" | Cost per request and volume |
| Security | "Data must not leave our network" | Maybe self-host |

An example request: 3,500 input tokens (instructions, retrieved text, question) and 350 output tokens. At Claude Sonnet 5.6 list price (USD 2 and USD 10 per million) that is USD 0.0105, or about USD 3,150 a month at 10,000 a day. Success means: a stated latency target met at peak, a known cost per **successful** request, and no drop in quality on your evaluation set ([chapter 6](../06_evaluation/chapter.md)).

## 2. Theory

### 2.1 One request, two phases
```mermaid
flowchart LR
  Q[Request] --> W[Wait in queue] --> P["Prefill: read the whole prompt at once"] --> T1[First token] --> D["Decode: one token per step, repeated"] --> E[Done]
  P --> K[(KV cache)]
  D <--> K
```

- **Prefill** processes all prompt tokens in parallel. It is heavy on arithmetic (**compute-bound**).
- **Decode** produces one token per step. Each step reads all the weights from memory to do little arithmetic, so it is usually limited by memory speed (**memory-bound**).
- Attention and the KV cache are explained in [chapter 1](../01_llm_foundations/chapter.md).

### 2.2 Words you need
| Term | Meaning |
|---|---|
| TTFT | Time to first token: queue wait plus prefill |
| TPOT (or ITL) | Time per output token after the first (inter-token latency) |
| Latency | TTFT + TPOT × (output tokens − 1) |
| Throughput | Tokens or requests finished per second, over all users |
| p50, p95, p99 | Half, 95%, 99% of requests are at least this fast |
| SLO | Service level objective: the target, for example "p95 TTFT under 1 s" |
| Goodput | Throughput counting only requests that met the SLO |
| KV cache | Stored keys and values of earlier tokens, so they are not recomputed |
| Batch | Sequences processed together in one step |
| Replica | One running copy of the model server |
| Quantization | Storing numbers with fewer bits |
| LoRA adapter | A small set of extra weights that changes a base model ([chapter 10](../10_fine_tuning/chapter.md)) |

### 2.3 Throughput against latency
Putting more requests in a batch shares the memory reads, so total tokens per second rise. Each step also gets a little slower, so each user's TPOT rises. When the batch or the memory is full, requests queue and TTFT rises sharply.

**Little's law** links the three: requests in flight = arrival rate × average latency. **Example:** 5 requests a second × 6 s = 30 requests in flight. Your server must hold that many KV caches.

### 2.4 GPU memory sizing, worked
Memory = **weights + KV cache + working memory and overhead**.

- Weights = parameters × bytes per parameter (16-bit: 2; 8-bit: 1; 4-bit: 0.5, plus a little).
- KV per token = 2 (keys and values) × layers × **key/value heads** × head size × bytes.
- KV total = KV per token × tokens held at once across all requests.

Qwen2.5-7B-Instruct, from its published files: 28 layers, 4 key/value heads (not 28: **grouped-query attention** shares them), head size 128, weights 15.23 GB.

| Step | Arithmetic | Result |
|---|---|---|
| KV per token, 16-bit | 2 × 28 × 4 × 128 × 2 | 57,344 bytes |
| Example load | 100 requests × 4,000 tokens × 57,344 | 22.94 GB |
| Weights + KV | 15.23 + 22.94 | 38.17 GB |
| With 10% headroom (assumed) | 38.17 / 0.9 | 42.4 GB |

So a 24 GB card cannot serve that load with 16-bit weights; it holds about 27 such requests. With 8-bit weights about 60, and with 8-bit KV as well about 121 (`sizing.py`; arithmetic only, real engines use somewhat different amounts). **Lesson:** at high concurrency the KV cache, not the weights, is the limit.

### 2.5 Paged attention
An old design reserved one continuous block of the maximum length for every request. Most answers are far shorter, so most of the memory sat empty. **Paged attention** (the vLLM paper) stores the KV cache in small fixed blocks, like pages in an operating system, given out as tokens arrive. Blocks can also be shared, which makes prefix caching cheap.

In a simulation with a pool of 131,072 tokens, reserving 4,096 per request fits 32 requests; 16-token blocks fit 191, counted at their final lengths (`batching_sim.py`). Real engines must also handle requests that grow: when blocks run out, vLLM **preempts** a request (pauses it and by default recomputes it later).

### 2.6 Static against continuous batching
```mermaid
gantt
  title Static batching: a slot stays empty until the longest request ends
  dateFormat X
  axisFormat %s
  section Slot 1
  A (short) :a, 0, 2
  idle :done, 2, 8
  C :c, 8, 11
  section Slot 2
  B (long) :b, 0, 8
```
- **Static batching:** collect a batch, run it until the longest answer ends, then take the next.
- **Continuous batching:** after every step, remove finished sequences and admit waiting ones.

In the gantt above, C must wait until second 8 under static batching; with continuous batching it starts at second 2.

Simulation of 200 requests, 10% of them long, arriving faster than either policy can serve, so both build a queue (assumed step costs, so only the comparison matters):

| Policy | Finish (s) | Output tok/s | TTFT p95 (s) | Latency p95 (s) |
|---|---|---|---|---|
| Static | 177.6 | 151 | 136.6 | 140.0 |
| Continuous | 75.5 | 354 | 36.8 | 42.1 |

A long prompt's prefill can stall everyone's decode. **Chunked prefill** cuts it into pieces and mixes them with decode steps. In vLLM it is on by default where possible.

### 2.7 Prefix caching
If requests start with the same text (system prompt, tool list, few-shot examples, a long document), the server can reuse those KV blocks and skip that prefill.
- It matches from the start only: one different token early (a timestamp, a user name) loses everything after it.
- So order prompts **stable first, variable last** ([chapter 3](../03_prompt_context/chapter.md) has the measurement).
- It lowers TTFT and compute, not decode time.
- In shared services it can leak timing information between tenants. vLLM offers a per-request `cache_salt` to separate them (not tested here). Your gateway should set it from the authenticated tenant; vLLM says it is not a full isolation boundary.

### 2.8 Speculative decoding
```mermaid
flowchart LR
  D[Small draft model guesses k tokens] --> V[Big model checks all k in one pass]
  V --> A[Keep the matching ones]
  A --> F[Add one token from the big model] --> D
```
The check of k tokens costs about one decode step when memory is the limit. With greedy decoding the output is the same as the big model alone (apart from small floating-point differences); with sampling, rejection sampling keeps the same **distribution**. It helps only if many guesses are accepted and drafting is cheap. Variants: a small draft model, **n-gram** or prompt lookup (copy from the prompt; no extra model), **EAGLE** and **MTP** (a small head trained for, or built into, the target model).

### 2.9 Quantization for serving
How quantization works is in [chapter 10](../10_fine_tuning/chapter.md). For serving, choose a **format your engine and hardware can run**:

| Format | What it is | Where | Note |
|---|---|---|---|
| FP8 | 8-bit floating point weights, often activations and KV too | Recent NVIDIA GPUs; vLLM, SGLang, TensorRT LLM | Usual first step: small quality change |
| INT8 | 8-bit integers | many engines | Older hardware option |
| AWQ | 4-bit weights; protects the important weight channels | vLLM, SGLang, others | Create with LLM Compressor; AutoAWQ is deprecated |
| GPTQ | 4-bit weights, layer by layer with calibration data | vLLM, others | GPTQModel is the maintained library |
| GGUF | File **format** for llama.cpp and Ollama, holding many types (Q4_K_M, Q8_0, F16) | CPU, laptop, edge | Not a method by itself |
| NVFP4, MXFP4 | 4-bit floating formats | Newest GPUs | Check hardware support first |
| bitsandbytes | Quantize while loading | experiments | Often slower to serve |

Always rerun your evaluation set after quantizing. Weight-only 4-bit saves memory and memory reads; it does not shrink the KV cache unless you also quantize the KV.

### 2.10 Parallelism and disaggregation
| Type | Split | Use | Cost |
|---|---|---|---|
| **Tensor** | each layer's maths across GPUs | model too big for one GPU; faster steps | constant communication; fast links needed |
| **Pipeline** | layers across GPUs or nodes | very big models, uneven GPU counts | a token passes stage by stage; more latency |
| **Data** | full copies (replicas) | more throughput | each copy holds all weights |
| **Expert** | mixture-of-experts experts across GPUs | large MoE models | routing and balance |

Rule: fits on one GPU, use one GPU and add replicas. vLLM's guide says: too big for one GPU, tensor parallel in one node; too big for a node, add pipeline parallel.

**Disaggregated serving** runs prefill and decode on separate GPU pools and sends the KV cache between them. Each side can be tuned and scaled alone, and long prompts stop disturbing decode. vLLM's page says plainly that it **does not improve throughput** by itself and marks it experimental. It needs fast KV transfer and more moving parts, so it is for large fleets.

### 2.11 Many LoRA adapters on one base
Ten customers with ten fine-tunes do not need ten GPUs. The engine loads the base once and applies a small adapter per request; requests with different adapters share a batch. Limits: a cap on adapters active at once, a maximum rank, extra memory, some speed loss. Treat adapter loading at run time as an admin action; vLLM warns against enabling it outside a trusted setup.

## 3. How it works, step by step

| Step | Do | Output |
|---|---|---|
| 1 | Write the workload: requests a second at peak, input and output length (median and p95), share of repeated prefix | One page |
| 2 | Write the SLO: p95 TTFT, p95 TPOT, errors, quality bar | Targets |
| 3 | Start with an API unless a constraint forbids it | Baseline cost and quality |
| 4 | Pick the smallest model that passes your evaluation | Model |
| 5 | If self-hosting: size memory (2.4), pick engine and format | GPU choice |
| 6 | Load test with realistic lengths at rising request rates | Capacity per replica |
| 7 | Tune one thing at a time; rerun quality and load tests | Change log |
| 8 | Set autoscaling, limits, timeouts, dashboards, alerts | Production setup |

## 4. Variations: the levers

Order by effort: shorten prompts and output, cache, batch offline work, route, quantize, tune the engine, buy hardware.

### 4.1 Streaming
- **What:** send tokens as they are made ([chapter 2](../02_apis_backend/chapter.md)).
- **Use:** people waiting. **Not:** output that must be validated whole first.
- **Trade-off:** same total time and cost; the wait feels shorter.
- **Example:** 0.5 s TTFT with 6 s total is fine in chat; 6 s of blank screen is not.

### 4.2 Prompt caching at an API
- **What:** the provider reuses a repeated prefix and charges less.
- **Use:** long stable instructions or documents, repeated within minutes. **Not:** prompts below the minimum, or rare calls.
- **Trade-off:** a cache **write** costs more than normal input. On the Claude API: 5-minute write 1.25×, 1-hour write 2×, read 0.1× (0.05× for Opus 5.6 and Sonnet 5.6); minimum 512 tokens for these models.
- **Example:** `costs.py`, the 3,500-token request with a 2,000-token cached prefix at 90% hits costs USD 0.00718 instead of 0.0105. With **no** hits it costs 0.0115, more than without caching.

### 4.3 Exact and semantic response caching
- **Exact:** same request, stored answer. Safe if the key holds tenant, permissions, model, prompt version and every setting. Low hit rate for free text.
- **Semantic:** a *similar* question gets the stored answer. Higher hit rate, can be wrong. In [chapter 3](../03_prompt_context/chapter.md) a wrong match scored 0.944 while a good paraphrase scored 0.782, so no threshold got every case right.
- **Use:** public, slow-changing FAQ. **Not:** personal data, actions, or anything where a near miss is harmful.
- **Tools:** write it yourself on your vector store, or a gateway's feature. GPTCache exists, but its last PyPI release is August 2024.

### 4.4 Batch APIs
- **What:** send many requests as a job; results later.
- **Use:** nightly summaries, evaluations, backfills. **Not:** anyone waiting.
- **Trade-off:** half price at Anthropic and OpenAI; completion window 24 hours. Claude: up to 100,000 requests or 256 MB per batch, most finish within 1 hour, results kept 29 days, results come in any order.
- **Example:** `batch_claude.py` (NOT RUN).
- Self-hosted equivalent: run offline jobs at night with a large batch size, or vLLM's offline `LLM` class.

### 4.5 Model routing and cascades
- **Router:** choose the model before answering (rules, a small classifier, or an LLM).
- **Cascade:** try the cheap model; escalate if a check says it is not good enough.
- **Use:** mixed difficulty. **Not:** you cannot measure quality.
- **Trade-off:** escalated requests pay twice and wait twice. Self-reported confidence is weak; prefer checks such as schema validation, tests or retrieval scores.
- **Example:** measured in `cascade.py`:

Task: 40 made-up support messages, 4 categories. Cheap tier: an embedding model compares the message with a one-line description of each category. Expensive tier: Qwen2.5-1.5B. The escalation threshold was chosen on 20 messages; the table is the other 20.

| Policy | Accuracy | Sent to the large model | Seconds per message |
|---|---|---|---|
| Embedding only | 75% | 0% | 0.02 |
| Cascade | 90% | 15% | 0.43 |
| Large model only | 80% | 100% | 2.70 |

A rerun gave the same accuracies, with 0.26 and 1.64 seconds on a less loaded machine. The cascade beating the large model means 18 right against 16, on 20 items: too small to claim it. The cost and speed difference is solid. My first design used a 360M language model as the cheap tier; it answered "billing" for all 40 messages. Always measure the cheap tier alone.

### 4.6 Choosing model and output size
Smaller model, shorter answer (`max_tokens`, "answer in two sentences"), fewer retrieved chunks, lower reasoning effort. Thinking tokens are billed and decoded like any output. Distillation and fine-tuning a small model: [chapter 10](../10_fine_tuning/chapter.md).

### 4.7 API against self-hosting
| Choose an API | Choose self-hosting |
|---|---|
| Low or spiky volume | High, steady volume that keeps GPUs busy |
| Need the strongest models | An open model passes your evaluation |
| Small team | People who can run GPUs day and night |
| Contract and region rules can be met | Data must stay inside your network, or you need your own fine-tunes |

Formulas (all inputs in the example are made up except the API price):

- API cost per request = (input × input price + output × output price) / 1,000,000
- Self-host monthly cost = replicas × GPU price per hour × 24 × 30 + operations cost
- Break-even requests a day = self-host monthly cost / (API cost per request × 30)
- Self-host cost per million output tokens = GPU price per hour × 1,000,000 / (tokens per second × 3,600 × utilisation)

**Example:** 2 GPUs at USD 2 an hour plus USD 4,000 operations = USD 6,880 a month. Against USD 0.0105 a request the break-even is 21,841 requests a day; against the cached price 0.00718 it is 31,941. Assumed capacity (2,000 output tokens a second per replica, 50% utilisation) is 493,714 requests a day, counting output only.

| Requests a day | Cached API, USD a month | Self-host, USD a month |
|---|---|---|
| 1,000 | 215 | 6,880 |
| 10,000 | 2,154 | 6,880 |
| 50,000 | 10,770 | 6,880 |
| 200,000 | 43,080 | 6,880 |

The result depends mostly on **measured throughput, utilisation and operations cost**, and it compares two different models. State that in any interview.

## Tools in this chapter

| Tool | What it is | Choose it when | Practical here |
|---|---|---|---|
| **vLLM** | Widely used open engine: paged attention, continuous batching, prefix caching, LoRA, OpenAI-style server | Default for GPU self-hosting | `gpu/vllm_serve.sh`, NOT RUN |
| **SGLang** | Open engine with a radix-tree prefix cache, strong structured output and large-MoE support | Heavy prefix reuse, agent traffic; compare with vLLM on your load | `gpu/other_engines.sh`, NOT RUN |
| **TensorRT LLM** | NVIDIA's optimised engine | NVIDIA only, you want the last bit of speed and accept more setup | same, NOT RUN |
| **TGI** | Hugging Face's server, **now in maintenance mode** (only minor fixes) | Only to keep an existing deployment; new work: vLLM or SGLang | none |
| **llama.cpp** | C++ engine for GGUF, CPU and GPU, with `llama-server` | Laptop, edge, CPU, tight packaging | built and run |
| **Ollama** | One-command local model manager and server | Developer machines, demos, small internal use. Parallel requests per model default to 1 except on Apple's MLX | `gpu/ollama.sh`, NOT RUN |
| **LMDeploy** | Engine from the InternLM team (TurboMind) | You use its supported models and it wins your benchmark | NOT RUN |
| **Triton** | NVIDIA general inference server for many model types and frameworks; can host TensorRT LLM | A company serves vision, tabular and LLM models on one platform | NOT RUN |
| **NVIDIA Dynamo** | Coordinates vLLM, SGLang or TensorRT LLM across nodes: KV-aware routing, disaggregation | Large multi-node fleets | not tried |
| **Ray Serve** (`ray.serve.llm`) | Python serving framework with autoscaling and multi-model apps, on vLLM | Ray users, Python pipelines of several models | `gpu/ray_serve_app.py`, NOT RUN |
| **KServe** | Model serving on Kubernetes; `LLMInferenceService` with vLLM and llm-d | Kubernetes platform teams | `gpu/kserve.yaml`, NOT RUN |
| **LiteLLM, cloud AI gateways** | One entry point: keys, budgets, fallback, routing, logs | Several models or teams; see [chapter 2](../02_apis_backend/chapter.md) | `gateway.py` (own tiny version), run |
| **LLM Compressor, GPTQModel** | Make quantized checkpoints | Before serving a quantized model | NOT RUN |
| **vllm bench serve, GuideLLM, Locust, k6** | Load testing | Capacity planning; also your own script | `loadtest.py`, run |

Versions on PyPI on 27 December 2026: vllm 0.36.0, sglang 1.0.1, tensorrt-llm 1.3.0, lmdeploy 0.18.0, ray 2.61.0, kserve 0.21.0, litellm 1.115.1. These move fast: pin and recheck.

## 5. Production

### 5.1 Architecture
```mermaid
flowchart TB
  U[Clients] --> G["Gateway: auth, quotas, budgets, routing"]
  G --> C{Response cache}
  C -->|hit| U
  C -->|miss| LB["Load balancer, prefix-aware"]
  LB --> R1[Engine replica] & R2[Engine replica]
  G -->|overflow or outage| API[Managed API]
  B[(Batch queue)] --> R3[Offline workers]
  R1 & R2 --> M[(Metrics, traces, cost per request)]
  M --> AS[Autoscaler and alerts]
```

### 5.2 Scaling
- Scale on **waiting requests** or KV cache use, not CPU. `gpu/hpa.yaml` shows the shape.
- GPU pods start slowly (image, weights, warm-up). Keep a warm minimum, scale up early, scale down slowly. Scale to zero only if minutes of delay are acceptable.
- Send requests with the same prefix to the same replica so its cache is used (**prefix-aware routing**).
- Separate interactive and batch traffic.

### 5.3 Latency budget
Give each stage a share and measure it. Example for RAG: retrieval 100 ms, rerank 150 ms, queue 100 ms, TTFT 500 ms, then generation. Run independent tool calls in parallel. In agents, every step adds a full model call ([chapter 7](../07_agents/chapter.md)).

### 5.4 Monitoring
| Watch | Why | vLLM metric example |
|---|---|---|
| Waiting and running requests | saturation | `vllm:num_requests_waiting`, `vllm:num_requests_running` |
| KV cache use, preemptions | memory pressure | `vllm:kv_cache_usage_perc`, `vllm:num_preemptions` |
| Prefix cache hits | is caching working | `vllm:prefix_cache_hits` / `vllm:prefix_cache_queries` |
| TTFT, TPOT, latency p95 and p99 | the SLO | `vllm:inter_token_latency_seconds`, `vllm:e2e_request_latency_seconds` |
| Input and output tokens, cost per tenant | money | gateway logs |
| Quality, refusals, truncations | a cheap system that is wrong is not cheap | [chapter 12](../12_llmops/chapter.md) |

### 5.5 Security
- A raw engine port has no users or quotas: keep it private and put a gateway in front.
- Set `--api-key`, but do not rely on it. vLLM's security page says it protects only paths under `/v1`, `/v2`, `/inference` and `/cohere`; others, such as `/invocations` (which also runs inference), stay open. Let the gateway forward only the routes you need, and never expose admin or metrics endpoints.
- SGLang listens on 127.0.0.1 by default; set an API key before you expose it.
- Multi-node engine traffic is unencrypted and can be exploited; keep it on a private network (vLLM's own warning).
- Limit input length, `max_tokens` and rate per user: huge requests are a cheap denial of service and a bill attack ([chapter 13](../13_security/chapter.md)).
- Key every cache by tenant and permissions.
- Model files are supply chain: prefer safetensors, pin revisions.

## 6. Code

Full files are in [code/](code/). Commands and environment: [code/README.md](code/README.md).

### 6.1 Prefill, decode, KV cache, batching (`mechanics.py`)
```python
    out = model(prompt, use_cache=use_cache)
    ...
        if use_cache:
            out = model(nxt, past_key_values=cache, use_cache=True)
            cache = out.past_key_values
        else:
            out = model(ids, use_cache=False)  # re-reads everything each step
```
| Test (SmolLM2-360M, CPU, float32, 2 threads) | Result |
|---|---|
| 32 tokens after a 256-token prompt, with KV cache | 5.5 s, 120 ms a step |
| Same without cache | 60.6 s, 1,857 ms a step |
| Prompt 64 / 512 / 2,048 tokens: prefill | 0.69 / 3.26 / 14.89 s |
| Same prompts: decode step | 113 / 123 / 168 ms |
| Batch 1 / 4 / 8 / 16: total output tok/s | 6.8 / 9.9 / 14.1 / 18.8 |
| Same: time per step | 120 / 317 / 395 / 488 ms |

Read it as: the cache is worth about 11× here; prefill grows with the prompt while a step grows much less; a bigger batch gives more total speed and slower individual users.

### 6.2 Speculative decoding by hand (`speculative.py`)
```python
        fed = t_cache.get_seq_length()
        logits = target(guess[:, fed:], past_key_values=t_cache).logits
        passes += 1
        # choices[i] is the target's own token for position base + i
        choices = pick(logits[0, base - 1 - fed:])
        n = 0
        while n < k and choices[n] == guess[0, base + n]:
            n += 1
```
The cache is then cut back with `t_cache.crop(base + n)`.

Draft SmolLM2-135M, target SmolLM2-360M, 48 tokens, greedy. The first run is shown; a second run on the same loaded machine agreed closely.

| Method | Open question (s) | Copying task (s) | Target passes, open / copy |
|---|---|---|---|
| Plain greedy | 6.09 | 6.04 | 48 / 48 |
| By hand, k=2 (accepted 75% / 97%) | 5.69 | 5.25 | 20 / 17 |
| By hand, k=4 (accepted 57% / 89%) | 8.11 | 6.37 | 15 / 11 |
| transformers `assistant_model` | 7.73 | 4.26 | not counted |
| transformers prompt lookup | 8.60 | 3.83 | not counted |

All produced the same text as plain greedy. **Fewer passes did not mean less time:** on a CPU, checking 5 tokens is not as cheap as checking 1, and the draft model is not much cheaper than the target. Clear gains (30% or more in every run) came from the two transformers options on the copying task; on the open question they were slower than plain greedy. The hand-written loop moved with machine load: on the copying task k=4 was slower than plain greedy in these two runs, but took 3.64 s against 6.73 s and 3.68 s against 3.93 s in two later review runs. My first version printed different text for that task: it did not ban the end-of-text token while the baseline did. Compare like with like.

### 6.3 llama.cpp: quantization, server, load test
`build_llamacpp.sh` builds llama.cpp from source and converts SmolLM2-360M-Instruct to GGUF; `run_experiments.sh` runs what follows.

The machine was shared (load 5 to 7 on 4 cores), so treat differences under about 40% as noise unless repeated. A full review rerun at a lower, changing load kept the directions below but not the sizes. For example, F16 TPOT was 48 ms instead of 67, 8 slots reached 135 tok/s, the cached-prefix TTFT fell from 1.38 s to 0.08 s, and TPOT at 2 requests a second was 34 ms. The quality scores were identical.

**Quantization** (1 slot, 6 requests, 64 tokens; two runs agreed):

| Format | File (MiB) | TPOT p50 (ms) | Output tok/s | Right answers of 20 |
|---|---|---|---|---|
| F16 | 692 | 67 | 14 | 16 |
| Q8_0 | 369 | 23 to 24 | 37 | 15 |
| Q4_K_M | 259 | 37 to 39 | 23 to 24 | 11 |

**Surprise:** the 4-bit file was slower than the 8-bit one on this CPU, and clearly worse. Smaller is not automatically faster. Twenty questions is only a smoke test.

**Continuous batching slots** (16 requests, 8 at a time, Q8_0; two runs):

| Slots | Output tok/s | TTFT p50 (s) | TPOT p50 (ms) |
|---|---|---|---|
| 1 | 36 to 38 | 5.2 to 5.8 | 24 |
| 4 | 63 to 74 | 1.8 to 2.2 | 48 to 53 |
| 8 | 75 to 88 | 0.6 to 0.7 | 66 to 75 |

**Prefix cache** (633-token prompts sharing a long instruction, 8 requests, one run): TTFT p50 fell from 2.16 s with `--no-cache-prompt` to 0.12 s with the cache.

**Speculative decoding** (decode time in ms, three runs):

| Setting | Open question, 64 tokens | Copying task, 44 tokens |
|---|---|---|
| None | 1085 to 1758 | 745 to 1227 |
| `--spec-type draft-simple` with the 135M draft | 1803 to 2061 (42 of 61 accepted) | 886 to 961 (33 of 33) |
| `--spec-type ngram-simple` | 1485 to 1745 (nothing drafted) | 355 to 582 (30 of 48) |

The draft model made open generation slower in all three runs (in one by only 6%, which is noise). On the copying task it was faster in two runs and slower in one, so no conclusion. N-gram helped the copying task in all three.

**Arrival rate** (open loop, 4 slots, 24 requests each, one run): from 0.25 to 2 requests a second, TPOT p50 rose from 25 to 47 ms and latency p95 from 1.3 to 2.3 s. TTFT stayed low: this test did not pass saturation.

### 6.4 Gateway (`gateway.py`)
```python
    def key(self, tenant, task, body):
        # tenant, model/prompt version and every setting that changes the answer go in the key
        parts = [tenant, self.version, task, body]
        return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()
```
Run result: the first call went to the small model (308 ms), the repeat came from the cache, another tenant asking the same question missed the cache, and with the small backend down the call fell back to the large one. The answers themselves were poor: a 135M model is only a stand-in.

The gateway falls back only when a backend is unreachable, busy (429) or failing (5xx), not on a bad request. It is a sketch: it has no authentication, and the tenant is a function argument. In a real service take the tenant from the verified key or token.

## 7. Failures and debugging

| Symptom | Likely cause | Check | Fix |
|---|---|---|---|
| Out of memory at start | weights plus reserved memory too big | sizing arithmetic | quantize, smaller model, more GPUs, shorter `--max-model-len` |
| Out of memory or preemption under load | KV cache full | KV use, preemption count | cap length and concurrency, quantize KV, add replicas |
| TTFT p95 jumps | queueing, or long prompts | waiting requests; prompt length p95 | add replicas, trim prompts, chunked prefill, prefix cache |
| Gaps between tokens | long prefills mixed with decode | TPOT p99 | smaller token budget per step, disaggregate at scale |
| p99 doubled after a deploy | longer prompts or output, lost cache hits, new model or flags | compare token counts, cache hit rate, config diff | roll back, then fix |
| Cache hit rate near zero | something variable early in the prompt | diff two prompts | move it to the end |
| Speculation slower | low acceptance, or no spare compute | acceptance rate | better draft, n-gram only for copying tasks, or turn off |
| Quality fell after quantizing | format too aggressive, wrong chat template | evaluation set; template | higher bits, better calibration |
| Benchmark great, production poor | test used short, identical prompts | compare length distributions | replay real traffic shape |
| Bill up, traffic flat | retries, agent loops, thinking tokens, cache misses | tokens per request by type | budgets, step limits, alerts |

Debug order: tokens in and out, then queue time, then prefill, then decode, then everything outside the model.

## 8. Interview questions

### Conceptual
**Q1. What are TTFT and TPOT, and why does TTFT matter?** TTFT is the wait for the first token (queue plus prefill); TPOT is the time per later token. With streaming, users judge speed mostly by TTFT.

**Q2. Why is decode memory-bound?** Each step reads all weights to produce one token per sequence. Batching shares that read, so throughput rises.

**Q3. What limits concurrency?** Usually the KV cache: layers × KV heads × head size × 2 × bytes per value, times all tokens held.

**Q4. Continuous against static batching?** Continuous admits and removes sequences at every step, so short requests do not wait for long ones.

**Q5. What does paged attention solve?** Wasted and fragmented KV memory, by using small blocks that can also be shared.

**Q6. Does speculative decoding change quality?** Not the model's distribution if verification is exact (floating-point details can still change single outputs). Some engines offer lossy shortcuts; know which you turned on. Speed can get worse with a poor draft.

**Q7. Prompt cache, prefix cache, response cache, semantic cache?** Prefix or prompt cache reuses computation for the same beginning and still generates. A response cache returns a stored answer for the same request; semantic cache for a similar one, which can be wrong.

**Q8. Tensor, pipeline, data parallelism?** Split within layers, split between layers, copy the model.

**Q9. AWQ, GPTQ, GGUF, FP8?** First two are 4-bit weight methods; GGUF is a file format; FP8 is a number type common on newer GPUs.

**Q10. What is disaggregated serving for?** Separate tuning and scaling of prefill and decode, and steadier token gaps. Not more throughput by itself.

### Coding
**C1. Sizing function.** See `sizing.py`: return bytes per token and requests that fit. Say what you left out: activations, fragmentation, engine overhead.

**C2. Cost per request with caching.** `fresh × input + prefix × (hit × read + (1 − hit) × write) + output × output price`.

**C3. Percentile from latencies.** Nearest rank: sort, take index `ceil(p × n / 100) − 1`. Never average percentiles from different servers.

**C4. Token bucket rate limiter.** Done in [chapter 2](../02_apis_backend/chapter.md); for LLMs, count tokens as well as requests.

**C5. LRU cache with TTL** for responses: `OrderedDict`, move to end on hit, pop oldest when full, drop expired on read, key includes tenant.

### System design
**D1. Plan for 1 million requests a day.** Average 11.6 a second; assume peak 3 times, 35. Get token lengths. At 350 output tokens, peak output is about 12,000 tokens a second. Divide by **measured** throughput per replica at the SLO, add spare for one failure. Cache, batch the offline share, route easy traffic to a small model. Show cost both ways.

**D2. A model deployment platform for several teams.** Registry of pinned models; gateway with quotas; engine templates; canary rollout with an evaluation gate; per-team cost; autoscaling on queue depth; shared base model with LoRA adapters.

**D3. Low-latency chat for 200 concurrent users on your hardware.** Size KV for the p95 length, choose model and format that pass evaluation, continuous batching, prefix cache, two replicas at least, admission control with a clear "busy" answer, load test with real lengths.

### Scenarios
**S1. "Cut our LLM bill in half."** Measure tokens and cost per route first. Then: trim context, cache the stable prefix, move offline work to batch, route easy work to a small model, shorten output. Run the evaluation set after each change and report cost per successful task.

**S2. "p99 latency doubled after yesterday's deploy."** Compare prompt and output token counts, cache hit rate, queue depth, preemptions, model and flag changes. Roll back first.

**S3. "Should we self-host?"** Ask for volume, peak shape, data rules, quality need and who is on call. Compute break-even with a range for throughput and utilisation. Suggest a trial with one workload.

**S4. "Our load test says 2,000 tok/s but users complain."** Check the test's lengths, repeated prompts (false cache hits), closed loop hiding queueing, and whether the SLO was applied.

## 9. Exercises and revision

1. Redo the sizing table for a model you choose, from its `config.json`.
2. In `batching_sim.py` set the arrival rate to 1 a second. How much does continuous batching still help? Why?
3. Change `k` in `speculative.py` to 8. Predict first, then run.
4. Write your own request and prices in `costs.py`. At what hit rate does caching start to lose?
5. Run `loadtest.py` with `--rate` above the capacity you measured and watch TTFT.
6. Add a time-to-live test and a permissions field to `gateway.py`.

### One-page revision
- Prefill reads the prompt (compute); decode writes one token a step (memory).
- Latency = TTFT + TPOT × (tokens − 1). In flight = rate × latency.
- Memory = weights + KV + overhead. KV = 2 × layers × KV heads × head size × bytes × tokens.
- Paged blocks save memory; continuous batching keeps slots full; chunked prefill protects decode.
- Prefix cache: stable text first. Speculative: draft then verify, watch acceptance.
- Tensor splits layers' maths, pipeline splits layers, data copies.
- Levers: fewer tokens, cache, batch, route, quantize, tune, then buy hardware.
- TGI is in maintenance mode. vLLM or SGLang for GPUs; llama.cpp or Ollama locally.
- Load test with real lengths; report p95, goodput, cost per successful request.
- Quality gate after every optimisation.

## 10. Sources

Read on 27 December 2026.

| Source | How checked |
|---|---|
| vLLM docs: [speculative decoding](https://docs.vllm.ai/en/stable/features/speculative_decoding/), [LoRA](https://docs.vllm.ai/en/stable/features/lora/), [quantization](https://docs.vllm.ai/en/stable/features/quantization/), [prefix caching](https://docs.vllm.ai/en/stable/features/automatic_prefix_caching/) and its [design note](https://docs.vllm.ai/en/stable/design/prefix_caching/), [parallelism](https://docs.vllm.ai/en/stable/serving/parallelism_scaling/), [disaggregated prefill](https://docs.vllm.ai/en/stable/features/disagg_prefill/), [security](https://docs.vllm.ai/en/stable/usage/security/), [optimization](https://docs.vllm.ai/en/stable/configuration/optimization/), [serve arguments](https://docs.vllm.ai/en/stable/cli/serve/), [metrics](https://docs.vllm.ai/en/stable/usage/metrics/) | opened (relevant parts) |
| SGLang docs: [server arguments](https://docs.sglang.io/docs/advanced_features/server_arguments), [speculative decoding](https://docs.sglang.io/docs/advanced_features/speculative_decoding), [PD disaggregation](https://docs.sglang.io/docs/advanced_features/pd_disaggregation) | opened (relevant parts) |
| [TGI README](https://github.com/huggingface/text-generation-inference) (maintenance notice) | opened (raw file) |
| [llama.cpp server](https://github.com/ggml-org/llama.cpp/tree/master/tools/server), [quantize](https://github.com/ggml-org/llama.cpp/tree/master/tools/quantize) READMEs | opened (raw files) |
| [Ollama FAQ](https://github.com/ollama/ollama/blob/main/docs/faq.mdx), [TensorRT LLM](https://github.com/NVIDIA/TensorRT-LLM), [LMDeploy](https://github.com/InternLM/lmdeploy), [Triton](https://github.com/triton-inference-server/server), [Ray Serve LLM quick start](https://github.com/ray-project/ray/blob/master/doc/source/serve/llm/quick-start.md), [KServe website repo](https://github.com/kserve/website), [Dynamo](https://github.com/ai-dynamo/dynamo), [LLM Compressor](https://github.com/vllm-project/llm-compressor), [GPTQModel](https://github.com/ModelCloud/GPTQModel), [AutoAWQ](https://github.com/casper-hansen/AutoAWQ) (deprecation notice), [Triton TensorRT-LLM backend](https://github.com/triton-inference-server/tensorrtllm_backend), [LiteLLM](https://github.com/BerriAI/litellm), [GPTCache](https://github.com/zilliztech/GPTCache) | opened (raw files from the repositories, relevant parts) |
| Claude docs: [pricing](https://platform.claude.com/docs/en/about-claude/pricing), [prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching), [batch processing](https://platform.claude.com/docs/en/build-with-claude/batch-processing) | opened |
| [OpenAI Batch API](https://developers.openai.com/api/docs/guides/batch) | opened |
| Qwen2.5-7B-Instruct and SmolLM2 model files on Hugging Face | downloaded and read |
| PyPI release metadata | queried |
| Papers: [PagedAttention](https://huggingface.co/papers/2309.06180), [speculative decoding](https://huggingface.co/papers/2211.17192), [speculative sampling](https://huggingface.co/papers/2302.01318), [EAGLE](https://huggingface.co/papers/2401.15077), [GPTQ](https://huggingface.co/papers/2210.17323), [AWQ](https://huggingface.co/papers/2306.00978) | **abstracts only**, through Hugging Face's paper pages; full texts not read |
| [Orca (continuous batching)](https://www.usenix.org/conference/osdi22/presentation/yu) | **not opened**; described from background knowledge |

Advice on when to choose a tool or format (for example "often slower to serve" or "usual first step"), and descriptions of paged attention or parallelism beyond the sources above, are background knowledge and were not measured here.

Reused: ideas and some interview themes from `LLM-Engineering-Book/9 MLOps & LLMOps/9.2_Serving_and_Inference_Optimization.md` and `production_llm/21-cost-and-latency-engineering.md`. Text and code here are new. Not carried over: the old vLLM launch flags, the INT4 fit table and all cost or quality figures from those files.
