# Code for chapter 3

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python ex01_prompt_parts.py          # no model
python ex02_few_shot.py              # dev split; add --test once you have chosen
python ex03_reasoning.py
python ex04_context.py
python ex05_memory.py
python ex06_caching.py
python ex07_registry.py
python ex08_dspy.py
python ex09_injection.py
pytest -q test_prompts.py            # fast tests
RUN_MODEL_TESTS=1 pytest -q test_prompts.py

# promptfoo (Node)
cd promptfoo && npm install promptfoo@0.128.0
PROMPTFOO_DISABLE_TELEMETRY=1 PROMPTFOO_DISABLE_UPDATE=1 PROMPTFOO_PYTHON=$(which python) npx promptfoo eval -j 1 --no-cache
```

Models (Qwen2.5 1.5B, bge-small) and the Bitext data (CDLA-Sharing-1.0, pinned revision) download from Hugging Face on first run. On 4 CPU cores `ex02`, `ex03`, `ex08` and `ex09` take from several minutes to over an hour (our runs shared the machine with other jobs). `ex03` now allows 600 tokens per worked answer, so it is the slowest.

**Not run:** `claude_examples.py` (no API key; parameter names checked against anthropic 2.25.0), `other_providers.py` (OpenAI and Gemini caching, TextGrad; no keys), `hosted_registries.py` (no Langfuse or LangSmith account; method names checked), `ex10_compression.py` (needs a tokenizer file from a blocked host).
