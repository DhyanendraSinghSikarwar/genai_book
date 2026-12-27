# Chapter 10: Fine-tuning

Checked on 27 December 2026. Code: [code/](code/). Project: [project_P10.md](project_P10.md). Voice version: [spoken.md](spoken.md).

**Fine-tuning** means training an existing model further on your own examples, so that its weights change. It appears in 30 of the 47 job posts we collected, and "prompt, RAG or fine-tune?" is a standard interview question ([../SKILLS.md](../SKILLS.md), [../INTERVIEWS.md](../INTERVIEWS.md)).

## 0. Chapter plan
- You will be able to: decide whether to fine-tune, prepare data, train with LoRA and QLoRA, explain the maths, measure the gain honestly, do preference and reinforcement tuning, distil, merge, estimate memory, and name the hosted services.
- Time: about 2 weeks at 10 hours a week, including the project.
- All training here is a **small CPU run** on a 135-million-parameter model. It teaches the method. It does not tell you what an 8-billion model will score. GPU-only tools are marked **NOT RUN**.

## 1. The business problem

A bank's app receives thousands of short messages: "where is my card", "why was my payment declined". Each must be routed to the right team, which means picking one **intent** (the label for what the customer wants).

A team first prompts a small open model: "reply with exactly one label". We tried that with our small model. It chatted instead ("I'm sorry for any inconvenience") and gave a valid label **0 times in 400**. With one example per label in the prompt it was still right less than half the time. The other options are a bigger hosted model (a fee on every call, and data leaves your system), classic machine learning, or a fine-tuned small model that you host and re-test.

Spoiler: **the classic model is very hard to beat here**. Always check that before you fine-tune.

## 2. Theory

### 2.1 Where fine-tuning sits
A model is built in stages. You can enter at any of them.

```mermaid
flowchart LR
  A[Pretraining<br/>predict next token on huge text] --> B[Continued pretraining<br/>more raw text from your field]
  B --> C[SFT<br/>prompt and ideal answer]
  C --> D[Preference tuning<br/>better vs worse answer]
  D --> E[Reinforcement tuning<br/>score the model's own answers]
  E --> F[Distil, merge, quantize, serve]
```

### 2.2 Words you need
| Term | Meaning |
|---|---|
| Base model / instruct model | Pretrained only (continues text) / after instruction training |
| Weights (parameters) | The numbers that training changes |
| Loss; cross-entropy | A number training makes smaller; here "how unlikely did the model find the correct next token" |
| Epoch, batch, step | One pass over the data; rows per update; one update |
| Learning rate | How big each update is |
| SFT | Supervised fine-tuning: learn from ideal answers |
| PEFT; adapter | Parameter-efficient fine-tuning (train only a few parameters); the small set it saves |
| Quantization | Storing numbers with fewer bits |
| KL divergence | How different two probability distributions are |
| Catastrophic forgetting | Losing old skills while learning a new one |
| Data leakage | Test information sneaking into training |

### 2.3 Prompt, RAG or fine-tune?

```mermaid
flowchart TD
  Q[Answers are not good enough] --> E[Build an eval set first]
  E --> P{Fixed by a clearer prompt<br/>or a few examples?}
  P -- yes --> S1[Stop: prompt]
  P -- no --> K{Is the model missing facts?}
  K -- yes --> R[RAG or tools]
  K -- no --> B{Is it behaviour: format, style,<br/>a narrow skill, cost, latency?}
  B -- yes --> F[Fine-tune]
  B -- no --> M[Try a stronger model]
```

| | Prompt | RAG | Fine-tune |
|---|---|---|---|
| Changes | the input | the input, with fetched documents | the weights |
| Good for | instructions, quick trials | facts that change, citations, access rights | format, tone, narrow tasks, smaller and faster model |
| Data needed | a few examples | documents | typically hundreds to thousands of good examples |
| Update when facts change | edit text | re-index | retrain |
| Can cite sources | only text you paste in | yes | no |
| Delete one person's data | easy | delete the document | very hard |

They combine: a fine-tuned model inside a [RAG](../05_rag/chapter.md) system is common.

### 2.4 SFT: what is actually optimised
The model reads the prompt and the ideal answer as tokens. For each **answer** token it predicts a probability. The loss is

`L = - average over answer tokens of log p(token | everything before it)`

Prompt tokens are **masked** (their target is set to -100, which PyTorch ignores). Otherwise the model spends effort learning to write your customers' questions. In our example row: 111 tokens, only 7 are scored.

The **chat template** turns messages into the exact token format the model was trained on. A wrong or missing template is one of the most common fine-tuning bugs.

### 2.5 LoRA: the maths
A layer computes `h = W x`. Full fine-tuning changes all of `W`, of size `d_out × d_in`. **LoRA** freezes `W` and learns a **low-rank** update:

`h = W x + (α / r) · B (A x)`

| Symbol | Size | Note |
|---|---|---|
| `A` | `r × d_in` | random start |
| `B` | `d_out × r` | **zero** start, so training begins exactly at the base model |
| `r` | often 8 to 64 | the **rank**: the width of the two thin matrices |
| `α` | a number | scales the update; `α / r` is the real multiplier |

- **Parameters:** `r (d_in + d_out)` instead of `d_in × d_out`. For a 4096 × 4096 layer at r = 16: 131,072 instead of 16.8 million, about 0.8%.
- **Why it works:** the change needed for a new task often has much lower rank than the full matrix. This is an observation, not a law; hard tasks may need a higher rank or full fine-tuning.
- **Compute:** do `(x Aᵀ) Bᵀ`, two thin multiplications. Never build the big `B A` during training.
- **rsLoRA** uses `α / √r`, so that large ranks are not scaled down so hard.
- **After training:** `W' = W + (α / r) B A`. This is **merging**: no extra layers, no extra latency.

### 2.6 QLoRA and quantization
**QLoRA** is LoRA with the frozen `W` stored in 4 bits and the trainable `A`, `B` in normal precision.

- **NF4** (4-bit NormalFloat): 16 fixed levels placed where bell-shaped weights are dense, plus one scale per block of weights.
- **Double quantization:** the block scales are quantized too.
- **Compute dtype:** weights are turned back into 16 or 32-bit numbers just before multiplying. The gradient flows through this into `A` and `B`; `W` never changes.
- **Paged optimizer:** moves optimizer state to CPU memory when the GPU is nearly full.

It saves **memory**, not time: un-packing 4-bit weights adds work. Our check on one real weight matrix of the model (1536 × 576, `ex10`):

| Format | Relative error | Bytes per weight |
|---|---|---|
| 4-bit, evenly spaced levels | 0.103 | 0.531 |
| 4-bit NF4 | 0.093 | 0.531 (0.516 with double quantization) |
| 8-bit, evenly spaced | 0.006 | about 1 |

### 2.7 Preference tuning, RLHF, reinforcement tuning

**DPO (direct preference optimization).** Data: prompt `x`, a chosen answer `y+` and a rejected answer `y-`. It compares the model being trained (π) with a frozen copy (the reference):

`score(y) = log π(y|x) - log π_ref(y|x)`
`L = - log sigmoid( β · (score(y+) - score(y-)) )`

It pushes the gap between the two scores up. A larger **β** keeps the model closer to the reference (in the DPO derivation β is the weight of the KL penalty).

**RLHF (reinforcement learning from human feedback)** is the older, longer route:

```mermaid
flowchart LR
  S[SFT model] --> G[Generate two answers] --> H[Humans pick one] --> R[Train a reward model]
  R --> P[PPO: generate, score, update]
  S --> K[Frozen copy: KL penalty] --> P
  P --> F[Aligned model]
```

The goal is `maximise reward(x, y) - β · KL(π || π_ref)`. **PPO** (proximal policy optimization) does the updates in small, clipped steps. The KL penalty is a leash. Without it the model learns tricks that fool the reward model (**reward hacking**: longer answers, flattery, needless disclaimers).

**Reinforcement fine-tuning (RFT)** replaces the learned reward model with a **grader you write**: code (does the SQL return the right rows? do the tests pass?) or a model judge. The model samples several answers per prompt; better-scoring ones become more likely. **GRPO** (group relative policy optimization) compares each answer with the average of its group, so it needs no separate value model. **RLVR** means reinforcement learning with verifiable rewards.

### 2.8 Distillation
A large **teacher** produces outputs; a small **student** learns them.

| Kind | Student learns from |
|---|---|
| Response (hard-label) | the teacher's final answer, as ordinary SFT data |
| Soft-label (logit) | the teacher's probabilities over all options |

Soft-label loss: `T² · KL( softmax(z_teacher / T) || softmax(z_student / T) )`. A **temperature** `T` above 1 flattens the probabilities, so the student also sees which wrong answers are nearly right. `T²` keeps gradient size comparable.

## 3. How to do it, step by step

| Step | Do | Common mistake |
|---|---|---|
| 1 | Define the metric and build the test set ([chapter 6](../06_evaluation/chapter.md)) | Training first, asking "is it better?" later |
| 2 | Measure baselines: prompt, few-shot, a bigger model, classic ML | Comparing only with the untuned model and no prompt effort |
| 3 | Collect and clean data; split | Test rows inside training |
| 4 | Choose base model: licence, size, language, template, serving support | Picking by leaderboard only |
| 5 | Overfit 10 rows, then train | A bug hides inside a long run |
| 6 | Tune on the **validation** set, one change at a time | Tuning on the test set |
| 7 | Evaluate once on test: gain, interval, per-class errors, forgetting, safety | Reporting loss only |
| 8 | Package: version data, code, base revision, adapter | Unrepeatable model |
| 9 | Release behind a flag, monitor, plan retraining | No owner |

### 3.1 Data preparation and quality
Data decides the result more than the method does.

| Check | How | Our data |
|---|---|---|
| Exact duplicates | normalise case and spaces; compare | 4 inside the raw train file; removed |
| Train/test overlap | same normalisation across splits | 7 raw training texts were also in the test file (1 of them in our ten intents); removed |
| Near-duplicates | share of words in common (Jaccard) 0.8 or more | **20 of 400 test messages still have a near-copy in train** ("top up" / "top-up"); effect measured in 6.3 |
| Label noise | read a sample per class; check disagreements | several intents overlap by design |
| Class balance | count per class | 40 train, 10 validation per class |
| Format | one row through the chat template, decoded and read | 111 tokens, 7 scored |
| Length | token counts against the maximum | prompts 99 to 154 tokens |
| Personal data and licence | scan and remove; read the licence of model and data | public data, CC-BY-4.0 |

Splits used here: **train** 400, **validation** 100, **unlabelled pool** 815 (for distillation), **test** 400.

Also: match production (same system prompt, length, spelling mistakes), include the "do not answer" cases, keep one labelling style, and prefer a few hundred clean rows to thousands of noisy ones.

### 3.2 Hyperparameters
| Setting | Start | Effect |
|---|---|---|
| Learning rate | LoRA: 1e-4 to 3e-4 is a common start; **search it** | most important knob |
| Epochs | 1 to 3 | more means overfitting risk |
| Rank r; α | 8 or 16; r or 2r | capacity of the adapter; scale of the update |
| Target modules | all linear layers | fewer means smaller and weaker |
| Batch size, gradient accumulation | as memory allows | accumulation imitates a bigger batch |
| Maximum length | covers your longest rows | cut rows may lose the answer |
| Schedule, dropout, weight decay | linear or cosine decay; small | stability; against overfitting |

**Our sweep** (`ex03`: 200 rows, 2 epochs, validation set of 100):

| Learning rate (r = 8) | Validation accuracy |
|---|---|
| 2e-5 (the TRL 1.20 SFT default) | 0.31 |
| 2e-4 | 0.67 |
| 1e-3 | 0.72 |
| **5e-3** | **0.80** |
| 1e-2 | 0.75 |

| Rank (at 5e-3) | Validation accuracy |
|---|---|
| 2 | 0.79 |
| 8 | 0.80 |
| 32 | 0.67, with a loss spike during training |

Lessons: the library default was far too small for this tiny model and short run. One validation message is 0.01 and each setting ran with one seed, so read 0.75, 0.79 and 0.80 as close. The best value here is much higher than the usual start for large models, so **do not copy it**; copy the method. A bigger rank was not better: at this learning rate r = 32 was unstable.

### 3.3 The memory estimate
Do this before renting a GPU.

| Part | Full fine-tune | LoRA | QLoRA |
|---|---|---|---|
| Weights | parameters × 2 bytes (bf16) | the same + adapter | about 0.55 bytes per parameter + adapter |
| Gradients | 1 per trainable parameter | adapter only | adapter only |
| AdamW optimizer | 2 numbers per trainable parameter | adapter only | adapter only |
| Activations | grows with batch × length × layers × width | about the same | about the same |

Examples from `ex09` (GB; bf16 base; rank 16 assumed to be 0.5% of parameters; batch 4; 2,048 tokens). It assumes 32-bit optimizer state (8 bytes per trainable parameter); if the trainable weights are bf16, PyTorch's AdamW keeps bf16 state, half that. The activation term is very rough.

| Model | Full | LoRA | QLoRA |
|---|---|---|---|
| 8B-like | 104.6 | 25.2 | 13.6 |
| 70B-like | 882.9 | 188.5 | 87.0 |

Measured on the 135M model (CPU, float32, batch 4 × 128 tokens, process memory in GB):

| Mode | Trainable | After loading | Peak in training |
|---|---|---|---|
| Full | 134,515,008 | 0.82 | 3.22 |
| LoRA | 2,442,240 | 0.79 | 1.92 |
| QLoRA | 2,442,240 | 0.44 | 1.75 |

**To cut memory, in order:** shorter length, smaller batch with gradient accumulation, **gradient checkpointing** (recompute activations in the backward pass: less memory, more time), LoRA, 4-bit base, then more GPUs.

Serving needs weights plus the **KV cache** (stored keys and values). An 8B-like model needs about 1.07 GB of cache for one request of 8,192 tokens at bf16.

## 4. Variations

### 4.1 Full fine-tuning
All weights change. **Use** for a large shift (new language, new domain) with plenty of data and GPUs. **Not** for small data: highest cost, most forgetting, one full model per variant.

### 4.2 LoRA
The default. **Use** for most SFT and preference tuning. **Not** when you need to teach a very large amount of new knowledge. Adapters are small (ours 9.8 MB against a model of about 540 MB), so one base can serve many of them.

### 4.3 QLoRA
**Use** when the model does not fit for LoRA. **Not** when it already fits: it is slower, and quantization can cost quality. Test the merged or served form, because it may differ from the training form.

### 4.4 Other PEFT methods
All were built and run once with PEFT 0.22.0 on our model (`ex07`; counted, not trained):

| Method | Idea | Trainable | % | When |
|---|---|---|---|---|
| LoRA r = 8 | thin `B A` | 2,442,240 | 1.783 | default |
| rsLoRA | scale `α/√r` | 2,442,240 | 1.783 | high ranks |
| DoRA | split weight into size and direction; LoRA on direction | 2,597,760 | 1.895 | try when LoRA falls short; slower |
| LoRA on `q_proj`, `v_proj` only | fewer layers | 460,800 | 0.341 | very tight memory |
| VeRA r = 256 | shared random `A`, `B`; train only scaling vectors | 38,400 | 0.029 | many tasks, tiny adapters |
| IA3 | learned multipliers on activations | 57,600 | 0.043 | few-shot, very small |
| Prefix tuning | learned key and value vectors in each layer | 230,400 | 0.171 | cannot change weights |
| Prompt tuning | learned "virtual tokens" at the input | 11,520 | 0.009 | many tasks on a large model; often weak on small ones |

Older **adapter layers** (extra layers between existing ones) still appear in interviews; LoRA can be merged away, they cannot.

### 4.5 SFT and instruction tuning
**Instruction tuning** is SFT on many varied instructions, so the model follows requests in general. **Task SFT** (what we did) narrows the model to one job. TRL data formats: plain text, chat `messages`, or `prompt` plus `completion` (use this when you want the loss on the answer only). `SFTTrainer` in TRL 1.20 turns gradient checkpointing on by default, uses `max_length` (not the older `max_seq_length`), and has a default learning rate of 2e-5.

### 4.6 Continued pretraining
Train on **raw text** from your field (no prompts, no answers). **Use** when the field has its own vocabulary (law, medicine, a local language) and you have a lot of text. **Not** to teach tasks or to add facts you will need to cite.

We trained for 150 steps of 16 messages (2,400 of the 8,685 banking messages from intents not used elsewhere, `ex14`). **Perplexity** is how surprised the model is by text; lower is better.

| Model | Banking text | Other English | General questions right (of 12) |
|---|---|---|---|
| Before | 94.1 | 26.9 | 8 |
| All weights, rate 5e-5 | 14.2 | 33.5 | 6 |
| LoRA r = 8, rate 1e-3 | 14.4 | 48.1 | 4 |

The domain got much easier and **general ability got worse**. The two runs differ in method and rate, so conclude only that LoRA is not automatic protection against forgetting. The LoRA row also moves between runs: 4 to 6 questions right in three runs.

### 4.7 Synthetic data
**Synthetic data** is made by a model: paraphrases, new questions from documents, answers to real prompts, or preference pairs. **Use** to cover rare cases and grow small sets. **Not** as the test set, and check the generator's terms of use.

Pipeline: seeds, generate, filter by rules, remove near-duplicates and test overlap, verify labels (code, a stronger model, or people), then **measure whether it helps**.

Our run (`ex15`): pretend we have only 5 real messages per class, ask a 0.5B model for paraphrases, train word-count logistic regression.

| Training rows | Rows | Test accuracy |
|---|---|---|
| 5 real per class | 50 | 0.680 |
| + 198 raw generated lines | 248 | 0.693 |
| + rules and duplicate removal | 246 | 0.688 |
| + only rows whose label a checker confirmed | 149 | 0.690 |
| For comparison: 40 **real** per class | 400 | 0.900 |

**Synthetic data did not help here** (one point on 400 questions is noise). About half the generated labels failed the check, and some paraphrases drifted to another question ("How can I access my account?" for a delivery date). The checker was trained on all 400 rows, so even this is generous.

### 4.8 DPO and its relatives
| Method | Data | Use when |
|---|---|---|
| DPO | pairs | you have comparisons; the common choice |
| IPO | pairs | DPO pushes gaps to extremes |
| KTO | single answers marked good or bad | you have thumbs up and down, not pairs |
| ORPO | pairs, no reference model | one stage doing SFT and preference together |
| SimPO | pairs, no reference model | cheaper memory, length-normalised |

In TRL 1.20, DPO and KTO trainers are stable; ORPO is under `trl.experimental`; `DPOTrainer` offers several loss types including IPO.

**Our DPO run** (`ex11`): the untuned model, 200 pairs, chosen = the bare label, rejected = a chatty sentence containing it. Measured on 100 test messages:

| Measure | Before | After DPO |
|---|---|---|
| Replies that are exactly one label | 0.00 | 0.35 |
| Replies that are exactly the right label | 0.00 | 0.20 |
| Average words per reply | 21.9 | 9.4 |
| Forced-choice accuracy (see 6.3) | 0.28 | 0.59 |

The loss was almost zero by step 30, yet most replies were still not a bare label. So **measure the behaviour, not the loss**. And DPO is an indirect way to teach a task (accuracy rose because every chosen answer was the right label): teach a task with SFT, and use DPO to choose between good and bad behaviour.

**RLAIF** and **Constitutional AI** replace human preference labels with a model that judges against written principles. Cheaper and consistent; it copies the judge's biases, so check it against people.

### 4.9 RLHF
**Use** when quality is a matter of human judgement at large scale, and you have the people and compute. **Not** for most application teams: it needs a policy, a frozen reference, a reward model and often a value model. TRL 1.20 has **no `PPOTrainer`** in its main API any more, so older tutorials with it will not run. For PPO-style training, teams look at `verl` or `OpenRLHF` (not run here).

### 4.10 Reinforcement fine-tuning
**Use** when you can **score** an answer automatically but cannot easily write the ideal one: code with tests, SQL results, maths, tool-call plans. **Not** when the base model never succeeds (nothing to reward; do SFT first) or almost always succeeds (nothing to learn). The grader is now your most important code. A loose grader gets gamed.

**Our GRPO run** (`ex12`): start from a deliberately weak adapter (5 examples per class), reward 1.0 for the right label, 0.2 for a wrong but valid label, 0 otherwise; 40 steps of 4 prompts × 4 answers. Measured on the validation set:

| Measure | Before GRPO | After 40 steps |
|---|---|---|
| Free-text accuracy | 0.580 | 0.570 |
| Forced-choice accuracy | 0.580 | 0.570 |
| Valid-label rate | 0.970 | 0.970 |

The mean reward per logged point went 0.64, 0.58, 0.54, 0.64, 0.72, 0.75, 0.62, 0.63: noise, not a trend. **No gain.** 40 steps of 16 answers each is far too little RL, and we did not tune it. Supervised training on all 400 labelled rows was far better (0.912, though on the test set). RFT earns its cost when labels are not available but checking is, and when you can afford many samples.

### 4.11 Distillation
**Use** to make a task cheap and fast once a big model does it well. **Check the provider's terms**: some forbid training on their outputs.

Our run (`ex13`): the fine-tuned model labels 815 "unlabelled" messages; a linear word-count student learns them.

| Student trained on | Test accuracy | Size |
|---|---|---|
| Teacher hard labels | 0.892 | 35,950 parameters |
| Teacher soft labels, T = 2 | 0.840 | same |
| Teacher soft labels, T = 5 | 0.820 | same |
| Human labels (for comparison) | 0.907 | same |
| The teacher itself (fine-tuned LLM) | 0.912 | 2.4M adapter on a 135M model |

The teacher agreed with human labels on 91.9% of the 815 messages and took about 1.4 s per message on two threads of a loaded CPU; the student takes microseconds. **Soft labels did worse than hard labels here**, against the textbook expectation; we did not tune the student, so treat that as unexplained.

### 4.12 Merging
| Operation | What it does | Use when |
|---|---|---|
| Fold adapter into base (`merge_and_unload`) | `W + (α/r) B A` | simplest serving; a service needs a full model |
| Combine adapters | `linear` (average the matrices) or `cat` (stack the ranks) | two skills, one model; **test it** |
| Merge full models (**mergekit**: linear, SLERP, TIES) | blends fine-tunes of the **same base** | community model building; NOT RUN, config checked |

Merging into a 4-bit base is not exact; merge into the full-precision base, then quantize, then evaluate again.

**Our runs** (`ex08`). Folding the adapter into the base: largest logit change 0.00014, adapter 9.8 MB, merged model 538.1 MB. Then two specialists, each trained on five of the ten intents, combined into one:

| Adapter | All 400 | Intents 1-5 | Intents 6-10 |
|---|---|---|---|
| Specialist A | 0.465 | 0.930 | 0.000 |
| Specialist B | 0.480 | 0.000 | 0.960 |
| `linear` average, 0.5 each | 0.443 | 0.420 | 0.465 |
| `cat`, 1.0 each | 0.422 | 0.205 | 0.640 |
| One adapter trained on all ten (6.3) | 0.912 | | |

**Merging did not give one model with both skills.** Each specialist never saw the other five labels and learned not to say them; adding the two updates fights itself. Train on all the data together, or route between adapters. Always evaluate a merge.

### 4.13 Hosted fine-tuning
You upload data; the provider trains. **Use** when you have no GPU team. **Trade-offs:** fewer knobs, you often cannot download the weights, hosting may cost money even when idle, and the service can close. Keep your data and eval set portable.

**This changes quickly. Check the provider's page before you design around it.**

| Provider | State on 27 December 2026 |
|---|---|
| **OpenAI** | Self-serve fine-tuning API **shut down on 15 December 2026** (from May 2026 organisations that had never tuned were blocked, from July inactive ones). Existing tuned models run until their base model is retired. |
| **Anthropic** | The Claude API does not currently offer fine-tuning (its glossary says to ask your contact). |
| **AWS** | Bedrock and SageMaker AI, below. |
| **Azure** (Microsoft Foundry) | SFT, DPO and RFT for listed models, including some OpenAI models and open ones. |
| **Google** (Vertex AI) | Supervised and preference tuning for some Gemini models, tuning for open models, distillation. Search results only; the docs host was blocked here. The Gemini API's own tuning was removed (search only). |
| Specialists (Together, Fireworks and others) | Offer LoRA tuning of open models. Not verified here. |

#### AWS in detail
| | **Bedrock model customization** | **SageMaker AI** |
|---|---|---|
| Idea | managed jobs, little to configure | more control, from managed to your own code |
| Methods | supervised, reinforcement, distillation | serverless customization: SFT, DPO, RLVR, RLAIF, multi-turn RL; training jobs; **HyperPod**; **JumpStart** |
| Models | a short list (Amazon Nova, some Llama, gpt-oss, Qwen; varies by method and region) | wider list of open models and Nova; any model in your own training job |
| You get | a custom model inside Bedrock | artefacts to deploy to an endpoint, or import into Bedrock |

- **Supervised (Bedrock).** Put a JSONL file in S3, create a role, call `CreateModelCustomizationJob`. For Nova each line is:
  ```json
  {"schemaVersion": "bedrock-conversation-2024", "system": [{"text": "..."}],
   "messages": [{"role": "user", "content": [{"text": "..."}]},
                {"role": "assistant", "content": [{"text": "card_arrival"}]}]}
  ```
- **Reinforcement (Bedrock).** You give prompts and a grader: an AWS **Lambda** function or a model judge. It uses GRPO. AWS suggests starting with 100 to 200 examples, and SFT first if the base model never succeeds.
- **Distillation (Bedrock).** Choose a teacher and a student; Bedrock generates the teacher answers from your prompts (labelled pairs are optional).
- **Serving the result.** **On-demand deployment** works for some models only, in `us-east-1` or `us-west-2`; otherwise use **Provisioned Throughput** (pay per hour). Custom models also have a monthly storage fee.
- **Custom Model Import.** Bring your own trained model (for example Llama, Mistral, Qwen or gpt-oss architectures) from S3 into Bedrock. Merge your LoRA adapter first. Text models must be under 200 GB with context under 128K; only some regions; no batch inference. The page says it supports `transformers` 4.51.3, so check that your saved files work with it (ours are from 5.27.1; not tested).
- **SageMaker AI.** Serverless customization picks the GPUs for you (the Python SDK has classes such as `DPOTrainer` in `sagemaker.train`). For full control, run your own script in a training job (any framework below), or on HyperPod (a resilient cluster managed with Slurm or EKS). Deployment and monitoring are in [chapter 15, section 4.7](../15_cloud/chapter.md).

`ex16` builds these requests and validates them **offline** against the SDK's own definitions. Nothing was sent: there was no AWS account. It proves the request shape, not that AWS will accept your model, region, role or data.
```python
    "supervised": dict(common, jobName="intent-sft", customModelName="intent-sft", customizationType="FINE_TUNING",
                       baseModelIdentifier="amazon.nova-micro-v1:0:128k",
                       hyperParameters={"epochCount": "2"}),  # names differ per model family
```

**Azure.** SFT data is `{"messages": [...]}` per line. DPO data has `input`, `preferred_output`, `non_preferred_output`. RFT uses graders (string check, text similarity, model score, Python, or a mix). Cancelling a training job does not delete a deployed model or stop its charges.

### Tools in this chapter
| Tool | What it is | Choose when | Here |
|---|---|---|---|
| Hugging Face **Transformers**, **Datasets** | models, tokenizers, data | always the base layer | run |
| **PEFT** 0.22 | LoRA and other methods | you want control in Python | run (`ex04`, `ex07`, `ex08`) |
| **TRL** 1.20 | SFT, DPO, KTO, GRPO, reward, distillation trainers | you write training in Python | run (`ex04`, `ex11`, `ex12`) |
| **bitsandbytes** | 4 and 8-bit layers, 8-bit optimizers | QLoRA | run on CPU (`ex04 --qlora`) |
| **Accelerate**, `torchrun` | launch on one or many devices | multi-GPU | two CPU processes run (`ex17`) |
| **Unsloth** | faster, lower-memory training of popular models | one GPU, quick start | NOT RUN ([script](code/not_run/unsloth_qlora.py)) |
| **Axolotl** | training described in one YAML file | repeatable runs, many methods, multi-GPU | NOT RUN ([config](code/not_run/axolotl_qlora.yaml)) |
| **LLaMA-Factory** | command line and web UI over many methods | low-code experiments | NOT RUN |
| **torchtune** | PyTorch's own recipes | **do not start new work**: its README says development wound down in 2025 | NOT RUN |
| **DeepSpeed** | ZeRO sharding and offload | very large models, existing DeepSpeed stacks | NOT RUN ([config](code/not_run/deepspeed_zero3.json)) |
| **FSDP2** | PyTorch's sharded training | large models in plain PyTorch | run on 2 CPU processes (`ex17`) |
| **mergekit** | model merging | blending full models | NOT RUN ([config](code/not_run/mergekit_slerp.yaml)) |
| **verl**, **OpenRLHF** | large-scale RL training | RL on many GPUs | NOT RUN |
| **Tinker** | you write the loop, their GPUs run it | research-style control without owning GPUs | NOT RUN ([script](code/not_run/tinker_sft.py)) |
| **Bedrock model customization**, **SageMaker AI** | AWS managed fine-tuning | you are on AWS | requests checked offline (`ex16`), not sent |
| **Azure** (Microsoft Foundry), **Google** (Vertex AI) | hosted fine-tuning | you are on that cloud | requests captured offline (`ex16`), not sent |
| **MLflow**, **Weights & Biases**, **Trackio** | log settings, curves, artefacts | any real project | see [chapter 12](../12_llmops/chapter.md) |

Give each framework its own environment: the Unsloth release checked here requires older `torch` and `transformers` than we pin.

An Unsloth run looks like TRL with a different loader (NOT RUN):
```python
model, tokenizer = FastLanguageModel.from_pretrained(
    model_name="unsloth/Llama-3.2-1B-Instruct", max_seq_length=2048, load_in_4bit=True)
model = FastLanguageModel.get_peft_model(
    model, r=16, lora_alpha=32, lora_dropout=0.05,
```
An Axolotl run is a file plus `axolotl train file.yaml` (NOT RUN):
```yaml
load_in_4bit: true
adapter: qlora
lora_r: 16
lora_alpha: 32
```

## 5. Production

```mermaid
flowchart LR
  D[(Data<br/>versioned, PII removed)] --> T[Training job<br/>pinned base and code]
  T --> R[(Model registry<br/>adapter, config, eval report)]
  R --> G{Eval gate<br/>quality, safety, regression}
  G -- pass --> C[Canary] --> S[Serving: base + adapters]
  S --> M[Monitor quality, drift, cost] --> D
  G -- fail --> D
```

### 5.1 Serving your model
| Choice | Notes |
|---|---|
| Merged model | simplest; one model per variant |
| Base plus many adapters | vLLM: `vllm serve <base> --enable-lora --lora-modules intent=<path>`, then call model `intent` (NOT RUN) |
| Load adapters while running | vLLM has an endpoint, enabled by an environment variable; its docs warn against using it in production |

**Quantized serving formats:** **GGUF** (llama.cpp, laptops and CPU), **GPTQ** and **AWQ** (4-bit for GPUs; for vLLM, made mostly with **GPTQModel** or **LLM Compressor**; the older AutoAWQ library is deprecated), **bitsandbytes** (easy, slower). Always re-run your evals on the quantized model. Serving is [chapter 11](../11_serving_cost/chapter.md).

### 5.2 Distributed training, in brief
| Method | What is copied or split | Use when |
|---|---|---|
| Single GPU + accumulation | nothing | the model fits |
| **DDP** (distributed data parallel) | full model on every GPU; gradients averaged | fits on one GPU, you want speed |
| **FSDP2** | parameters, gradients and optimizer split across GPUs | does not fit |
| **DeepSpeed ZeRO** 1, 2, 3 | optimizer; + gradients; + parameters split; can offload to CPU | the same, with offload options |
| Tensor and pipeline parallel | the layers themselves split | very large pretraining |

`ex17` runs DDP and FSDP2 on two CPU processes: DDP gradients matched a single process to 1.5e-08, and each FSDP rank held 35,586 of 71,172 parameters. This shows the mechanics, not the speed. The **effective batch** is batch per device × devices × accumulation steps; it interacts with the learning rate.

### 5.3 Cost and monitoring
- Hosted training is usually billed by **training tokens × epochs**, self-hosted by **GPU hours × price**. Add data work, evaluation, idle hosting and retraining when the base model is retired.
- Break-even: monthly calls × saving per call against monthly hosting plus upkeep. A shorter prompt is part of the saving, because learned instructions need not be sent.
- Log model, adapter and data versions with each request. Watch invalid outputs, the label mix (drift), sampled quality, latency and cost. Keep a fallback to the old prompt or base model.

### 5.4 Security, privacy, licences
| Risk | Control |
|---|---|
| Model repeats private training data | remove before training; test for it; access control on the model |
| Poisoned data (planted behaviour) | know the source, review samples, test trigger phrases |
| Fine-tuning weakens safety behaviour, even with harmless data | run safety tests before and after ([chapter 13](../13_security/chapter.md)) |
| Malicious model files | prefer **safetensors**; do not load unknown pickle files; pin revisions; avoid `trust_remote_code` |
| Licence breach | read base model, dataset and teacher terms |
| "Delete my data" | keep lineage, so you know which models used it; retraining is the honest removal |

## 6. Code
Pinned in [code/requirements.txt](code/requirements.txt). Model: `SmolLM2-135M-Instruct`. Data: `PolyAI/banking77`, 10 of the 77 intents. The file list and setup are in [code/README.md](code/README.md); `ex01` to `ex17` match the topics above.

### 6.1 LoRA from scratch
From `lora_scratch.py`:
```python
    def __init__(self, base: nn.Linear, r: int = 8, alpha: float = 16, dropout: float = 0.0):
        super().__init__()
        self.base = base
        self.base.requires_grad_(False)
        self.scaling = alpha / r
        self.dropout = nn.Dropout(dropout)
        self.A = nn.Parameter(torch.empty(r, base.in_features))
        self.B = nn.Parameter(torch.zeros(base.out_features, r))  # zero: starts as a no-op
        nn.init.kaiming_uniform_(self.A, a=math.sqrt(5))

    def forward(self, x):
        update = (self.dropout(x) @ self.A.T) @ self.B.T  # two thin products, never build B @ A
        return self.base(x) + self.scaling * update
```
Checks in `ex05`:

| Check | Result |
|---|---|
| Trainable parameters, mine | 2,442,240, the same as PEFT |
| Largest logit change from a new adapter (B = 0) | 0.0 |
| My layer against PEFT, same trained weights | 0.0 difference |
| Merged against unmerged | 0.00014 (rounding) |
| My own training loop | 0.930 test accuracy (6.3) |

### 6.2 The same with libraries
```python
def lora_config(r=8, alpha=None):
    return LoraConfig(r=r, lora_alpha=alpha or 2 * r, lora_dropout=0.05, bias="none",
                      task_type="CAUSAL_LM", target_modules="all-linear")


def four_bit():
    """QLoRA base: 4-bit NF4 with double quantisation. float32 compute, because this runs on CPU."""
    return BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                              bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float32)
```
On a GPU you would use `bfloat16` compute (NOT RUN).

### 6.3 Results on 400 test messages
Accuracy is **forced choice**: the model scores each of the 10 labels and the most likely wins. **Free text** is what the model writes by itself, counted right only if it is exactly the label. TF-IDF simply predicts a label.

| Model | Accuracy | 95% interval | Free-text accuracy | Replies that are a valid label |
|---|---|---|---|---|
| TF-IDF + logistic regression | 0.900 | 0.868 to 0.927 | not applicable | 1.000 |
| Base, zero-shot | 0.285 | 0.242 to 0.330 | 0.000 | 0.000 |
| Base, 10-shot | 0.487 | 0.440 to 0.535 | 0.367 | 0.585 |
| **LoRA** | **0.912** | 0.882 to 0.940 | 0.910 | 1.000 |
| QLoRA | 0.900 | 0.870 to 0.927 | 0.895 | 1.000 |
| LoRA from scratch | 0.930 | 0.905 to 0.953 | not measured | not measured |

**Paired differences** on the same 400 questions (the honest comparison):

| Comparison | Difference | 95% interval | Verdict |
|---|---|---|---|
| LoRA minus 10-shot prompt | +0.425 | +0.372 to +0.477 | real and large |
| LoRA minus TF-IDF | +0.013 | -0.018 to +0.045 | **not shown** |
| QLoRA minus LoRA | -0.013 | -0.043 to +0.018 | no clear difference |
| From scratch minus PEFT/TRL LoRA | +0.018 | -0.005 to +0.040 | same method, run-to-run spread |

What this says:
- Fine-tuning turned a useless model into a good one.
- It did **not** clearly beat a classic classifier that trains in seconds. Two LoRA runs of the same method differ by more than the LoRA-to-TF-IDF gap. On this task, ship TF-IDF unless you need something it cannot do.
- The intervals cover the choice of test messages only. Each model was trained once.
- The largest remaining errors are near-identical intents (`card_arrival` and `card_delivery_estimate`, 11 errors). Better labels would help more than a better method.

How fair is the comparison?
- **Near-duplicates:** without the 20 test messages that have a near-copy in train, LoRA scores 0.908, TF-IDF 0.895, 10-shot 0.484, and LoRA minus TF-IDF is still +0.013 (-0.018 to +0.045). The conclusions hold.
- **TF-IDF settings:** `C` from 0.1 to 100 gave 0.89 to 0.90 on validation, so the value used (10) does not handicap it.
- **The prompt:** one fixed example per intent; we did not search for a better prompt. The strict parser also costs it: many replies use the American "recognized" for the label "recognised". Accepting that, valid replies rise from 0.585 to 0.710 and accuracy from 0.367 to 0.378.

**Cost of the runs** (shared, loaded CPU; compare only roughly): LoRA 28 minutes, QLoRA 32 minutes, from scratch 25 minutes. QLoRA held the base model in **176 MB** against about 540 MB in float32. Each adapter is 9.8 MB.

### 6.4 Did we break something else?
**Yes, badly.** The same adapter, asked other things (12 easy questions and 3 short paragraphs):

| Check | Base | With the LoRA adapter |
|---|---|---|
| General questions right (of 12) | 8 | **0** |
| Perplexity on ordinary English (lower is better) | 26.9 | 51.4 |

```text
Q: What is the capital of France?
  base:    'The capital of France is Paris.'
  adapter: 'capital_of_france'
```
The adapter answers **everything** as if it were a label, even without our system prompt. For a router behind your own code that may be acceptable; for a chat assistant it is a failure that the accuracy score would never show. LoRA froze the base weights and still changed the behaviour this much. Turning the adapter off restores the base model.

## 7. Failures and debugging

| Symptom | Likely cause | Fix |
|---|---|---|
| Loss goes down, answers are still chatty or wrong | wrong chat template; loss not masked; end token missing | decode a training row and read it |
| Loss is NaN or spikes | rate too high; mixed precision; bad rows | lower the rate, clip gradients, check data |
| Loss hardly moves | rate too small; nothing trainable; all labels masked | print trainable parameters and scored tokens |
| Great on training, poor on test | overfitting | more data, fewer epochs, early stop |
| Suspiciously perfect test score | leakage | search for overlap and near-duplicates |
| Model never stops writing | end-of-turn token not in the answer | fix the template and `eos` |
| Good in the notebook, bad in the server | different template, tokenizer, quantization, or adapter not loaded | compare token ids and outputs one request at a time |
| Old skills got worse | forgetting | mix general data, smaller rate, fewer steps |
| Out of memory | length, batch, activations | see 3.3 |
| Merged model differs | merged into a quantized or different base | merge into the exact base revision |
| Padding changes results | wrong padding side or attention mask at generation | left-pad for generation |

**Debug order:** read ten rows exactly as the model sees them; overfit ten rows; check the trainable count; then train. Change one thing at a time.

Real traps met while building this chapter:
- A check that looked for the answer anywhere in a reply would accept "ice" inside "service". Match whole words.
- **How you score changes the story:** the untuned model got 0 in free text and 0.285 in forced choice.
- Adapters named `a` and `b` printed "missing adapter keys" although all 840 tensors had loaded. Check a warning; do not just ignore it.
- Training runs started side by side ran out of memory and were killed without a Python error.

## 8. Interview questions with model answers

### Conceptual
**Q1. Prompting, RAG or fine-tuning?** Eval set and a good prompt first. Missing or changing facts: retrieval. Behaviour, format, narrow skill, cost or latency: fine-tune. They combine.

**Q2. Why does LoRA save memory?** The base is frozen, so gradients and optimizer state exist only for two thin matrices per layer. The weights still sit in memory, which is why QLoRA also quantizes them.

**Q3. Why start B at zero?** The update is then zero at step 0, so training starts from the pretrained behaviour. A is random so that gradients can reach B.

**Q4. What do r and alpha do?** r is the capacity of the update; alpha/r its scale. Raising r costs memory and is not always better.

**Q5. LoRA versus QLoRA?** Same adapter; QLoRA holds the frozen weights in 4-bit NF4 and computes in higher precision. Less memory, usually slower, possibly slightly lower quality.

**Q6. RLHF versus DPO?** RLHF trains a reward model and then uses RL with a KL penalty. DPO optimises a classification-like loss on pairs against a frozen reference. DPO is simpler and more stable; RLHF can use fresh samples from the current model.

**Q7. What is reward hacking?** The model raises the score without doing what you wanted: longer answers, flattery, a weak code test passed by special-casing. Fix the grader, penalise drift, read samples.

**Q8. What is reinforcement fine-tuning?** RL with a grader you supply. Good when checking is easier than writing the answer.

**Q9. What is distillation, and why temperature?** A student copies a teacher. A higher temperature exposes the relative probabilities of wrong options; multiply the loss by T².

**Q10. What is catastrophic forgetting?** New training damages old abilities. Measure it with a fixed general set; reduce with mixed data, small rates, fewer steps, PEFT (helpful but no guarantee).

**Q11. DDP versus FSDP?** DDP copies the whole model to each device; FSDP splits parameters, gradients and optimizer state, gathering them when needed.

**Q12. What are the trade-offs of quantization?** Fewer bits mean less memory and often faster serving, at some loss of quality that depends on the model and task. Name the format your engine supports, and re-run the evals on the quantized model.

### Coding
**Q13. Write a LoRA linear layer.** See 6.1. Say: freeze the base, B zero, scale alpha/r, two multiplications; merging adds `scaling * B @ A` to the weight.

**Q14. How do you train on the answer only?** Labels equal the input ids, with prompt and padding positions set to -100.
```python
    prompt = c.prompt_ids(c.prompt_messages(text))
    answer = tok(label, add_special_tokens=False)["input_ids"] + [tok.eos_token_id]
    return prompt + answer, [-100] * len(prompt) + answer  # -100 = not scored
```
**Q15. Write the soft-label distillation loss.**
```python
    log_q = F.log_softmax(student_logits / temperature, dim=-1)
    p = F.softmax(teacher_logits / temperature, dim=-1)
    return F.kl_div(log_q, p, reduction="batchmean") * temperature ** 2
```
**Q16. Estimate LoRA parameters for a model.** Sum `r × (d_in + d_out)` over the target layers.

**Q17. Your training loop's memory grows each step. Why?** Keeping tensors with their graph, for example summing `loss` instead of `loss.item()`, or storing outputs.

### System design
**Q18. Serve 50 customer-specific models.** One base with 50 LoRA adapters on an adapter-aware server, a versioned registry, per-tenant routing and access checks, per-adapter eval gates, a cache of loaded adapters. Isolate tenants' data; separate servers if the contract demands it.

**Q19. Design a continuous fine-tuning pipeline.** Collect feedback with consent, remove personal data, review and label, version, train on a schedule or trigger, gate against the current model, canary, keep rollback. Never train on unreviewed live outputs.

**Q20. Cut the cost of a classification feature that calls a large model.** Measure; try caching and a smaller model; distil (label real traffic with the large model, review a sample, train a small or linear model) and route low-confidence cases to the large model.

### Scenario
**Q21. "Fine-tune on our policy documents so it knows them."** Recommend retrieval: facts change, and citations and access rights are needed. Fine-tune later for style if evals show a gap.

**Q22. Your fine-tuned model scores 97% offline and users complain.** Check leakage and near-duplicates, that the test set matches traffic, the serving template and quantization, and unseen intents. Read real failures.

**Q23. After fine-tuning, the model is worse than the prompt version.** Check template and masking, data quality, learning rate, epochs, and whether the base is large enough. Keeping the prompt version is a fair result.

**Q24. You have 30 examples.** Put them in the prompt, or generate and filter synthetic data and measure. Do not promise a fine-tune.

**Q25. The provider shuts down its fine-tuning service.** Keep training data, eval set and configs portable; re-run on another service or an open model; compare on the same eval set before switching. This happened with OpenAI's self-serve fine-tuning.

## 9. Exercises and revision sheet

### Exercises
1. Set `r=4` and `r=16` in `ex03` and add the results to the rank table.
2. Remove the loss mask (train on the whole text). Compare accuracy.
3. Change the chat template at test time only. What happens?
4. Add five intents. Does the adapter or TF-IDF degrade more?
5. In `ex11`, make the rejected answer contain the **wrong** label. What changes?
6. Write a grader for `ex12` that can be gamed, then show the model gaming it.
7. Estimate memory for a 13B model with QLoRA at batch 2, 4,096 tokens.
8. From `ex06`, how small a difference can this 400-row test set reliably detect?

Answer hints: 2, the loss also rewards predicting the question; 5, the pairs now carry task information; 8, look at the width of the paired interval.

### One-page revision
- Eval set and baselines first. Classic ML is a real baseline.
- Prompt for instructions, RAG for facts, fine-tune for behaviour.
- Data: dedupe, hunt near-duplicates, no leakage, right template, loss on the answer.
- LoRA: `W x + (α/r) B A x`, B starts at zero, `r(d_in + d_out)` parameters, mergeable.
- QLoRA: 4-bit NF4 frozen weights; saves memory, not time.
- Memory: weights + gradients + optimizer + activations.
- DPO: pairs; KTO: thumbs; RFT: a grader; RLHF: reward model + PPO + KL.
- Distil: hard or soft labels; T² factor.
- Forgetting and safety: test before and after.
- DDP copies, FSDP and ZeRO split.
- Hosted services change; OpenAI's self-serve tuning ended on 15 December 2026.

## 10. Sources (accessed 26 and 27 December 2026)
| Source | How checked |
|---|---|
| [OpenAI deprecations](https://developers.openai.com/api/docs/deprecations), [Anthropic glossary](https://platform.claude.com/docs/en/about-claude/glossary) | opened |
| [Amazon Bedrock: customize your model](https://docs.aws.amazon.com/bedrock/latest/userguide/custom-models.html), reinforcement fine-tuning, custom model import, on-demand deployment pages; Nova data format page | opened |
| [SageMaker AI model customization](https://docs.aws.amazon.com/sagemaker/latest/dg/customize-model.html), and the trainer list in `aws/sagemaker-python-sdk` | opened |
| Microsoft Foundry fine-tuning pages: overview, SFT, DPO, RFT, deployment (learn.microsoft.com) | opened |
| Google Vertex AI tuning pages | search result only (host blocked) |
| [TRL](https://huggingface.co/docs/trl) and [PEFT](https://huggingface.co/docs/peft) documentation; the installed TRL 1.20.0 package | opened and checked in code |
| vLLM LoRA serving and quantization docs; AutoAWQ and torchtune READMEs | opened |
| mergekit merge methods, DeepSpeed offload settings (source on GitHub) | opened |
| Unsloth, Axolotl, LLaMA-Factory, Tinker | package contents on PyPI inspected; not run |
| Papers: [LoRA](https://huggingface.co/papers/2106.09685), [QLoRA](https://huggingface.co/papers/2305.14314), [InstructGPT (RLHF)](https://huggingface.co/papers/2203.02155), [distillation](https://huggingface.co/papers/1503.02531), [DPO](https://huggingface.co/papers/2305.18290), [GRPO (DeepSeekMath)](https://huggingface.co/papers/2402.03300), [DoRA](https://huggingface.co/papers/2402.09353), [VeRA](https://huggingface.co/papers/2310.11454) | paper pages on Hugging Face; full texts not re-read |
| [banking77 dataset](https://huggingface.co/datasets/PolyAI/banking77), [SmolLM2-135M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct) | downloaded and used |
| Job and interview evidence: [../SKILLS.md](../SKILLS.md), [../INTERVIEWS.md](../INTERVIEWS.md) | see those files |

Reused material: ideas and structure from `LLM-Engineering-Book/` chapter 6 (files 6.1 to 6.5), rewritten and corrected. Its OpenAI fine-tuning example and `PPOTrainer` sketch no longer work and are not repeated.
