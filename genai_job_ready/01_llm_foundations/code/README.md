# Code for chapter 1

```bash
pip install -r requirements.txt
python ex01_attention.py        # and ex02 to ex09
python ex10_providers.py claude # needs an API key
```

- `ex01` to `ex09` ran on 2026-12-26 on a CPU with 4 shared cores, while other jobs were running. Timings are therefore noisy.
- `ex10_providers.py`: **NOT RUN**. It imports, and the parameter names were checked against the installed SDKs; no keys, no local server. `gemini` also needs `GEMINI_MODEL` set.
- `ex08` needs `HuggingFaceTB/SmolLM2-360M` (base). Models download from Hugging Face on first use. If your network blocks the Xet host, set `HF_HUB_DISABLE_XET=1`.
- `models.py` sets `repetition_penalty` to 1.0, because Qwen2.5's `generation_config.json` would otherwise apply 1.1 even to greedy output.
- `ex09` keeps one model in memory at a time.
- On a busy machine set `OMP_NUM_THREADS=2`.
- `tiktoken` is not used: its encoding files could not be downloaded here.
