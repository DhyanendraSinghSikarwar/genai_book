# Chapter 14: Multimodal AI (images, documents, speech and generation)

Checked on 27 December 2026. Code: [code/](code/). Project: [project_P14.md](project_P14.md). Voice version: [spoken.md](spoken.md).

**Multimodal** means a system that takes in or puts out more than text: images, scanned pages, audio, video. A **modality** is one such kind of data.

## 0. Chapter plan
- You will be able to: read images with a vision model, extract data from documents, search pictures and pages, build a RAG system over pages with tables and charts, turn speech into text and back, design a voice agent with a latency budget, explain diffusion, and evaluate and price each of these.
- Order: problem, theory, steps, variations and tools, production, code and results, failures, interview, exercises, sources.
- Time: about 2 weeks at 10 hours a week, including the project.
- You need: chapters 2, 4, 5 and 6. Nothing here needs a GPU.

## 1. The business problem

An insurance company handles a motor claim. In comes:

| Input | Example | Old way |
|---|---|---|
| Scanned form | Claim form filled by hand | A person types it in |
| Invoice PDF | Garage bill with a line-item table | A person types it in |
| Photos | The damaged car | A surveyor looks |
| Phone call | "My car was hit at the signal" | An agent takes notes |
| Policy document | 40 pages with tables of limits | A person searches |

A text-only system can use none of this directly. The work in this chapter is turning pixels and sound into data you can check, and sometimes turning text back into speech or pictures.

Three facts shape most designs:
1. **Reading is easy to demo and hard to trust.** A model that reads three invoices well can still misread the fourth, with no warning.
2. **Cost and latency differ by ten times or more** between a simple OCR engine and a large vision model.
3. **A voice caller notices one second of silence.** A batch document job does not care about ten seconds.

## 2. Theory

### 2.1 The map
```mermaid
flowchart LR
  I[Image or page] --> V[Vision model or OCR] --> T[Text and structured data]
  A[Audio] --> S[Speech to text] --> T
  T --> L[LLM: reason, search, decide]
  L --> T2[Text]
  T2 --> TTS[Text to speech] --> A2[Audio]
  T2 --> D[Diffusion model] --> P[Image or video]
```

### 2.2 Words you need
| Term | Meaning |
|---|---|
| VLM | Vision-language model: an LLM that also accepts images |
| Patch | A small square of pixels that becomes one token |
| Encoder | The part of a model that turns input into vectors |
| OCR | Optical character recognition: pixels to characters |
| Layout analysis | Finding the blocks on a page: title, paragraph, table, figure |
| Bounding box | The rectangle around something on a page |
| Embedding | A vector that stands for meaning, used for search |
| ASR, STT | Automatic speech recognition, speech to text |
| TTS | Text to speech |
| Sample rate | Audio measurements per second (16,000 for most speech models) |
| Mel spectrogram | A picture of sound: time across, pitch bands up, colour for loudness |
| VAD | Voice activity detection: is someone speaking now? |
| Endpointing | Deciding that the speaker has finished |
| Barge-in | The user talks over the agent |
| Diffusion | Making data by removing noise step by step |
| WER, CER | Word and character error rate |

### 2.3 How a model sees an image
An LLM only understands tokens. So a VLM turns a picture into token-shaped vectors.

```mermaid
flowchart LR
  IMG[Image] --> RS[Resize, maybe cut into tiles] --> PA[Cut into patches] --> VE[Vision encoder] --> PR[Projector: map into LLM space]
  PR --> LLM[LLM reads image tokens and text tokens together]
  Q[Your question] --> LLM --> OUT[Answer]
```

The **vision encoder** is often a vision transformer (ViT) trained like CLIP or SigLIP (section 2.4). The **projector** is a small network that converts its vectors to the LLM's size. Some newer models train on all modalities together instead of joining separate parts. Either way, **an image costs tokens**.

**Token arithmetic** (check the provider's page; it changes):

| Provider | Rule | Source checked |
|---|---|---|
| Claude | one token per 28x28 pixel patch, `ceil(w/28) * ceil(h/28)`; large images are first scaled down (current models: long edge 2576 px, at most 4784 tokens) | vision docs |
| OpenAI (newer models) | 32x32 patches, a per-model patch budget, then a multiplier; some older models count 512 px tiles | images guide |
| SmolVLM (our run) | 512 px tiles, about 64 tokens a tile: 356 input tokens (image and a short question) with the long edge at 1024, 1150 at 2048 | measured |

Two consequences:
- Downscaling saves money, and can destroy small print. Test at the size you will send.
- A multi-page PDF sent as images fills context fast. For Claude PDFs, the docs give 1,500 to 3,000 text tokens a page, **plus** the image tokens.

### 2.4 One space for text and images
**CLIP** (Contrastive Language-Image Pre-training) trains an image encoder and a text encoder together. In each batch of image-caption pairs, the right pair should score high and all wrong pairs low. Afterwards, "a photo of a dog" and a dog photo point the same way.

| Variant | Difference | Use |
|---|---|---|
| CLIP | softmax over the whole batch | zero-shot labels, image search |
| SigLIP, SigLIP 2 | a sigmoid loss on each pair, so it depends less on huge batches | stronger default encoder |
| Late interaction (ColPali, ColQwen, ColSmol) | many vectors per page, matched token by token | finding the right document page |

**Zero-shot** means classifying without training on your labels: you write the labels as sentences.

**Late interaction** keeps one small vector per image patch and per query token. The score adds up, for each query token, its best match on the page (**MaxSim**, also in chapter 4). It sees detail that one vector loses, and it costs storage. In our run one page became 1139 vectors of 128 numbers: about 583 KB as 32-bit floats, against 1.5 KB for one 384-number text embedding.

### 2.5 Documents are not just text
```mermaid
flowchart LR
  F[File] --> K{Has a text layer?}
  K -- yes --> TX[Read text and positions]
  K -- no --> IM[Render page image] --> OCR[OCR]
  TX --> LA[Layout: blocks and reading order]
  OCR --> LA
  LA --> TB[Table structure: rows, columns, merged cells]
  TB --> FI[Fields and schema] --> VA[Validate] --> RV{Sure?}
  RV -- yes --> DB[(Database)]
  RV -- no --> HU[Human review]
```

| Problem | Why it is hard |
|---|---|
| Reading order | Two columns, side notes, headers and footers |
| Tables | No borders, merged cells, a table across two pages |
| Forms | Which value belongs to which label |
| Scans | Tilt, blur, shadows, stamps over text |
| Handwriting | Much higher error rates; test your own |

A **text layer** is the real characters stored inside a digital PDF. If it exists, use it: it is free and exact. A scan has none.

### 2.6 Speech to text
Audio is a long list of numbers: 16,000 per second. Models first turn it into a **log-mel spectrogram**, which shows which pitches are strong at each moment.

| Family | How it writes text | Example |
|---|---|---|
| Encoder-decoder | Encodes the audio, then writes tokens one by one like an LLM | Whisper (30-second windows) |
| CTC | Predicts a symbol or "blank" for every frame, then merges repeats | many streaming recognisers |
| Transducer (RNN-T) | Like CTC, but each output also depends on earlier outputs | many streaming recognisers |

- **Batch** transcription gets the whole file and can look ahead. **Streaming** gives partial text while the person talks, and may revise it.
- **Diarisation** answers "who spoke when". It is a separate step or model.
- A decoder that writes like an LLM can also **invent** text for silence or noise.

### 2.7 Text to speech
```mermaid
flowchart LR
  TXT[Text] --> N[Normalise: numbers, dates, abbreviations] --> PH[Phonemes: the sounds] --> AC[Acoustic model] --> VO[Vocoder] --> W[Waveform]
```
The **vocoder** turns the acoustic features into sound. Many new systems merge these stages, or predict compressed **audio tokens** directly. **Voice cloning** copies a voice from a short sample. Do it only with written consent.

### 2.8 Voice agents
Two designs:

| | Cascade | Speech-to-speech |
|---|---|---|
| Parts | STT, then LLM, then TTS | One model takes audio and returns audio |
| Latency | Sum of stages; streaming hides much of it | Usually lower |
| Control | Text in the middle: log, filter, test | Harder to inspect and filter |
| Tone of voice | Lost in the text | Heard and produced |
| Choice of model and voice | Any mix | Only what the provider offers |
| Examples | Pipecat or LiveKit with chosen parts | OpenAI Realtime, Gemini Live, Amazon Nova Sonic |

```mermaid
sequenceDiagram
  participant C as Caller
  participant V as VAD and turn detector
  participant S as STT
  participant L as LLM
  participant T as TTS
  C->>V: audio frames
  V->>S: speech
  V->>L: the turn has ended
  S->>L: transcript
  L->>T: first sentence
  T->>C: audio starts
  L->>T: next sentences
  C->>V: talks over the agent
  V->>T: stop
  V->>L: cancel
```

**Latency budget.** The number that matters is the silence between the end of the caller's speech and the start of the reply.

| Stage | What adds time | Example budget (not a standard) |
|---|---|---|
| Endpointing | waiting to be sure the caller stopped | 500 ms |
| STT | finishing the transcript | 150 ms |
| LLM | time to the first sentence | 350 ms |
| TTS | time to the first audio | 150 ms |
| Network and playback | distance, buffers, telephony | 150 ms |
| **Total** | | **1.3 s** |

**Turn taking** is deciding who speaks now:

| Method | How | Weak point |
|---|---|---|
| Fixed silence | end the turn after N ms of quiet | cuts off people who pause to think, or feels slow |
| Semantic or model-based | a model judges from words or sound whether the thought is complete | can be wrong; test on your callers |
| Push to talk | the user presses a button | not possible on a phone call |

Also needed: **echo cancellation** (so the agent does not hear itself), ignoring coughs and "mm-hm" during barge-in, and cutting the chat history to what the caller **actually heard**.

**Transport:** WebRTC for browsers and apps (handles bad networks), WebSocket for server to server, SIP for phone lines.

### 2.9 Diffusion: how images are generated
Training: take a real image, add noise, and ask a network to predict the noise. Generating: start from pure noise and remove predicted noise, step by step.

| Idea | Meaning |
|---|---|
| Forward process | `x_t = sqrt(a_t) * x_0 + sqrt(1 - a_t) * noise`, where `a_t` is how much signal is left at step t. It jumps to any step directly, so training is cheap |
| Loss | mean squared error between the true noise and the predicted noise |
| Sampler | how you walk back: DDPM (random, many steps), DDIM and solvers such as DPM++ (fewer steps) |
| Latent diffusion | do all this in a small compressed space made by an autoencoder, then decode to pixels |
| Text conditioning | a text encoder turns the prompt into vectors that the denoiser attends to |
| Classifier-free guidance (CFG) | `noise = plain + g * (with_prompt - plain)`: push towards the prompt with strength g |
| Negative prompt | describes what to push away from |
| Transformer backbone (DiT), flow matching | newer models replace the U-Net with a transformer and learn a straighter path from noise to data |
| Few-step (distilled) models | 1 to 8 steps instead of 20 to 50 |

```mermaid
flowchart LR
  PR[Prompt] --> TE[Text encoder]
  N[Random latent] --> DN[Denoiser, run many times]
  TE --> DN --> LA[Clean latent] --> DEC[Decoder] --> IMG[Image]
```

**The older families, for interviews:**

| Family | Idea | Strength | Weakness |
|---|---|---|---|
| VAE | compress to a smooth random space and rebuild | stable, fast; used inside latent diffusion | blurry alone |
| GAN | a generator fools a judge network | sharp and very fast | unstable training, mode collapse (little variety) |
| Diffusion | remove noise step by step | quality and variety | many steps, slower |

Video models apply the same idea to a stack of frames. The hard parts are keeping objects consistent over time and the compute.

## 3. How it works, step by step

### 3.1 A document extraction system
| Step | Do | Mistake |
|---|---|---|
| 1 | Define the fields and their types (the schema) | "Extract everything" |
| 2 | Collect real documents, including ugly ones, and label 50 to 200 | Testing on three clean samples |
| 3 | Try the cheapest reader first: text layer, then OCR, then a layout tool | Starting with the largest model |
| 4 | Parse into the schema with rules or a model | Free-text output |
| 5 | Validate: formats, dates, totals that add up, lookups in your database | Trusting the model's "confidence" |
| 6 | Route: auto-approve, stronger model, or human | All or nothing |
| 7 | Store the source page and box for each value | A reviewer cannot check it |
| 8 | Save human corrections as new test cases | Throwing them away |

### 3.2 A voice agent
| Step | Do | Mistake |
|---|---|---|
| 1 | Write the tasks the caller needs, and when to hand over to a person | A general chatbot on a phone |
| 2 | Choose cascade or speech-to-speech | Choosing by demo |
| 3 | Set a latency budget and measure each stage | Only measuring the total |
| 4 | Stream every stage | Waiting for the full reply |
| 5 | Tune turn detection on recordings of your users | Default settings |
| 6 | Handle barge-in, silence, noise, "repeat that", language change | Happy path only |
| 7 | Confirm numbers and names before acting | Acting on a misheard amount |
| 8 | Log transcripts and audio with consent; review failures weekly | No record |

## 4. Variations and tools

### 4.0 Tools in this chapter
"Run" means it ran here. **NOT RUN** needs an account, a key or a GPU. "Named" means listed so you can recognise it; we wrote no code for it.

| Tool | What it is | Choose it when | Here |
|---|---|---|---|
| Claude, GPT, Gemini, Nova vision | hosted VLMs | hard or varied images, quick start | Claude, Gemini code **NOT RUN** |
| Qwen3-VL (Apache-2.0) | open VLM family | self-hosting with real quality; needs a GPU | named |
| SmolVLM (Apache-2.0) | very small VLM | learning, edge devices | run |
| Tesseract | classic open OCR engine | clean printed text, no GPU | run |
| RapidOCR | PaddleOCR models on ONNX Runtime | photos and scans on CPU | run |
| PaddleOCR, PaddleOCR-VL | OCR toolkit and small document VLM (Apache-2.0) | many languages, self-hosted | named |
| EasyOCR, Surya | other open OCR toolkits | compare on your pages | named |
| olmOCR, DeepSeek-OCR, Granite-Docling | open VLMs made for page to text | page conversion at volume, with a GPU | named |
| Docling (MIT) | converts files to Markdown or JSON with layout and tables | RAG ingestion, self-hosted | run |
| Marker, MinerU, Unstructured | other converters (check the licence and version) | compare with Docling | named |
| pypdfium2, pdfplumber, PyMuPDF | read the PDF text layer (PyMuPDF is AGPL or paid) | digital PDFs | pypdfium2 run |
| LayoutLM-style models | token classifiers that use text and position | you fine-tune on your own forms | named |
| AWS Textract, Bedrock Data Automation | managed document and media extraction | AWS shops | **NOT RUN** |
| Azure Document Intelligence | managed layout, prebuilt and custom extraction | Azure shops | **NOT RUN** |
| Google Document AI | managed processors | Google Cloud shops | **NOT RUN** |
| CLIP, SigLIP 2 | image-text embeddings | image search, zero-shot labels | CLIP run |
| Cohere Embed v4, Amazon Nova and Titan multimodal embeddings | hosted image-text embeddings | managed search | named |
| ColPali, ColQwen, ColSmol | late-interaction page retrieval | visual documents | ColSmol run |
| Qdrant, Vespa | stores that support many vectors per item | late interaction in production | named (chapter 4) |
| Whisper, faster-whisper, whisper.cpp | open speech recognition (MIT) | self-hosted, batch | faster-whisper run |
| WhisperX, pyannote | word timing and speaker labels | meetings, calls | named |
| NVIDIA Parakeet (CC-BY-4.0) | open, fast recogniser | GPU serving | named |
| Amazon Transcribe, Azure AI Speech, Google Speech-to-Text | cloud speech | streaming, compliance | Transcribe **NOT RUN** |
| gpt-transcribe, gpt-live-transcribe, Deepgram, AssemblyAI | hosted recognisers | quick, good streaming | OpenAI **NOT RUN** |
| Piper (GPL-3.0), eSpeak NG | small local TTS | offline, CPU | run |
| Kokoro, Chatterbox | open neural TTS (Apache-2.0, MIT) | better open voices | named (Kokoro's package did not support Python 3.13) |
| Amazon Polly, Azure, Google, ElevenLabs, Cartesia | hosted voices | natural voice, many languages | Polly **NOT RUN** |
| OpenAI Realtime, Gemini Live, Amazon Nova Sonic | speech-to-speech APIs | lowest latency, natural turns | OpenAI **NOT RUN** |
| Pipecat (BSD-2), LiveKit Agents (Apache-2.0) | voice agent frameworks | you want to swap parts | **NOT RUN** (imports checked) |
| Silero VAD, Smart Turn | voice activity and end-of-turn models | turn detection | run |
| Twilio and similar | phone numbers and audio streams | phone agents | named |
| Stable Diffusion, FLUX.1-schnell, `diffusers` | open image generation | control and self-hosting | tiny-sd run |
| ComfyUI, ControlNet, LoRA | workflow tool and control add-ons | production image pipelines | named |
| gpt-image, Gemini image models, Stability on Bedrock | hosted image generation | quality without GPUs | OpenAI **NOT RUN** |
| Veo and Gemini Omni, Luma Ray, Runway, Wan 2.2 (open) | video generation | marketing and media | named |

**Things that have changed** (this area moves fast; check before you design):
- OpenAI's Sora video API shut down on 24 September 2026, and DALL-E on 12 May 2026 (OpenAI deprecations page).
- On Bedrock, Amazon Nova Canvas, Nova Reel and the first Nova Sonic have reached end of life; Nova 2 Sonic and 2.5 Sonic are listed. Several Stability image models are legacy from 9 November 2026, with end of life on 9 May 2027 (AWS lifecycle page).
- OpenAI lists several older audio models for shutdown in early 2027, including `whisper-1` and `tts-1`. The open Whisper models are not affected.

### 4.1 Asking a hosted VLM
- **What:** send image or PDF blocks with a question; ask for JSON that fits a schema.
- **Use:** varied layouts, photos, charts, handwriting. **Do not use** as the only check on money or identity fields, or when data may not leave your network.
- **Trade-off:** least code; cost per page, and it can return a confident wrong value.
- **Practice:** send one page per image block, label pages, ask for "unreadable" as an allowed answer, and crop or tile small print.
- **Example:** `code/cloud/claude_documents.py` (**NOT RUN**). It uses a JSON schema, includes a `legible` field and checks `stop_reason`. Others: `ask_about_image` in `cloud/aws_media.py` (Bedrock Converse) and `gemini_read_image` in `cloud/openai_google_media.py`. On Bedrock, Claude Sonnet 5.6 is called through an **inference profile** ID (such as `us.anthropic.claude-sonnet-5-6`), which may route the request to other Regions.

### 4.2 Running a VLM yourself
- **What:** download an open model and call it with `transformers` or serve it with vLLM (chapter 11).
- **Use:** private data, high steady volume. **Do not use** when volume is low: a GPU costs money while idle.
- **Trade-off:** full control; you own quality, serving and upgrades.
- **Example:** `ex01` runs SmolVLM on a CPU. Small models read clean pages and fail on degraded ones (section 6.1).
- **Fine-tuning** a small VLM or LayoutLM-style model on your forms is often better than a larger general model (chapter 10). Prove it on your test set.

### 4.3 Six ways to read a document
| Way | What | Use | Do not use | Trade-off | Small example |
|---|---|---|---|---|---|
| Text layer | read stored characters | digital PDFs | scans | free, exact; layout partly lost | 0.90 of table cells by splitting lines |
| OCR plus rules | read pixels, then patterns | one fixed layout, printed | many layouts | cheap; rules break | `rules()` in `ex01` |
| Layout toolkit | layout, order, tables, OCR | RAG ingestion, tables | simple receipts in bulk | slower; heavy install | Docling, 1.00 of cells |
| VLM | ask for fields | varied or messy pages | unchecked critical values | flexible; cost and invention | `claude_documents.py` |
| Cloud service | managed OCR, forms, tables, prebuilt and custom | at volume with a cloud contract | data rules forbid it | less work; per page price, lock-in | `aws_media.py` |
| Cascade | cheap first, escalate doubtful pages | most production systems | tiny volume | best cost; more moving parts | `ex13` |

**Hybrid input** (OCR text and the page image together) is worth testing on dense tables. It costs more tokens, so prove the gain on your pages.

**Routing without ground truth.** Do not ask the model "how confident are you?" and trust the number. Use signals you can check:

```python
def valid(fields):
    """Format checks that need no ground truth."""
    try:
        datetime.date.fromisoformat(fields["date"])
    except ValueError:
        return False
    return bool(fields["invoice_no"]) and bool(fields["total"])


def route(a, b):
    if not valid(a):
        return "review"
    if b is not None and any(normalise(a[k]) != normalise(b[k]) for k in FIELDS):
        return "review"
    return "approve"
```
Other good signals: line items add up to the total; the vendor exists in your database; two different readers agree; OCR's own word scores, after you have checked them against labels.

### 4.4 The cloud services side by side
| Need | AWS | Azure | Google Cloud |
|---|---|---|---|
| OCR | Textract `DetectDocumentText` | Document Intelligence read model | Document AI OCR processor |
| Tables and forms | Textract `AnalyzeDocument` (TABLES, FORMS, QUERIES, SIGNATURES, LAYOUT) | layout model | Layout and Form parsers |
| Invoices | Textract `AnalyzeExpense` | prebuilt invoice model | invoice processor |
| Your own fields | Bedrock Data Automation blueprints; Textract adapters | custom models | custom extractor |
| Audio and video | Data Automation; Transcribe | AI Speech | Speech-to-Text |
| Voice out | Polly | AI Speech | Text-to-Speech |

Names and features change; read the current docs before a design. Chapter 15 covers access control and deployment on each cloud.

### 4.5 Image and page embeddings
- **What:** one vector per image (CLIP, SigLIP) or many per page (ColPali family).
- **Use:** "find the slide with the funnel chart", product search, de-duplication. **Do not use** image embeddings to read exact values or small text.
- **Trade-off:** single vectors are cheap and coarse; late interaction is precise and large.
- **Prompt templates matter:** "a picture of a {label}" beat the bare label in our run.
- **Example:** `ex03`.

### 4.6 Multimodal RAG: three designs
| Design | Index | Answer from | Use when | Cost |
|---|---|---|---|---|
| A. Turn everything into text | OCR or layout tool; captions for figures | text | most documents are text and tables | lowest; loses what captions miss |
| B. Shared image-text embeddings | page or figure vectors | page image | photos, products, simple figures | low; coarse |
| C. Late interaction on page images | many vectors per page | page image | charts, forms, complex layouts | high storage and indexing time |

A common strong design: run A and C, fuse the two ranked lists, then give the VLM **both** the page image and its text.

```python
def rrf(*rankings, k=60):
    """Reciprocal rank fusion: add 1 / (k + rank) from each list."""
    fused = []
    for lists in zip(*rankings):
        score = {}
        for ranked in lists:
            for i, page in enumerate(ranked, 1):
                score[page] = score.get(page, 0) + 1 / (k + i)
        fused.append(sorted(score, key=score.get, reverse=True))
    return fused
```
This is **reciprocal rank fusion**, the same as hybrid search in chapter 4. Chapter 5 covers the rest of RAG: chunking, citations, access control. Those still apply to pages.

### 4.7 Speech to text choices
| Choice | Use | Do not use | Trade-off |
|---|---|---|---|
| Small open model on CPU | offline, batch, privacy | noisy calls with rare words | free; more errors |
| Large open model on GPU | high volume, private | low volume | quality and cost of a GPU |
| Hosted batch | recordings | real-time agent | simple |
| Hosted streaming | voice agents, captions | cheap bulk jobs | low latency, higher price |

Ways to reduce errors, cheapest first:
1. Better audio: 16 kHz or the native rate, one channel per speaker.
2. VAD to remove silence.
3. Give the expected words (`hotwords`, `initial_prompt`, or a provider's custom vocabulary).
4. Fix known terms after transcription with a list.
5. Fine-tune on your own audio.

### 4.8 Text to speech choices
| Choice | Use | Trade-off |
|---|---|---|
| Rule-based (eSpeak NG) | alerts, tests, tiny devices | instant and robotic |
| Small neural (Piper) | offline assistants | clear enough on CPU |
| Large or hosted neural | customer-facing calls | natural; price per character or token |
| Cloned voice | a brand voice, with consent | legal and fraud risk |

Always **normalise text** first: money, dates, order codes, abbreviations. Some engines accept **SSML**, a markup that says how to read something (`cloud/aws_media.py` reads an account number digit by digit).

### 4.9 Voice agent stacks
| Stack | What you write | Use | Do not use | Trade-off |
|---|---|---|---|---|
| Your own loop | everything | learning | production calls | you will rebuild hard parts |
| Pipecat | a pipeline of processors | full control of stages | you want least code | more wiring |
| LiveKit Agents | a session with STT, LLM, TTS, VAD | WebRTC rooms and telephony | rooms do not fit your transport | tied to its model |
| Speech-to-speech API | one session, events | natural turns, little code | you must inspect or filter text first | less control, audio-token pricing |

- **Turn settings in the OpenAI Realtime API:** `server_vad` (silence based, with `threshold`, `prefix_padding_ms`, `silence_duration_ms`) or `semantic_vad` (with `eagerness`).
- **Nova Sonic** uses a two-way streaming call (`InvokeModelWithBidirectionalStream`), not Converse. Its model card lists tool use.
- **Tools on a call:** say "let me check" while a slow tool runs, and ask for confirmation before anything that changes data (chapter 7).
- **Code:** `cloud/voice_frameworks.py` and `realtime_voice` in `cloud/openai_google_media.py` (**NOT RUN**).

### 4.10 Controlling image generation
| Need | Technique |
|---|---|
| Change part of an image | inpainting (mask), outpainting (extend) |
| Follow a pose, sketch or depth | ControlNet |
| Same product or style every time | LoRA or DreamBooth trained on a few images |
| Start from a picture | image-to-image |
| Fewer steps | distilled models and faster samplers |
| Text inside the image | a newer model, or add the text yourself in code |

**Do not** use generated images as evidence, for real people without consent, or for exact diagrams and numbers (draw those with code).

## 5. Production

### 5.1 A document pipeline
```mermaid
flowchart LR
  UP[Upload API] --> OS[(Object storage)] --> Q[[Queue]] --> W[Workers]
  W --> R1[Cheap reader] --> VAL{Checks pass?}
  VAL -- yes --> DB[(Database)]
  VAL -- no --> R2[Stronger model] --> VAL2{Checks pass?}
  VAL2 -- yes --> DB
  VAL2 -- no --> HQ[Review screen] --> DB
  HQ --> EV[(New test cases)]
  W --> TR[Traces, cost, errors]
```
- **Scale:** documents are slow and bursty, so use a queue (chapter 2), retries, and one job per page for long files.
- **Idempotency:** the same file uploaded twice must not be paid twice.
- **Latency:** render at the smallest size that passes your tests; run pages in parallel within rate limits.

### 5.2 Cost
Run `code/ex12_cost.py`. Token counts follow the Claude docs; prices were read on 27 December 2026.

| 1,000 images of | Tokens each | Opus 5.6 | Sonnet 5.6 | Haiku 5.5 |
|---|---|---|---|---|
| 200x200 | 64 | $0.26 | $0.13 | $0.01 |
| 1000x1000 | 1296 | $5.18 | $2.59 | $0.13 |
| 1654x2339 (A4, 200 DPI) | 4756 | $19.02 | $9.51 | $0.48 |

This is **input only**. Haiku 5.5 has a higher price for prompts over 100,000 tokens.

| 100,000 pages a month | Input cost | Price source |
|---|---|---|
| Google Enterprise Document OCR | $150 | $1.50 per 1,000, search only |
| Google Layout Parser | $1,000 | $10 per 1,000, search only |
| Google Form Parser | $3,000 | $30 per 1,000, search only |
| AWS Textract tables | $1,500 | $15 per 1,000, search only |
| Page image to Sonnet 5.6 | $951 | pricing page, opened |
| Page image to Haiku 5.5 | $48 | pricing page, opened |

These rows do **not** do the same job: a table parser returns cells; a model call needs output tokens and checking. With cheap OCR and 20% of pages escalated to Sonnet, the example comes to $340. The escalation rate drives the bill, so measure it.

**Other costs that surprise people:** human review time, GPU idle time, re-indexing page vectors, audio minutes where nobody speaks, and telephony.

**Voice cost per minute** = STT minutes + LLM tokens + TTS characters + telephony. Speech-to-speech bills audio tokens: `gpt-realtime-2.1` lists $32 input and $64 output per million, the mini model $10 and $20. History is sent again as a call grows, so long calls cost more per minute; watch cached tokens.

Batch APIs halve the price of work that can wait (Claude Batch: 50% off).

### 5.3 Evaluating each part
Chapter 6 has the method. The metrics change:

| Task | Metrics | Notes |
|---|---|---|
| OCR | CER, WER, words found | CER is order-sensitive; a table read in another order scores badly |
| Field extraction | field precision, recall, F1; **document-level** exact rate | report per field; one wrong amount matters more than a wrong name |
| Tables | cell accuracy, TEDS (tree edit distance on table structure) | state whether punctuation is ignored |
| Layout | IoU (overlap of boxes), mAP (average precision over classes) | |
| Visual questions | exact match, ANLS (edit-distance based) | by question type: table, chart, photo |
| Page retrieval | recall@k, MRR, nDCG | chapter 6 |
| STT | WER after normalising; **entity error rate** for names and amounts | test by accent, noise, device |
| TTS | human rating (MOS, mean opinion score), round-trip WER, pronunciation list | round trip does not measure naturalness |
| Turn detection | false cut-offs, missed ends, delay | on recordings of real users |
| Voice agent | task success, time to first audio (p50 and p95), barge-in handled, handover rate | listen to failed calls |
| Image generation | human preference, CLIP similarity, FID (distance between sets of images), safety rate | CLIP similarity misses broken shapes |

```python
def wer(reference, hypothesis):
    """Word error rate after normalising both sides."""
    r, h = normalise(reference).split(), normalise(hypothesis).split()
    return edit_distance(r, h) / max(1, len(r))
```

### 5.4 Monitoring
- Documents: pages a day, auto-approve rate, correction rate per field, cost per document, new layouts.
- Voice: p95 time to first audio per stage, interruptions, repeats ("what?"), hang-ups, handovers.
- Quality drift: a new scanner, a new vendor template or a new microphone can break a system that passed every test. Sample and label every week.

### 5.5 Security, safety and law
| Risk | Control |
|---|---|
| Text inside an image, PDF or audio that gives the model orders | treat all of it as data; least-privilege tools; approval for actions (chapter 13) |
| Invisible or tiny text in a document | show the extracted text to reviewers; do not act on it |
| Personal data in photos, IDs, call recordings | consent, redaction, encryption, short retention |
| Cloned voice used to pass a voice check | do not use voice alone to prove identity |
| Cloning without permission | written consent; keep the record |
| Harmful or branded generated images | filters on prompt and output, human review |
| Poisoned files (very large images, broken PDFs) | size limits, sandboxed parsing |
| AI disclosure | in the EU, the AI Act's transparency duties (Article 50) apply from August 2026: tell people they are talking to AI, and label deepfakes (law-firm summaries; ask your legal team) |

**Provenance:** watermarks and content credentials (C2PA) help, but they can be removed. Absence of a mark proves nothing.

## 6. Code and results

Set up and licences: [code/README.md](code/README.md). All files are invented and made by `make_samples.py`. **The samples are small and synthetic.** They show how to measure; they do not rank products. Timings come from a shared, busy 4-core machine without a GPU.

### 6.1 OCR against small VLMs (`ex01`)
Six invoices, each clean, "medium" (smaller, blurred, tilted, noisy) and "hard". Field F1 covers invoice number, date and total.

| Reader | Clean: CER / words found / field F1 | Medium | Hard |
|---|---|---|---|
| Tesseract | 0.11 / 100% / 1.00 | 0.20 / 91% / 0.90 | 0.89 / 2% / 0.00 |
| Tesseract, image 3x larger first | 0.06 / 85% / 1.00 | 0.49 / 48% / 0.97 | 0.78 / 5% / 0.13 |
| RapidOCR | 0.00 / 100% / 1.00 | 0.01 / 99% / 0.97 | 0.47 / 36% / 0.78 |

| VLM (field F1) | Clean | Hard |
|---|---|---|
| SmolVLM 256M | 0.94 | 0.28 |
| SmolVLM 500M | 1.00 | 0.39 |

What this shows:
- **Upscaling was not a free fix.** On medium images it found far fewer words, while field F1 rose a little. One change, two metrics, opposite directions.
- On hard images the VLMs **invented** values: one gave the date as the invoice number, another returned "Nov-1992". OCR failures here were mostly missing or garbled values, which format checks can catch.
- The VLMs saw images at a reduced size (long edge 1024) to run on CPU, and took roughly 7 to 35 seconds per question across runs. A large hosted model will do much better; test it, do not assume it.

**Routing (`ex13`),** all 18 images:

| Rule | Approved | Wrong among approved | Sent to review |
|---|---|---|---|
| RapidOCR plus format checks | 12 of 18 | 0 | 6 |
| RapidOCR and Tesseract must agree | 8 of 18 | 0 | 10 |

The stricter rule only added review work here. That could change on other data, so measure both sides: errors that pass, and work created.

### 6.2 Tables (`ex02`)
| Method | Table cell accuracy |
|---|---|
| PDF text layer, split on spaces | 0.90 |
| Tesseract on the scan, split on spaces | 0.75 |
| Docling, digital PDF | 1.00 |
| Docling, scan (with Tesseract) | 1.00 ignoring punctuation, **0.85 exact** |

Docling found the structure of this simple table. On the scan, border lines came through as `|` characters inside some cells. Our first score ignored punctuation and hid it: **decide what "correct" means before you score.**

### 6.3 CLIP (`ex03`)
18 drawn images of 6 kinds. Zero-shot with the bare label: 16 of 18. With "a picture of a ...": 18 of 18. Text-to-image search: top-1 0.83, recall@3 0.78, MRR 0.88. The query "comparing amounts with columns" returned three tables, not bar charts: "columns" pulled it the wrong way.

### 6.4 Multimodal RAG (`ex04`)
Eight report pages (four tables, four bar charts, two of them without value labels), 16 questions.

| Retriever | recall@1 | MRR |
|---|---|---|
| OCR text + text embeddings | 1.00 | 1.00 |
| CLIP on the page image | 0.81 | 0.87 |
| ColSmol late interaction | 1.00 | 1.00 |
| Fusion of the first and third | 1.00 | 1.00 |

Then each question was answered **with the correct page given**, to test reading alone:

| Reader | Tables (8) | Charts with labels (4) | Bar height only (4) | All |
|---|---|---|---|---|
| OCR text + Qwen2.5-0.5B | 4 | 1 | 1 | 6 of 16 |
| Page image + SmolVLM-500M | 7 | 3 | 4 | 14 of 16 |

- The retrieval test was **too easy**: every page has a clear title, so text search never had to read a chart. Do not conclude that late interaction adds nothing.
- On the table we inspected, OCR read the text correctly and the small text model still picked the wrong column. Separate retrieval errors, reading errors and reasoning errors.
- OCR text holds no bar heights, so its 1 right answer there is a guess. That is why the question types are reported apart.
- **Check the scorer.** Our first one passed any reply that contained the answer. The text model once replied "Atlas Beacon Comet Delta", which "answered" two questions and gave 8 of 16. A reply must now give the right value and no rival one.
- CPU indexing with ColSmol took 21 to 70 seconds a page over our runs; OCR took 2 to 25.

### 6.5 Speech to text (`ex05`)
Eight synthetic sentences. "Numbers fixed" turns "five hundred and three" and "503" into the same form before scoring.

| Model | Noise | WER raw | WER numbers fixed |
|---|---|---|---|
| tiny.en | none | 18.5% | 7.0% |
| tiny.en | 10 dB | 19.7% | 3.5% |
| tiny.en | 0 dB | 39.6% | 27.1% |
| base.en | none | 19.4% | 3.7% |
| base.en | 10 dB | 21.5% | 5.8% |
| base.en | 0 dB | 31.6% | 15.4% |

(dB here is the signal-to-noise ratio: 0 dB means noise as loud as speech.)

- **Normalisation changed the score by about five times.** Never compare WER numbers made with different rules.
- More noise did not always mean more errors: tiny.en scored better at 10 dB than on clean audio. Eight sentences are far too few for fine differences.
- At 0 dB, "What is the hotel limit per night for grade B employees?" became "The walk is the hotel limits her nights of rabies and poise."
- **Silence and noise:** base.en wrote "you" for both. A steady tone became "Beep beep beep..." or "eeee". With `vad_filter=True` all six cases were empty.
- **Hotwords:** WER fell from 7.0% to 1.6% (tiny) and 3.7% to 0.0% (base). We took the words from the test sentences, so this is the **best case**. Use your product's vocabulary and test on unseen calls.

### 6.6 Text to speech (`ex06`)
| Voice | Round-trip WER | Seconds of audio per second of work |
|---|---|---|
| Piper (neural) | 3.7% | 10 to 14 |
| eSpeak NG (rules) | 19.7% | 210 to 250 |

| Written | Recogniser heard | Spoken form given to Piper | Recogniser heard |
|---|---|---|---|
| ₹1,204.50 is due. | RUPI-1240 is due. | One thousand two hundred and four rupees and fifty paise is due. | 1,204 rupees and 50 pays is due. |
| Meet me on 03/04. | Beat me on 0 3 slash 0 4 | Meet me on the third of April. | Meet me on the 3rd of April. |
| Part AB-2041 shipped. | Part AB 2041 shipped. | Part A B, two zero four one, shipped. | Part of B 2041 SHIFT. |

Normalising fixed money and dates. It made the part code **worse** here. Test every rule you add, by listening too: the recogniser adds its own errors.

### 6.7 Turn detection and latency (`ex07`, `ex10`, `ex08`)
One sentence with a 0.6 second thinking pause:

| Silence that ends the turn | Turns found |
|---|---|
| 200 ms | 2 (cut off) |
| 500 ms | 2 (cut off) |
| 800 ms | 1 |
| 1200 ms | 1 |

Longer waiting avoids cut-offs and adds that delay to **every** reply.

**Semantic turn detection (Smart Turn, `ex10`):** 3 of 8 synthetic clips right (four unfinished, four finished), about 60 to 180 ms per decision across runs. That is no better than guessing. The model is trained on human speech and our clips are a flat synthetic voice, so this says nothing reliable either way. **Test it on recordings of your users before you trust or reject it.**

**Latency on CPU,** median of 5 questions, including a 0.7 s endpoint wait:

| Reply asked for | Pipeline | STT | LLM | TTS | Caller waits (s) |
|---|---|---|---|---|---|
| two sentences | sequential | 1.02 | 1.90 | 0.30 | 3.93 |
| two sentences | streaming | 0.83 | 1.91 | 0.30 | 3.75 |
| five sentences | sequential | 1.10 | 13.10 | 2.43 | 17.55 |
| five sentences | streaming | 0.92 | 1.79 | 0.61 | 4.09 |

In the streaming rows, LLM and TTS are the time for the **first sentence**. Streaming helps a long reply a great deal and makes no clear difference to a short one. A rerun gave 3.30 (sequential) and 4.08 (streaming) seconds for two sentences, and 16.31 and 4.16 for five. Under heavier load another run took over 20 seconds for two sentences. All are far too slow for a real call; the point is the shape.

```python
for piece in streamer:
    text += piece
    end = re.search(r"[.!?](\s|$)", text)
```
This simple split breaks on "Rs. 500" or "3.5". Production code uses a better sentence splitter.

`ex08` is the control logic as a small state machine. The key detail: a reply that was cancelled can still arrive, so each reply carries an ID and stale ones are dropped.

### 6.8 Diffusion (`ex09`)
A tiny model on 2-D points, with three clusters as three "prompts". The true spread inside a cluster is 0.35.

| Sampling steps | In the right cluster | Spread |
|---|---|---|
| 2 | 100% | 0.27 |
| 5 | 100% | 0.22 |
| 20 | 100% | 0.33 |
| 100 | 100% | 0.36 |

| Guidance | In the right cluster | Spread |
|---|---|---|
| 0 (prompt ignored) | 33% | 1.34 |
| 1 | 100% | 0.33 |
| 3 | 100% | 0.26 (less variety) |
| 8 | 100% | 0.97 (distorted) |

```python
@torch.no_grad()
def sample(model, label, n=2000, steps=20, guidance=1.0, seed=0):
    """DDIM sampling with classifier-free guidance."""
    x = torch.randn(n, 2, generator=torch.Generator().manual_seed(seed))
    y, empty = torch.full((n,), label), torch.full((n,), NONE)
    times = torch.linspace(T - 1, 0, steps).round().long()
    for i, t in enumerate(times):
        tt = torch.full((n,), int(t))
        plain, told = model(x, tt, empty), model(x, tt, y)
        noise = plain + guidance * (told - plain)                 # push towards the prompt
        a = alpha_bar[t]
        x0 = (x - (1 - a).sqrt() * noise) / a.sqrt()
        a_next = alpha_bar[times[i + 1]] if i + 1 < steps else torch.tensor(1.0)
        x = a_next.sqrt() * x0 + (1 - a_next).sqrt() * noise
    return x
```

### 6.9 Text to image (`ex11`)
`segmind/tiny-sd`, two prompts, 512x512, on CPU.

| Steps | Guidance | Seconds per image | CLIP similarity |
|---|---|---|---|
| 4 | 7.5 | 38 | 0.367 |
| 12 | 7.5 | 76 | 0.384 |
| 25 | 7.5 | 145 | 0.378 |
| 25 | 1.0 | 83 | 0.324 |

Times are from the first run; a rerun on a loaded machine gave the same similarity scores and took up to twice as long. We looked at the images: the bicycle frames were broken in **all four** settings, and CLIP similarity did not show it. Guidance 1 lost the bowl from the apple prompt. It was also faster, because it skips the second model call. Always look at samples.

## 7. Failures and debugging
| Symptom | Likely cause | Fix |
|---|---|---|
| Wrong digits read from a clear document | image downscaled too much | crop or tile; check the size actually sent |
| Plausible value that is not on the page | VLM invention on a bad scan | allow "unreadable"; verify against OCR or rules; review |
| Table rows shifted or merged | borderless or multi-page table | layout tool; keep header with each part; add totals check |
| Columns mixed in the text | wrong reading order | layout analysis, not raw OCR |
| Empty text from a PDF | it is a scan | detect and send to OCR |
| Good on tests, bad in production | new templates, phone photos | label production samples; track correction rate |
| Retrieval finds the wrong page | captions or OCR lost the chart | add page-image retrieval |
| Transcript has words nobody said | silence or noise decoded | VAD; drop low-confidence segments |
| Names and amounts wrong | rare words | hotwords, custom vocabulary, confirm aloud |
| Agent cuts people off | silence threshold too short | raise it, or use a turn model |
| Agent feels slow | no streaming, long replies, far region | time every stage; shorter replies; move closer |
| Agent interrupts itself | it hears its own voice | echo cancellation |
| Agent thinks it said things the caller never heard | history not truncated on barge-in | cut to the played audio |
| Numbers read strangely | no text normalisation | normalise; SSML |
| Images ignore the prompt | guidance too low, or prompt too long for the text encoder | raise guidance; shorten |
| Burnt, over-saturated images | guidance too high | lower it |
| Garbled text in images | model limitation | add text in code |
| Out of memory on a VLM | too many tiles | lower image size, one page per request |
| Library fails after an upgrade | audio and model stacks are fragile | pin versions (our run: `av` 19 broke faster-whisper 1.2.1) |

**Debug order for a wrong answer:** (1) look at the exact image or play the exact audio the model received; (2) check the intermediate text; (3) then the prompt and the model. Most bugs are in step 1.

## 8. Interview questions with model answers

### Conceptual
1. **How does a vision-language model read an image?** It splits the image into patches, a vision encoder turns them into vectors, a projector maps them into the LLM's space, and the LLM attends to them with the text. Images therefore cost tokens.
2. **What does CLIP learn?** A shared space where matching images and texts are close, trained by contrasting right and wrong pairs in a batch. It gives zero-shot labels and search, not exact reading.
3. **OCR or VLM?** OCR is cheap, fast, gives positions and tends to fail visibly. A VLM handles varied layouts and meaning, costs more and can invent. Often both, in a cascade.
4. **What is late interaction?** Keeping a vector per token or patch and summing each query token's best match. Better detail, much more storage.
5. **Why does Whisper invent text on silence?** It is a decoder that predicts likely text. With no speech it still produces something. Use VAD and thresholds.
6. **What is WER and its limits?** Substitutions, deletions and insertions divided by reference words. It can exceed 1, treats all words as equal and depends on normalisation.
7. **Cascade or speech-to-speech?** Cascade for control, inspection and choice of parts; speech-to-speech for latency and tone. Decide on task success and latency in a test.
8. **Explain diffusion.** Train a network to predict the noise added to data; generate by starting from noise and removing it in steps. Latent diffusion does this in a compressed space.
9. **What is classifier-free guidance?** Run the denoiser with and without the prompt and move further in the direction of the difference. High values follow the prompt more and reduce variety or distort.
10. **Diffusion, GAN or VAE?** Diffusion: quality and variety, slow. GAN: fast, unstable. VAE: smooth latent space, blurry; used inside latent diffusion.
11. **CTC in one line?** Predict a symbol or blank per audio frame, then merge repeats and drop blanks.

### Coding
1. **Write WER.** Word-level edit distance divided by the number of reference words; normalise first; handle an empty reference. See `metrics.py`.
2. **Fuse two rankings.** Reciprocal rank fusion (section 4.6).
3. **IoU of two boxes.** Overlap area divided by union area; return 0 when they do not touch. See `metrics.py`.
4. **Split a token stream into sentences for TTS.** Buffer tokens, emit at sentence punctuation, handle decimals and abbreviations, flush at the end, and stop on barge-in.
5. **Estimate image tokens.** `ceil(w/28) * ceil(h/28)` after scaling to the limits (`ex12`).

### System design
**A. 10,000 invoices and forms a day.**
- Ask: fields, languages, scan quality, how wrong is acceptable, deadline, data rules.
- Design: upload, object storage, queue, page split, text layer or OCR, schema extraction, checks, escalation, review screen, database with page and box for each value.
- Numbers: estimate pages, cost per page at each stage, escalation rate, reviewer minutes.
- Quality: labelled set per template; field F1 and document-exact rate; CI gate; feedback from corrections.
- Risks: personal data, injected text, duplicate uploads, a new vendor template.

**B. A voice assistant for a hospital appointment line.**
- Scope: book, move, cancel; never give medical advice; hand over to a person on distress or doubt.
- Stack: telephony, VAD and turn detection, streaming STT, LLM with booking tools, streaming TTS.
- Safety: verify identity without relying on voice, read back date and doctor before saving, emergency phrases go to staff at once.
- Latency: budget per stage, deploy near callers, filler phrase for slow tools.
- Evaluate: recorded and simulated calls by accent and noise; task success; false cut-offs; p95.
- Privacy: consent message, redaction, retention, region.

**C. Search and answer over 100,000 manual pages with diagrams.**
- Ingest with a layout tool; index text with hybrid search; add page-image vectors for visual pages only; fuse; rerank; answer with a VLM from the page image and text; cite page numbers; filter by product and permission.

### Scenario
1. **"The demo was 100% correct; production is 70%."** Compare the input images. Phone photos, new templates and downscaling are usual causes. Label a production sample and sort errors by cause.
2. **"Finance says one amount was off by 10 times."** Trace that document: image sent, text read, output, checks. Add a totals check and range check, escalate disagreements, add the case to the test set.
3. **"Callers say the bot keeps interrupting."** Listen, count false cut-offs, raise the silence wait or use a semantic detector, check echo, then measure the added delay.
4. **"Cost doubled this month."** Break down by stage: pages, image size, escalation rate, retries, audio minutes.
5. **"Marketing wants to clone the CEO's voice."** Require written consent and legal review, limit who can use it, disclose AI, keep logs, watermark.

## 9. Exercises and revision sheet

### Exercises
1. Run `ex01`. Add one change (deskew, or threshold to black and white) and report all three metrics.
2. Make the RAG test harder: remove page titles in `make_samples.py` and compare the three retrievers again.
3. Record yourself reading the eight sentences and run `ex05`. Compare with the synthetic results.
4. Record five sentences with thinking pauses and tune `ex07` and `ex10`.
5. In `ex08`, add a "handover to a person" state and test it.
6. In `ex09`, add a fourth cluster close to another one. How does guidance behave?
7. Price your own case with `ex12`.

### One-page revision
| Topic | Remember |
|---|---|
| VLM | encoder, projector, LLM; images cost tokens |
| Image size | smaller is cheaper and can lose small text |
| CLIP | shared space, contrastive training, prompt templates |
| Late interaction | many vectors, MaxSim, precise and large |
| Documents | text layer, then OCR, then layout, then VLM; validate; review |
| Trust | check values with rules and second readers, not self-reported confidence |
| Multimodal RAG | text-ify, image embeddings, or late interaction; fuse; answer from the page |
| STT | VAD, hotwords, normalise before WER, entity errors |
| TTS | normalise text; round trip is not naturalness |
| Voice | cascade against speech-to-speech; stream; budget; turns; barge-in |
| Diffusion | learn to predict noise; latent space; steps; guidance |
| Evaluation | a metric per modality, and always look and listen |
| Cost | per page, per minute, per image; escalation rate |
| Safety | media is untrusted input; consent; disclosure |

## 10. Sources

How checked: **opened** (page read on 26 or 27 December 2026), **search only** (seen in search results), **not opened** (from memory or the reader's books; check before you rely on it).

| Source | Used for | How |
|---|---|---|
| [Claude vision](https://platform.claude.com/docs/en/build-with-claude/vision), [PDF support](https://platform.claude.com/docs/en/build-with-claude/pdf-support), [pricing](https://platform.claude.com/docs/en/about-claude/pricing) | tokens, limits, prices | opened |
| [OpenAI images and vision](https://developers.openai.com/api/docs/guides/images-vision), [pricing](https://developers.openai.com/api/docs/pricing), [deprecations](https://developers.openai.com/api/docs/deprecations), [realtime VAD](https://developers.openai.com/api/docs/guides/realtime-vad) | tokens, prices, shutdowns, turn settings | opened |
| [Bedrock lifecycle](https://docs.aws.amazon.com/bedrock/latest/userguide/model-lifecycle-legacy.md), [model list](https://docs.aws.amazon.com/bedrock/latest/userguide/model-cards.md), [Nova 2.5 Sonic](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-2-5-sonic.md), [Data Automation](https://docs.aws.amazon.com/bedrock/latest/userguide/bda-how-it-works.md) | AWS facts | opened |
| [Bedrock card: Claude Sonnet 5.6](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-5-6.md) | model and inference profile IDs | opened |
| [CORD dataset card](https://huggingface.co/datasets/naver-clova-ix/cord-v2), [CORD GitHub](https://github.com/clovaai/cord) | project data, CC BY 4.0, splits | opened |
| [FUNSD guide](https://github.com/crcresearch/FUNSD) (third party; the author's page was unreachable) | FUNSD non-commercial terms | opened, secondary |
| botocore 1.45.8 service model | AWS request shapes | checked in code |
| [Textract pricing](https://aws.amazon.com/textract/pricing/), [Document AI pricing](https://cloud.google.com/document-ai/pricing) | per-page prices | search only |
| [Gemini API release notes](https://ai.google.dev/gemini-api/docs/changelog) | Gemini model names | search only |
| [OpenAI voice and SIP](https://developers.openai.com/api/docs/guides/voice-sip) | transports | search only |
| [EU AI Act transparency, Goodwin](https://www.goodwinlaw.com/en/insights/publications/2026/08/alerts-technology-dpc-eu-ai-act-transparency-obligations-now-in-force) | Article 50 dates | search only |
| Hugging Face model cards and API, PyPI | licences and versions | opened |
| Installed packages (LiveKit 1.9.7, Pipecat 1.19.0, openai 3.76.1, Azure and Google SDKs) | API names | checked in code |
| Papers: [CLIP](https://arxiv.org/abs/2103.00020), [ColPali](https://arxiv.org/abs/2407.01449), [Whisper](https://arxiv.org/abs/2212.04356), [DDPM](https://arxiv.org/abs/2006.11239), [latent diffusion](https://arxiv.org/abs/2112.10752), [classifier-free guidance](https://arxiv.org/abs/2207.12598) | theory | not opened |

**Reused from the reader's books:** the explanations of CLIP, the VLM encoder-projector design, spectrograms, the voice pipeline and diffusion draw on `LLM-Engineering-Book/7 Multimodal & Generative Media/` (7.1 to 7.4), and the confidence-routing idea on `production_llm/17-multimodal-extraction-pipelines.md`. The text and code here are new; no results were carried over. Some statements there are out of date (model list and library examples), so they were not copied.
