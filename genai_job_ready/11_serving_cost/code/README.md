# Code for chapter 11

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export OMP_WAIT_POLICY=PASSIVE        # on a busy CPU, spinning threads ruin timings
python sizing.py && python batching_sim.py && python costs.py
python mechanics.py && python speculative.py && python cascade.py

export WORK=$HOME/llama-work PY=$(which python)
./build_llamacpp.sh        # build llama.cpp, convert and quantize (about 2.3 GB of disk)
./run_experiments.sh       # or name one: quant batch prefix spec rate gateway
```

Ran on 2026-12-27, Python 3.13, 4 CPU cores shared with other jobs (load 5 to 12), no GPU. Timings will differ on your machine. A review rerun the same day (mechanics, speculative, cascade, every `run_experiments.sh` part) reproduced the accuracy results and the main directions; absolute times moved with load.

| File | Shows | Result |
|---|---|---|
| `sizing.py` | GPU memory arithmetic | ran |
| `batching_sim.py` | Static vs continuous batching, paged blocks (**simulation**) | ran |
| `costs.py` | Cost per request, break-even (**example inputs**) | ran |
| `mechanics.py` | Prefill, decode, KV cache, batch size | ran |
| `speculative.py` | Speculative decoding by hand and in transformers | ran (timings vary with load) |
| `cascade.py` | Embedding-to-LLM cascade | ran |
| `build_llamacpp.sh` | Build, convert, quantize | ran end to end in review, with the models already downloaded |
| `run_experiments.sh`, `loadtest.py`, `quality.py`, `gateway.py` | llama-server experiments | ran |
| `batch_claude.py` | Claude Message Batches | **NOT RUN** (no API key); import checked |
| `gpu/vllm_serve.sh`, `gpu/other_engines.sh` | vLLM, SGLang, TensorRT LLM, LMDeploy, Triton | **NOT RUN** (no GPU) |
| `gpu/ray_serve_app.py`, `gpu/kserve.yaml`, `gpu/hpa.yaml` | Ray Serve, KServe, autoscaling | **NOT RUN** (no GPU or cluster) |
| `gpu/ollama.sh`, `gpu/Modelfile` | Ollama | **NOT RUN** (download site blocked) |

- Models from Hugging Face: SmolLM2 135M and 360M Instruct, Qwen2.5-1.5B-Instruct, bge-small-en-v1.5.
- `run_experiments.sh` uses ports 8081 and 8082 on 127.0.0.1 and stops only the servers it started.

## Added 2026-12-27
`gpu/quantize_llmcompressor.py` and the TGI command in `gpu/other_engines.sh`: **not run** (need a GPU).
