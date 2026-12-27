# Chapter 14 code

## Set up
```bash
sudo apt-get install tesseract-ocr tesseract-ocr-eng espeak-ng fonts-dejavu
python -m venv venv && venv/bin/pip install -r requirements.txt
venv/bin/pip install --no-deps -r requirements-colpali.txt   # only for ex04, see that file
python -m venv venv-voice && venv-voice/bin/pip install -r requirements-voice.txt
venv/bin/python -B make_samples.py        # all images, PDFs and audio are generated here
```
Run `make_samples.py` first. Models download from Hugging Face on first use.
If downloads fail on the "xet" host, keep `HF_HUB_DISABLE_XET=1` (set in `common.py`).
`CH14_THREADS` sets CPU threads (default 2).

## Files
| File | What it does | Status | Needs |
|---|---|---|---|
| `metrics.py` | CER, WER, field F1, table cells, IoU, recall@k, MRR, percentile, with tests | run | nothing |
| `make_samples.py` | Self-made invoices, report pages, pictures, a PDF, audio | run | Piper voice, faster-whisper base.en |
| `ex01_ocr_vs_vlm.py` | Tesseract, RapidOCR and two small VLMs on invoices (`--vlm`) | run | SmolVLM 256M and 500M |
| `ex02_layout_tables.py` | PDF text layer, Tesseract, Docling tables | run | Docling models, ~500 MB |
| `ex03_clip.py` | Zero-shot classification and text-to-image search | run | CLIP, 605 MB |
| `ex04_multimodal_rag.py` | Page retrieval three ways, then answering (`--answer`) | run | bge-small, ColSmol, Qwen 0.5B, SmolVLM 500M |
| `ex05_speech_to_text.py` | WER, noise, hotwords, silence | run | faster-whisper tiny.en, base.en |
| `ex06_text_to_speech.py` | Piper against eSpeak NG, text normalisation | run | Piper voice |
| `ex07_voice_agent.py` | Turn detection and latency, sequential against streaming | run | base.en, Qwen 0.5B, Piper |
| `ex08_turn_taking.py` | Turn-taking state machine with barge-in | run | nothing |
| `ex09_diffusion.py` | Diffusion from scratch on 2-D points | run | nothing (about 3 min) |
| `ex10_semantic_turn.py` | Smart Turn end-of-turn model | run | voice environment |
| `ex11_text_to_image.py` | tiny-sd: steps, guidance, time, CLIP similarity | run | tiny-sd, ~1 GB |
| `ex12_cost.py` | Token and price arithmetic | run | nothing |
| `ex13_review_routing.py` | Auto-approve or human review, two OCR readers | run | RapidOCR, Tesseract |
| `cloud/aws_media.py` | Textract, Data Automation, Bedrock Converse, Transcribe, Polly | **NOT RUN** on AWS; request shapes checked with botocore Stubber | AWS account |
| `cloud/azure_google.py` | Azure Document Intelligence, Google Document AI | **NOT RUN**; imports checked | accounts |
| `cloud/claude_documents.py` | Claude image or PDF to JSON | **NOT RUN**; request built, not sent | API key |
| `cloud/openai_google_media.py` | Transcribe, image generation, realtime voice, Gemini vision | **NOT RUN**; imports checked | API keys |
| `cloud/voice_frameworks.py` | LiveKit Agents and Pipecat | **NOT RUN**; imports and config checked | voice environment, keys |

## Model licences (model cards, read 26-27 December 2026)
| Model | Licence |
|---|---|
| laion/CLIP-ViT-B-32 | MIT |
| SmolVLM 256M, 500M | Apache-2.0 |
| vidore/colSmol-256M and its base | MIT |
| Systran faster-whisper tiny.en, base.en | MIT |
| Piper `en_US-ljspeech-medium` voice data | public domain (the `piper-tts` package is GPL-3.0) |
| segmind/tiny-sd | CreativeML OpenRAIL-M (use restrictions) |
| Smart Turn (inside Pipecat) | BSD 2-Clause |
| docling layout model; table models | Apache-2.0; CDLA-Permissive-2.0 / Apache-2.0 |

## Reading the numbers
- Timings come from a shared 4-core machine that was also running other jobs. Treat them as rough.
- Samples are small and synthetic. The scores show how to measure, not how good a model is.
