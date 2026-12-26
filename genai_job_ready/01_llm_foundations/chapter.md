# Chapter 1: LLM foundations

Checked on 26 December 2026. Code: [code/](code/). Project: [project_P1.md](project_P1.md). Voice version: [spoken.md](spoken.md).

A **large language model (LLM)** is a neural network that, given text, gives a probability to every possible next piece of text. Generation repeats that step. Most of this chapter explains one part of that loop.

## 0. Chapter plan
- You will be able to: explain and code attention, tokenize by hand, choose sampling settings, budget context and memory, explain how models are trained, and choose a model with evidence.
- Order: problem, theory, steps, variations, production, code, failures, interview, exercises, sources.
- Time: about 2 weeks at 10 hours a week, including the project.

## 1. The business problem

A company adds an assistant to its support desk. The first version sends every ticket, with a long policy document, to the largest model available. Three things go wrong:

| Complaint | Real cause | Section |
|---|---|---|
| "The bill is ten times the estimate" | Tokens were guessed from word counts; reasoning tokens were ignored | 2.3, 2.11, 3 |
| "It is too slow" | Long output and long prompts; no streaming or caching | 2.8 |
| "It gives a different answer each time" | Sampling | 2.6 |

None of these is fixed by a better prompt. You need to know what happens inside.

## 2. Theory

### 2.1 The whole loop
```mermaid
flowchart LR
  T[Text] --> K[Tokenizer: text to IDs] --> E[Embedding table] --> B[N transformer blocks]
  B --> H[Output layer: one score per vocabulary token] --> S[Sampling: pick one] --> O[New token]
  O -- append and repeat --> E
```

### 2.2 Words you need
| Term | Meaning |
|---|---|
| Token | A piece of text the model reads and writes |
| Vocabulary | All tokens a model knows |
| Embedding | A list of numbers that stands for a token or a text |
| Logit | The raw score for a candidate next token, before it becomes a probability |
| Softmax | Turns scores into probabilities that add to 1 |
| Attention | Each token reads a weighted mix of other tokens |
| Head | One independent attention calculation; a layer has several |
| Context window | The most tokens a request can hold, input and output together |
| KV cache | Saved keys and values, so old tokens are not recomputed |
| Parameters (weights) | The learned numbers |
| Inference | Using a trained model |
| Prefill / decode | Reading the whole prompt once / producing tokens one at a time |
| TTFT | Time to first token |
| MoE | Mixture of experts: only part of the network runs for each token |

### 2.3 Tokenization

Models work on numbers. A **tokenizer** cuts text into pieces and maps each to an ID. It is fixed before training, and each model has its own.

| Method | How it works | Used for |
|---|---|---|
| Word level | One token per word | Unknown words are a problem; rarely used |
| Character or byte level | One token per character or byte | No unknowns, but very long sequences |
| **BPE** (byte pair encoding) | Start with characters; repeatedly merge the most frequent neighbouring pair | GPT-style and many open models |
| WordPiece | Trains like BPE but picks merges by a likelihood score; encodes a word by taking the longest known piece first | BERT family, many embedding models |
| Unigram | Starts large and removes the least useful pieces | Often with SentencePiece |

**SentencePiece** is a library that works on raw text (spaces become a `▁` symbol) and can train BPE or Unigram. It is not a fifth algorithm. GPT-style tokenizers usually start from **bytes** rather than characters, so no input is ever unknown.

**BPE by hand.** Text: `low`×5, `lower`×2, `newest`×6, `widest`×3. Add `</w>` to mark word ends.

| Step | Most frequent pair | Count | Why |
|---|---|---|---|
| 1 | `e` + `s` | 9 | 6 in newest, 3 in widest |
| 2 | `es` + `t` | 9 | same words |
| 3 | `est` + `</w>` | 9 | a word ending |
| 4 | `l` + `o` | 7 | low and lower |
| 5 | `lo` + `w` | 7 | |

After 8 merges, the unseen word `lowest` becomes `low` + `est</w>`. That is how BPE handles new words: it builds them from known parts. To encode, apply the merges in the order they were learned (`code/ex02_tokenizers.py`).

**Real token counts** for the same text on three tokenizers:

| Text | Characters | Qwen2.5 | SmolLM2 | bge (WordPiece) |
|---|---|---|---|---|
| English sentence | 58 | 10 | 10 | 10 |
| Hindi sentence | 58 | 53 | 58 | 41 |
| Python code | 49 | 20 | 21 | 19 |
| Line with long numbers | 35 | 24 | 25 | 15 |

- On the two tokenizers that keep the text intact, the Hindi sentence needed **five to six times** as many tokens as the English one. Cost and context for other languages can be far higher. These are four short samples, not a general ratio.
- The WordPiece count is lower for Hindi because this lowercase ("uncased") tokenizer **drops the vowel signs**: decoding gives `करमचारी ... यातरा खरच` instead of `कर्मचारी ... यात्रा खर्च`. A shorter count is not automatically better, and this matters for search in Indian languages.
- Digits are often split one or two at a time, one reason models make arithmetic and counting mistakes.
- Never use one model's tokenizer to count for another. Use the provider's counting API or the model's own tokenizer.
- **Special tokens** mark things such as the end of a turn. A **chat template** puts them around your messages. The wrong template makes a model much worse.

### 2.4 Embeddings

The **embedding table** has one row per vocabulary token. In the small model used here it is 151,936 rows of 896 numbers. The row is the same wherever the token appears. Meaning from context appears only after the attention layers.

Real check with the word "bank" (cosine similarity of the middle-layer vector; 1 means same direction):

| Pair of sentences | Similarity |
|---|---|
| river bank / muddy bank | 0.867 |
| account at the bank / loan from the bank | 0.887 |
| river bank / account at the bank | 0.646 |
| muddy bank / loan from the bank | 0.643 |

The table vector was identical in all four; the middle-layer vectors were not.

Do not confuse two things:

| | Token embedding | Sentence or document embedding |
|---|---|---|
| Stands for | one token | a whole text |
| Comes from | the model's input table | a separate embedding model (usually an encoder) |
| Used for | the model's own computation | search, clustering, RAG (chapters 4 and 5) |

With the `bge-small` sentence model, "How many days off do I get each year?" scored 0.666 against the annual leave sentence, 0.609 against public holidays and 0.593 against an unrelated sales sentence. The order is right but the **gaps are small**: use these scores to rank, not as a truth threshold.

### 2.5 Attention and the transformer block

For each token the model makes three vectors by multiplying with learned matrices:

| Vector | Question it plays |
|---|---|
| Query (Q) | What am I looking for? |
| Key (K) | What do I offer? |
| Value (V) | What do I pass on if chosen? |

**Attention(Q, K, V) = softmax(Q Kᵀ / √d) V**, where d is the size of each key.

1. `Q Kᵀ` scores every token against every other.
2. Divide by √d. Without this, scores grow with d and softmax puts almost all weight on one token, which also starves training of gradient. Measured with random vectors: at d = 1024 the largest weight was 1.000 unscaled and 0.122 scaled.
3. **Causal mask:** set future positions to minus infinity, so a token cannot read what comes after it.
4. Softmax, then take the weighted mix of values.

Worked output from `ex01` (each row is the reading token):
```
[[1.   0.   0.   0.  ]
 [1.   0.   0.   0.  ]
 [0.31 0.34 0.35 0.  ]
 [0.22 0.28 0.21 0.29]]
```

**Multi-head attention** runs several smaller attentions side by side and joins them, so different heads can follow different relationships.

A modern decoder **block**:
```mermaid
flowchart TB
  X[input] --> N1[Normalize] --> A[Causal multi-head attention] --> P1((add input))
  X --> P1 --> N2[Normalize] --> F[Feed-forward or MoE] --> P2((add)) --> Y[output]
  P1 --> P2
```

| Part | Job |
|---|---|
| Attention | Moves information **between** tokens |
| Feed-forward network (FFN) | Processes **each** token alone; holds a large share of the parameters |
| Residual connection (the "add") | Lets deep stacks train |
| Normalization (often RMSNorm, before the sublayer) | Keeps values stable |
| Output layer | Turns the last vector into one logit per vocabulary token |

**Cost:** a prompt of n tokens needs about n² attention scores per layer and head. Doubling the prompt roughly quadruples that part.

#### Position
Attention itself has no sense of order: without the causal mask, shuffle the inputs and the outputs just shuffle the same way (`ex01` checks this). Position must be added.

| Method | Idea | Trade-off |
|---|---|---|
| Sinusoidal | Add fixed sine and cosine waves | No parameters; original 2017 design |
| Learned absolute | A trained vector per position | Simple; hard maximum length |
| **RoPE** (rotary) | Rotate Q and K by an angle set by position | Score depends on content and the **distance** between tokens, not on absolute position; common in open models |
| ALiBi | Subtract a penalty that grows with distance | No position vectors; favours nearby text |

`ex01` shows the RoPE property: positions (5, 2) and (105, 102) give the same score, -1.5865; positions (5, 4) give a different one.

### 2.6 Choosing the next token (sampling)

| Setting | What it does | Low value | High value |
|---|---|---|---|
| Temperature | Divides logits before softmax | sharper, repeatable | flatter, varied, more errors |
| Top-k | Keep the k most likely tokens | strict | loose |
| Top-p (nucleus) | Keep the smallest set whose probabilities reach p | strict | loose |
| Min-p | Drop tokens below min-p × the top probability | loose | strict (note the direction) |

Temperature 0 means **greedy**: always take the top token.

Toy distribution `[0.50, 0.25, 0.15, 0.07, 0.03]`:

| Setting | Result |
|---|---|
| temperature 0.5 | 0.734, 0.183, 0.066, 0.014, 0.003 |
| temperature 2.0 | 0.348, 0.246, 0.191, 0.130, 0.085 |
| top-k 2 | 0.667, 0.333, 0, 0, 0 |
| top-p 0.8 | 0.556, 0.278, 0.167, 0, 0 |

**Real model, tokens that survive** (vocabulary 151,936):

| Setting | "Capital of France?" | "Name a pet cat" |
|---|---|---|
| no filter | 151,936 | 151,936 |
| top-k 50 | 50 | 50 |
| top-p 0.9 | 1 | 66 |
| min-p 0.1 | 1 | 11 |
| temperature 1.5 + top-p 0.9 | 51 | 4,722 |

Top-p and min-p **adapt** to how sure the model is; top-k does not. A high temperature can widen the set greatly.

**Hidden defaults.** Hugging Face `generate()` also reads the model's `generation_config.json`. For Qwen2.5-0.5B-Instruct that file sets temperature 0.7, top-p 0.8, top-k 20 and `repetition_penalty` 1.1, so even "greedy" output is altered by the penalty. `models.py` switches the penalty off. Print `model.generation_config` before you compare settings.

Eight runs of the cat question:

| Temperature (no filter) | Different answers | Examples |
|---|---|---|
| 0.0 | 1 | Maxime (8 times) |
| 0.7 | 6 | Charlie, Bella, Tabby, Spooky Feline |
| 1.5 | 8 | Charlie, Tabby, but also `Sp弨炉` and `_DIddo说服` |

Other controls you will meet: **repetition, presence and frequency penalties** (discourage repeats), **stop sequences**, **max output tokens**, **beam search** (keep several candidate sequences; used in translation, rare in chat), and **constrained decoding** (only tokens that fit a schema are allowed; chapter 2).

**Important for current APIs:** several hosted reasoning models do not accept these settings. The Claude models in this book reject `temperature`; you control them with an `effort` setting and instructions. Also, temperature 0 on a hosted service does not promise identical output, because of batching and hardware effects.

### 2.7 Context window

The window holds everything: system prompt, tool definitions, history, documents, **thinking tokens** and the answer.

| Overflow case | What to expect (Claude API, from its docs) |
|---|---|
| Input alone too long | HTTP 400 "prompt is too long" |
| Input fits, output runs into the limit | stops with `stop_reason: "model_context_window_exceeded"` (4.5 models and newer) |

Current hosted flagships advertise about **1M tokens**. That is capacity, not quality. Anthropic's documentation says accuracy and recall degrade as the token count grows (**context rot**).

**Our own position test:** one access code hidden among 150 filler lines, 6 codes per position, the 0.5B model:

| Fact position | Correct | Prompt tokens |
|---|---|---|
| start | 6 of 6 | 2,034 |
| middle | 6 of 6 | 2,034 |
| end | 6 of 6 | 2,034 |

**No position effect appeared.** This does not show that position never matters: the prompt is only about 2,000 tokens, the fact is easy to spot and there are 6 cases. Test your own prompts at your own lengths. The same script trims a 664-token chat to 189 tokens by dropping 30 old messages.

Ways to manage context:

| Method | Use when | Cost or risk |
|---|---|---|
| Truncate oldest turns | chat | loses facts |
| Summarise or "compaction" | long sessions | summary may drop detail |
| Retrieve only relevant parts (RAG) | large document sets | retrieval can miss |
| Clear old tool results | agents | must keep what is still needed |
| Put instructions and the question where the model uses them best | always | test it; do not assume |
| Prompt caching | same long prefix repeated | cheaper reads; still fills the window |

### 2.8 KV cache and speed

When the model produces token 101, the keys and values of tokens 1 to 100 have not changed (thanks to the causal mask). The **KV cache** stores them; only the new token is processed.

Measured (0.5B model, 16 new tokens, CPU, 2 threads, median of 3; the machine was busy with other jobs, so read the ratios, not the seconds):

| Prompt tokens | Without cache | With cache | Speed-up | Same tokens produced |
|---|---|---|---|---|
| 26 | 15.78 s | 3.66 s | 4.3x | yes |
| 194 | 42.69 s | 5.64 s | 7.6x | yes |
| 770 | 149.09 s | 13.14 s | 11.3x | yes |

The longer the prompt, the bigger the gain.

Cache memory:

**bytes = 2 (K and V) × layers × KV heads × head size × tokens × bytes per number**

For the 0.5B model (24 layers, 14 query heads, only **2** key/value heads, head size 64) in float32: **24.6 MB for 1,000 tokens and 786 MB for 32,000, per conversation**. With 14 key/value heads it would be 7 times larger. That is why serving capacity is often limited by memory.

| Attention variant | Idea | Effect |
|---|---|---|
| Multi-head (MHA) | each head has its own K and V | largest cache |
| Multi-query (MQA) | all heads share one K, V | smallest; some quality cost |
| Grouped-query (GQA) | groups of heads share | common middle ground (our model: 14 query, 2 KV heads) |
| Multi-head latent (MLA) | store a compressed form | smaller cache; introduced in DeepSeek-V2 |
| Sliding window | attend only to recent tokens in some layers | bounded cache; loses distant detail |
| Sparse or linear attention | attend to chosen tokens, or replace attention with a cheaper form | scales better; newer designs mix these |
| FlashAttention | same maths, computed with less memory traffic | faster; exact attention. PyTorch's `scaled_dot_product_attention` can use it on supported GPUs |

Latency has two parts:

| Part | Depends mostly on | Reduce by |
|---|---|---|
| TTFT (prefill) | prompt length, queue | shorter prompt, prefix caching |
| Time per output token (decode) | model size, hardware, batch | shorter output, smaller model, quantization, speculative decoding (chapter 11) |

**total ≈ TTFT + output tokens ÷ tokens per second**

### 2.9 How models are trained

```mermaid
flowchart LR
  P[Pretraining: predict next token] --> S[Instruction tuning: follow requests] --> R[Preference tuning / RL: prefer better answers] --> Q[Reasoning training: think before answering]
```

| Stage | Data | Loss or signal | Result |
|---|---|---|---|
| Pretraining | huge text corpora | cross-entropy: penalty for low probability on the true next token | a **base model** that continues text |
| Instruction tuning (SFT, supervised fine-tuning) | prompt and ideal answer pairs | cross-entropy on the answer | follows instructions |
| Preference tuning: RLHF | human rankings train a **reward model**; then reinforcement learning (often PPO) | reward, minus a penalty for drifting too far | preferred behaviour |
| Preference tuning: DPO | chosen and rejected pairs | direct loss, no separate reward model | simpler than RLHF |
| Reinforcement learning with verifiable rewards | tasks a program can check (maths, code tests); e.g. GRPO-style methods | pass or fail from the checker | stronger reasoning |

**Perplexity** is the exponential of the average cross-entropy. Lower means the text surprised the model less. It does not measure truth or usefulness.

**DPO in one line:** `loss = -log sigmoid(β × [(chosen - rejected) - (reference chosen - reference rejected)])`, using log-probabilities. `ex07` gives 0.693 when nothing changed, 0.313 when the model now prefers the chosen answer and 1.313 when it prefers the rejected one.

**Base versus instruct, real output** (SmolLM2-360M):

| Prompt | Base model | Instruction-tuned model |
|---|---|---|
| "List three fruits." | "What is the difference between a fruit and a vegetable? A fruit is a part of a plant..." | "1. Apples 2. Oranges 3. Grapes" |
| "How do I reset my password?" | "To reset your password, you will need to log in to your account and click on the link in the email..." | "To reset your password, you need to log in to your account using your email address and password. Then, click on the \"Forgot password?\" link..." |

The base model **continued the text**; the tuned model **did the task**. Note the second tuned answer is also wrong in a basic way (you cannot log in if you forgot the password). Instruction tuning teaches form, not truth.

Fine-tuning your own model is chapter 10. **Distillation** (training a small model on a large model's outputs) is covered there too.

### 2.10 Mixture of experts (MoE)

A normal FFN runs all its weights for every token. An **MoE** layer has many small FFNs ("experts") and a **router** that sends each token to a few.

`ex07`, 8 experts, 2 per token: 67,072 parameters in total, 16,960 used per token. In the untrained layer, 1,000 tokens make 2,000 expert choices, spread as 265, 263, 292, 252, 287, 217, 206, 218.

| Point | Detail |
|---|---|
| Gain | More capacity for the same compute per token |
| Memory | **All** experts must still be loaded |
| Training problem | The router can overuse a few experts; a load-balancing loss counters it |
| Reading names | `35B-A3B` means about 35B total, 3B active |
| Real examples | Mixtral 8x7B: about 47B total (not 56B), since only the FFN is copied; gpt-oss-20b: 21B total, 3.6B active |

### 2.11 Reasoning models

A **reasoning model** is trained to produce intermediate "thinking" before the answer.

| Point | What it means for you |
|---|---|
| Thinking tokens are billed as output tokens | a short visible answer can be expensive |
| They use the context window and the output limit | reserve room, or you get an empty or cut-off answer |
| Often hidden or summarised | you cannot debug from the raw thought |
| Effort setting (`reasoning.effort`, `none` to `max`, on OpenAI; `output_config.effort`, `low` to `max`, on Claude) | supported values depend on the model; tune by measuring quality against cost |
| Prompting | state the goal, constraints and output format; do not script every step |

OpenAI's guide suggests reserving at least 25,000 tokens for reasoning and output while experimenting.

**Use** for multi-step maths, code, planning and hard analysis. **Do not use** by default for classification, extraction or routing: try low effort or a small model first and measure.

Related idea: **self-consistency** (sample several answers, take the majority) trades cost for reliability (chapter 3).

## 3. How it works, step by step: choosing a model

| Step | Do | Mistake |
|---|---|---|
| 1 | Write the task, quality bar, latency limit, volume, privacy and region rules | Starting from a leaderboard |
| 2 | Cut the list by hard limits: data may not leave, languages, images, window, licence | Testing models you cannot use |
| 3 | Build 30 to 50 test cases from the real task (chapter 6) | Testing on demo prompts |
| 4 | Run 3 or 4 candidates, small and large | Testing only the biggest |
| 5 | Compare quality, then cost per **successful task**, then p95 latency | Comparing price per token only |
| 6 | Pick the cheapest that clearly meets the bar; keep the adapter swappable | Hard-coding one vendor |
| 7 | Re-run on every model change and retirement notice | "Set and forget" |

**Public benchmarks** help only to make the shortlist. **MMLU** is a multiple-choice test across 57 subjects. **HELM** is a Stanford framework that scores models on many scenarios and several metrics (accuracy, calibration, robustness, fairness, bias, toxicity, efficiency). A high score does not show that a model handles your tickets, language or format, and public questions can leak into training data.

**Cost formula:** `requests × (input tokens × input price + output tokens × output price) ÷ 1,000,000`.

Assumed workload (not measured): 1,000,000 requests a month, 2,000 input and 300 output tokens, list prices, no caching or batch:

| Model | USD per month |
|---|---|
| `claude-haiku-5-5` or `gpt-6-luna` | 350 |
| `claude-sonnet-5-6` or `gpt-6.2-sol` | 7,000 |
| `claude-opus-5-6` | 14,000 |

Real bills differ: tokenizers count differently, reasoning adds output tokens, caching and batch APIs lower cost, and retries raise it.

## 4. Variations

### 4.1 Architectures
| Type | What | Use | Do not use for | Example |
|---|---|---|---|---|
| Decoder-only | reads left to right | generation; most chat LLMs | cheap fixed classification at huge volume | Qwen, gpt-oss |
| Encoder-only | reads both directions | embeddings, classification, reranking | free text generation | BERT, bge |
| Encoder-decoder | encoder reads, decoder writes | translation, summarisation, speech to text | general chat (less common now) | T5, Whisper |
| Hybrid / state-space | replaces some attention with linear attention or state-space layers | very long inputs | when tool support matters most; check your server | Qwen4-35B-A3B mixes linear and sparse attention |
| Diffusion language models | refine many tokens at once | research, some fast-generation uses | default production choice | not used here |

**Vision-language** models add an image encoder in front (chapter 14).

### 4.2 Decoding choices
| Choice | Use | Do not use | Trade-off |
|---|---|---|---|
| Greedy | extraction, tests, classification | brainstorming | repeatable, can loop |
| Low temperature | factual answers | when you need variety | small variety |
| Top-p or min-p sampling | natural writing | strict formats without a schema | variety and errors |
| Beam search | translation | open chat | costly, bland |
| Constrained / structured output | JSON, enums | free prose | guaranteed shape, not guaranteed truth |

### 4.3 Model size and type
| Choice | Use | Do not use | Trade-off | Example |
|---|---|---|---|---|
| Small model | routing, extraction, high volume | hard multi-step work | cheap, fast, more errors | Claude Haiku 5.5, GPT-6 Luna |
| Mid model | most product features | the very hardest tasks | balance | Claude Sonnet 5.6, GPT-6.1 Terra or 6.2 Sol |
| Large or reasoning | agents, code, analysis | simple high-volume calls | quality, cost, latency | Claude Opus 5.6 or Fable 5.2, GPT-6.3 Astra |
| Router or cascade | mixed easy and hard traffic | when you cannot measure hardness | saves money; extra moving part | small first, escalate on failed check |

### 4.4 Hosted (closed) versus open-weight
**Open-weight** means you can download the weights. It does not always mean open source: read the licence.

| | Hosted API | Open-weight, self-run |
|---|---|---|
| Start | minutes | GPU, serving, operations |
| Quality at the top | usually highest | close for many tasks; test |
| Cost | per token | per hour of hardware; cheap only when busy |
| Data | leaves your network (contracts, region options) | stays with you |
| Control | vendor changes and retires models | you pin versions and can fine-tune |
| Pick when | unsure, spiky traffic, small team | strict data rules, high steady volume, custom tuning |

A third way: hosted models **inside your cloud** (Amazon Bedrock, Microsoft Foundry, Google Cloud) for existing contracts and IAM (identity and access management) controls, and hosted open-weight providers.

### 4.5 Current model families (checked 26 December 2026; they change monthly)

**Claude** (from Anthropic's models page):

| Model ID | Input / output per 1M tokens | Context | Described for |
|---|---|---|---|
| `claude-fable-5-2` | $8 / $40 | 1M | most demanding reasoning and long agent work |
| `claude-opus-5-6` | $4 / $20 | 1M | long-running coding and knowledge work; suggested starting point |
| `claude-sonnet-5-6` | $2 / $10 | 1M | speed and intelligence balance |
| `claude-haiku-5-5` | from $0.10 / $0.50 (higher above 100k-token prompts) | 1M | classification, extraction, routing |

**OpenAI** (from its models page):

| Model ID | Input / output per 1M | Context |
|---|---|---|
| `gpt-6.3-astra` | $8 / $40 | 1.05M |
| `gpt-6.2-sol` | $2 / $10 | 1.05M |
| `gpt-6.1-terra` | $1 / $5 | 1.05M |
| `gpt-6-luna` | $0.10 / $0.50 | 1.05M |

**Google:** we could not open Google's model page. Search results mention a Gemini 4 family. Check the official page before quoting a model ID. (The open Gemma models are in the next table.)

**Open-weight families** (from Hugging Face pages):

| Family | Seen there | Note |
|---|---|---|
| Qwen (Alibaba) | Qwen4-35B-A3B; Qwen3.8-2.4T-A95B | MoE; Qwen4-35B card says Apache 2.0, about 1M context |
| DeepSeek | DeepSeek-V4.1-Flash | card says MIT licence; uses sparse attention to shrink the KV cache |
| gpt-oss (OpenAI) | gpt-oss-20b, gpt-oss-120b | Apache 2.0 |
| Mistral | Large 4, Large 3, Small 4, and Mistral 5 previews (named NemoChonk) | licences differ: Large 3 is Apache 2.0; Large 4 and the previews have Mistral's own licences |
| Llama (Meta) | Llama 4 Scout and Maverick | newest updates seen there date from 2025; custom licence |
| Gemma (Google) | Gemma 4 | card says Apache 2.0, up to 256K context |

## 5. Production

```mermaid
flowchart LR
  U[App] --> GW[Model gateway: auth, limits, logging]
  GW --> R{Router}
  R --> S[Small model]
  R --> L[Large or reasoning model]
  R --> O[Self-hosted open model]
  GW --> M[(Traces: tokens, latency, cost, model ID)]
  GW --> C[(Response and prompt caches)]
```

| Area | What to do |
|---|---|
| Scale | Respect rate limits (requests and tokens per minute); queue and back off; batch API for offline work |
| Cost | Cap output tokens; cache stable prefixes; route; alert on daily spend |
| Latency | Stream; track TTFT and p95, not only the average; shorter outputs |
| Monitoring | tokens in and out, stop reason, refusal rate, errors, model ID and version |
| Reliability | timeouts, retries with jitter, a fallback model that you have **tested** |
| Security | treat all input, including documents, as untrusted; keep keys in a secret store; check what the provider retains; mask personal data (chapter 13) |
| Change | pin model IDs; watch retirement dates; re-run evals before switching |

**Self-hosting memory estimate:** weights = parameters × bytes each, then add KV cache and overhead. Example: 7B parameters at 2 bytes is about 14 GB; at 4 bits about 3.5 GB (arithmetic only). **Quantization** stores weights with fewer bits and may lose quality (chapters 10 and 11).

## Tools in this chapter

| Tool | What it is | Choose it when | Practical |
|---|---|---|---|
| NumPy | arrays | learning and interviews | `ex01` (run) |
| PyTorch | tensor and deep learning library | building or changing models | `ex01`, `ex05`, `ex07` (run) |
| Hugging Face Transformers and Hub | load open models; model cards | experiments, fine-tuning | `ex03` to `ex06`, `ex08`, `ex09` (run) |
| Hugging Face `tokenizers` | fast tokenizer training and use | custom tokenizer | `ex02` (run) |
| SentencePiece | raw-text tokenizer library | many open models use it | `ex02` (run) |
| tiktoken | OpenAI's BPE library | counting OpenAI-style tokens | NOT RUN, see below |
| sentence-transformers | text embeddings | search, similarity | `ex03` (run) |
| Ollama | run open models locally with one command and a REST API | laptop prototypes, private data | NOT RUN, commands below |
| llama.cpp | C++ engine for GGUF (compact model file) models | CPU, laptops, edge | NOT RUN |
| LM Studio | desktop app for local models, with an OpenAI-style server | trying models without code | NOT RUN, snippet below |
| vLLM, SGLang | high-throughput GPU serving | production self-hosting | NOT RUN, commands below; chapter 11 |
| Anthropic, OpenAI, Google Gen AI SDKs | official clients | hosted models | `ex10`: imported, calls NOT RUN (no keys) |
| LiteLLM | one interface to many providers | switching and comparing | NOT RUN |
| Model gateways / aggregators (for example OpenRouter) | one account or endpoint for many models | quick trials; check data terms | NOT RUN, snippet below |
| Amazon Bedrock, Microsoft Foundry, Google Cloud | hosted models in your cloud | enterprise controls | chapter 15 |
| TRL, PEFT, Unsloth | training and fine-tuning | SFT, DPO, LoRA | chapter 10 |
| Public leaderboards (for example Arena, Artificial Analysis) | shared comparisons | shortlist only | read, then run your own test |

Commands to try on your own machine (**NOT RUN here**):

```bash
ollama run gemma4                                   # from the Ollama README
llama serve -hf ggml-org/Qwen3.5-0.8B-GGUF          # from the llama.cpp README
uv pip install vllm                                 # from the vLLM README; needs suitable hardware
vllm serve openai/gpt-oss-20b                       # from the gpt-oss-20b card
uv pip install --prerelease=allow sglang            # from the SGLang README
pip install tiktoken                                # downloads encoding files on first use
```

```python
# NOT RUN. tiktoken
import tiktoken
enc = tiktoken.get_encoding("o200k_base")
print(len(enc.encode("hello world")))
```

```python
# NOT RUN. One client, three endpoints: only the URL, key and model name change.
from openai import OpenAI
ollama = OpenAI(base_url="http://localhost:11434/v1", api_key="unused")
lm_studio = OpenAI(base_url="http://localhost:1234/v1", api_key="unused")
openrouter = OpenAI(base_url="https://openrouter.ai/api/v1", api_key="YOUR_OPENROUTER_KEY")
```

```python
# NOT RUN. LiteLLM: same call, different "provider/model" strings
from litellm import completion
r = completion(model="anthropic/claude-sonnet-5-6",
               messages=[{"role": "user", "content": "Hello"}])
print(r.choices[0].message.content)
```

`tiktoken` installed here, but the host that serves its encoding files was blocked, so it could not run.

## 6. Code
Versions are in [code/requirements.txt](code/requirements.txt). All local examples run on a CPU.

```bash
cd code && pip install -r requirements.txt
python ex01_attention.py
```

| File | Shows |
|---|---|
| `ex01_attention.py` | Attention, mask, multi-head, positions, RoPE; checked against PyTorch |
| `ex02_tokenizers.py` | BPE by hand; real tokenizers; SentencePiece |
| `ex03_embeddings.py` | Table vector versus contextual vector; sentence similarity |
| `ex04_sampling.py` | Temperature, top-k, top-p, min-p on a real model |
| `ex05_kv_cache.py` | Generation with and without cache; cache memory |
| `ex06_context.py` | Trim history to a budget; fact-position test |
| `ex07_moe_training.py` | Tiny MoE layer; DPO loss |
| `ex08_base_vs_instruct.py` | Base versus instruction-tuned |
| `ex09_compare.py` | Quality, latency and cost comparison |
| `ex10_providers.py` | Hosted and local API calls (NOT RUN) |

The core of attention:
```python
def attention(q, k, v, causal=True):
    """q, k, v: (..., tokens, d_k). Returns outputs and weights."""
    scores = q @ np.swapaxes(k, -1, -2) / np.sqrt(q.shape[-1])
    if causal:
        n = scores.shape[-1]
        future = np.triu(np.ones((n, n), dtype=bool), k=1)
        scores = np.where(future, -np.inf, scores)
    w = softmax(scores)
    return w @ v, w
```

The KV cache loop:
```python
    for _ in range(new_tokens):
        result = model(step_input, cache=past, use_cache=use_cache)
        token = result.logits[:, -1].argmax(-1, keepdim=True)
        out = torch.cat([out, token], dim=1)
        if use_cache:
            past, step_input = result.cache, token   # feed only the new token
        else:
            step_input = out                                    # feed everything again
```

### 6.1 A small model comparison
`ex09` runs 12 small tasks, greedy, on three local models:

| Model | Correct | 95% interval | Median s | Slowest s | Output tokens per s |
|---|---|---|---|---|---|
| SmolLM2-360M-Instruct | 10 of 12 | 0.55 to 0.95 | 1.73 | 4.44 | 5.6 |
| Qwen2.5-0.5B-Instruct | 10 of 12 | 0.55 to 0.95 | 0.93 | 5.30 | 4.1 |
| Qwen2.5-1.5B-Instruct | 12 of 12 | 0.76 to 1.00 | 1.85 | 3.74 | 1.7 |

What the table does **not** show:
- **Intervals overlap heavily.** 12 tasks cannot prove the 1.5B model is better.
- **The grader is loose.** For "number only", SmolLM2 answered `Ref INV-2291, amount 400` and passed. A strict parser would fail it, and your system might too.
- SmolLM2 gets more tokens per second yet is slower per answer, partly because it writes longer answers. Compare time per task.
- Timings come from one run on a busy CPU with 2 threads. Earlier runs of the same tasks gave times that differed by up to about two times, so do not rank these models by speed from this table.
- The 0.5B model failed the discount question (it was still writing the sum at the 30-token limit) and said that "token" has 4 letters.
- The script loads one model at a time; holding all three ran out of memory on our machine.

## 7. Failures and debugging
| Symptom | Likely cause | Check or fix |
|---|---|---|
| Answer cut off | output limit; thinking used the budget | read the stop reason; raise the limit |
| "Prompt too long" errors | history or tool results grow | count tokens; trim or summarise |
| Cost far above estimate | reasoning tokens, retries, long history, other-language text | log usage per request |
| Different answers each run | sampling, or hosted batching | greedy for tests; repeat and report spread |
| Repeating text | greedy decoding, small model | sampling or repetition penalty |
| Gibberish | temperature too high; wrong chat template; wrong tokenizer | print the exact prompt string and IDs |
| Model ignores instructions | base model, or wrong template | use the instruct model and its template |
| 400 error for `temperature` | model does not accept it | remove it; use effort and instructions |
| Misses a fact in a long prompt | too much context | move, shorten, or retrieve |
| Slow first token | long prefill, cold start, queue | cache prefix, shorten, keep warm |
| Out of memory when serving | KV cache grows with users and length | cap length, smaller batch, quantize |
| CPU inference suddenly many times slower | several processes each using all cores | limit threads (`OMP_NUM_THREADS=2`, `OMP_WAIT_POLICY=PASSIVE`) |
| "Greedy" output differs from what you expect | defaults in `generation_config.json`, such as a repetition penalty | print `model.generation_config`; set values explicitly |
| Wrong counting or arithmetic | tokens, not letters; no calculator | give it a tool (chapter 7) |
| Confident false answer (**hallucination**) | the model predicts likely text, not checked truth | ground with sources, allow "I do not know", evaluate |

## 8. Interview questions with model answers

### Conceptual
**Q1. Explain self-attention.** Each token makes a query, key and value. Query-key dot products, divided by √d and passed through softmax, give weights over the values. A causal mask hides future tokens.

**Q2. Why divide by √d?** For random components, the dot product's variance grows with d. Large values make softmax nearly one-hot and gradients small.

**Q3. Why multiple heads?** Each works in its own smaller space and can capture a different relationship, at similar total compute to one large head.

**Q4. Why positional information, and what is RoPE?** Attention alone ignores order. RoPE rotates query and key pairs by an angle proportional to position, so scores depend on relative distance.

**Q5. How does BPE work? Why does it matter in production?** Merge the most frequent pairs; encode by replaying merges. It drives cost, window use and behaviour on numbers and other languages.

**Q6. Temperature versus top-p?** Temperature reshapes all probabilities; top-p removes the tail. Change one at a time. Some current APIs allow neither.

**Q7. What is the KV cache?** Stored keys and values of past tokens. Each step then does work linear in length instead of recomputing all. The price is memory: layers × KV heads × head size × length × 2.

**Q8. What is GQA?** Groups of query heads share key and value heads, shrinking the cache with little quality loss.

**Q9. SFT, RLHF, DPO?** SFT copies good answers. RLHF learns a reward model from rankings, then optimises against it. DPO optimises on preference pairs directly.

**Q10. What is MoE, and its catch?** A router sends each token to a few experts, so compute per token is low; all weights still sit in memory, and routing must be balanced.

**Q11. Base, instruct and reasoning models?** Base continues text; instruct follows requests; reasoning is further trained to think first, costing more tokens and time.

**Q12. Why do models hallucinate?** They are trained to produce probable text, and training can reward guessing over saying "unknown". Reduce with retrieval, citations, abstention and evals.

### Coding
**Q13. Implement causal attention in NumPy.** See the excerpt in section 6. Say the shapes, the mask, and subtract the maximum inside softmax.

**Q14. Implement top-p.** Sort descending, take the cumulative sum, keep tokens while the sum **before** them is below p, renormalise. The "before" detail keeps the token that crosses the threshold. From `ex04` (`p` holds the probabilities, `order` the indices from most to least likely, `keep` a mask):

```python
    if top_p is not None:                              # smallest set whose mass reaches top_p
        left = np.where(keep, p, 0.0)                  # renormalise what top-k left
        left = left / left.sum()
        before = np.cumsum(left[order]) - left[order]
        keep[order[before >= top_p]] = False
```

**Q15. Trim a chat history to a token budget.** Keep the system prompt and latest question, reserve output, drop oldest pairs, raise an error if the fixed parts alone are too big (`ex06`).

### System design
**Q16. Design model access for five product teams.** One gateway with authentication, per-team quotas and budgets, a model registry with pinned IDs, routing, retries and tested fallbacks, traces with tokens and cost, and an eval gate before a new model is enabled.

**Q17. 1M requests a day, answer in under 2 s.** Measure token sizes; small model first with escalation; stream; cap output; cache prefixes and frequent answers; check rate limits or size GPUs from measured throughput; define behaviour on overload.

### Scenario
**Q18. The model was upgraded and costs rose 30% at the same price per token.** Check the token counts: the tokenizer may have changed (Anthropic states newer Claude tokenizers give about 30% more tokens for the same text than pre-4.7 models). Also check reasoning tokens and output length.

**Q19. A team wants to fine-tune because answers miss internal facts.** Facts that change belong in retrieval. Fine-tune for behaviour, format or a narrow skill, after prompting and retrieval are measured.

**Q20. The same prompt passes in testing and fails in production.** Compare model ID, settings, the full rendered prompt, history length, stop reason and input language. Replay the failing request and add it to the evals.

**Q21. Temperature is 0 but the JSON output still fails to parse. Why?** Temperature controls randomness, not format. The most likely token can still start with a sentence or a code fence, or the output can be cut off at the token limit. Use structured output (a schema), check the stop reason, validate, and retry (chapter 2).

**Q22. The model ignores a document in the middle of a long prompt. What do you do?** First print the rendered prompt and confirm the document is really there and not truncated. Then shorten the context, retrieve only relevant parts, label the document clearly, move it or the question, and measure each change on test cases. Do not assume a position effect: test it.

**Q23. A model tops MMLU. Do you pick it?** No. Use public scores for a shortlist, then test on your own cases for quality, cost and latency.

## 9. Exercises and revision sheet
### Exercises
1. Add a padding mask to `attention` and test it with two sequences of different length.
2. Train BPE with 4, 8 and 16 merges. How does `lowest` change?
3. Count tokens for a text in your own language on two tokenizers.
4. In `ex04`, find a min-p that keeps about as many cat-name tokens as top-p 0.9.
5. Change `ex05` from 16 new tokens to 64 and then 128. How does the speed-up change, and why?
6. Repeat the `ex06` position test with the 1.5B model and more codes. Is any difference real?
7. Estimate the KV cache for 100 users with 8,000 tokens each on a model you choose.

### One-page revision
- Text → tokens → vectors → blocks → logits → pick → repeat.
- Attention = softmax(QKᵀ/√d)V with a causal mask. FFN thinks per token.
- Position: sinusoidal, learned, RoPE, ALiBi.
- BPE merges frequent pairs. Count tokens with the right tokenizer.
- Temperature reshapes; top-k, top-p, min-p cut.
- Window = input + thinking + output. Bigger is not better.
- KV cache saves compute, costs memory. TTFT versus decode speed.
- Pretrain → SFT → RLHF or DPO → reinforcement learning on checkable tasks.
- MoE: less compute per token, same memory for all experts.
- Choose by your own test: quality, then cost per success, then latency.

## 10. Sources (accessed 26 December 2026)
| Source | How checked |
|---|---|
| [Claude models overview](https://platform.claude.com/docs/en/models/overview) | opened |
| [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing) | opened |
| [Claude context windows](https://platform.claude.com/docs/en/build-with-claude/context-windows) | opened |
| [Claude effort](https://platform.claude.com/docs/en/build-with-claude/effort) | opened |
| [Claude Sonnet 5.6 migration guide](https://platform.claude.com/docs/en/models/sonnet-5-6/migration-guide) (rejects `temperature`) | search result only |
| [OpenAI models](https://developers.openai.com/api/docs/models) and [all models](https://developers.openai.com/api/docs/models/all) | opened |
| [OpenAI reasoning guide](https://developers.openai.com/api/docs/guides/reasoning) | opened |
| [Qwen](https://huggingface.co/Qwen), [Qwen4-35B-A3B card](https://huggingface.co/Qwen/Qwen4-35B-A3B) | opened |
| [DeepSeek](https://huggingface.co/deepseek-ai), [Mistral](https://huggingface.co/mistralai), [Meta Llama](https://huggingface.co/meta-llama) model lists | opened |
| Model cards: [DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash), [Mistral Large 4](https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B), [Mistral 5 Flash Preview](https://huggingface.co/mistralai/NemoChonk-Flash-422B-A24B-Preview), [Gemma 4 12B](https://huggingface.co/google/gemma-4-12B-it) | opened |
| [gpt-oss-20b card](https://huggingface.co/openai/gpt-oss-20b) | opened |
| [Gemini models](https://ai.google.dev/gemini-api/docs/models) | not opened (blocked); search result only |
| [Mixture of experts explained](https://huggingface.co/blog/moe) (2023), [Mixtral](https://huggingface.co/blog/mixtral) | opened |
| [RLHF explained](https://huggingface.co/blog/rlhf) (2022) | opened |
| [Transformers: caching](https://huggingface.co/docs/transformers/main/en/cache_explanation) | opened |
| [Ollama](https://github.com/ollama/ollama), [llama.cpp](https://github.com/ggml-org/llama.cpp), [vLLM](https://github.com/vllm-project/vllm), [SGLang](https://github.com/sgl-project/sglang), [LiteLLM](https://github.com/BerriAI/litellm) READMEs | opened |
| Original papers on huggingface.co/papers: [Attention Is All You Need](https://huggingface.co/papers/1706.03762), [RoPE](https://huggingface.co/papers/2104.09864), [ALiBi](https://huggingface.co/papers/2108.12409), [GQA](https://huggingface.co/papers/2305.13245), [DPO](https://huggingface.co/papers/2305.18290), [min-p](https://huggingface.co/papers/2407.01082), [MMLU](https://huggingface.co/papers/2009.03300), [HELM](https://huggingface.co/papers/2211.09110) | paper pages opened to check title and ID; full papers not read (arxiv.org blocked) |
| [LM Studio server](https://lmstudio.ai/docs/developer/openai-compat), [OpenRouter quickstart](https://openrouter.ai/docs/quickstart) | search result only |
| TRL, PEFT, Unsloth, Arena, Artificial Analysis | not opened |
| Job and interview evidence: [../SKILLS.md](../SKILLS.md), [../INTERVIEWS.md](../INTERVIEWS.md) | see those files |

Reused material: topic coverage was checked against the reader's `LLM-Engineering-Book/1 LLM Foundations & Internals/` (1.1 to 1.4). The text, code and results here are newly written; its model lists are out of date.
