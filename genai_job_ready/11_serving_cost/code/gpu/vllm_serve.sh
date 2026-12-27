# NOT RUN (needs an NVIDIA GPU). Flags checked against docs.vllm.ai/en/stable on 2026-12-27.
pip install vllm==0.36.0

# Every server below listens on 127.0.0.1 only. To expose one, put a gateway in front: vLLM's
# --api-key protects only some paths (docs.vllm.ai/en/stable/usage/security). Run one at a time.

# 1) Baseline server, OpenAI-compatible, port 8000
vllm serve Qwen/Qwen2.5-7B-Instruct \
  --max-model-len 8192 \
  --max-num-seqs 128 \
  --enable-prefix-caching \
  --host 127.0.0.1 \
  --api-key "${VLLM_API_KEY:?set VLLM_API_KEY first}"

# 2) Quantized weights: the checkpoint carries its own method (AWQ here)
vllm serve Qwen/Qwen2.5-7B-Instruct-AWQ --max-model-len 8192 --host 127.0.0.1

# 3) Two GPUs as one replica (tensor parallel), or two replicas (data parallel)
vllm serve Qwen/Qwen2.5-7B-Instruct --tensor-parallel-size 2 --host 127.0.0.1
vllm serve Qwen/Qwen2.5-7B-Instruct --data-parallel-size 2 --host 127.0.0.1

# 4) Speculative decoding with a draft model
vllm serve Qwen/Qwen2.5-7B-Instruct --host 127.0.0.1 \
  --speculative-config '{"method":"draft_model","model":"Qwen/Qwen2.5-0.5B-Instruct","num_speculative_tokens":5}'

# 5) Several LoRA adapters on one base model; a request picks one with "model": "support"
vllm serve meta-llama/Llama-3.2-3B-Instruct --host 127.0.0.1 \
  --enable-lora \
  --lora-modules support=/models/lora-support sql=/models/lora-sql \
  --max-loras 2

# Load test (our script, or vLLM's own benchmark) and metrics
python ../loadtest.py --url http://127.0.0.1:8000 --model Qwen/Qwen2.5-7B-Instruct \
  --api-key "$VLLM_API_KEY" --requests 200 --rate 4 --max-tokens 256
curl -s http://127.0.0.1:8000/metrics | grep -E "num_requests_(running|waiting)|kv_cache_usage|preemptions|prefix_cache"
