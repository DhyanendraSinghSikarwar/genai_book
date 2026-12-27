# NOT RUN (each needs an NVIDIA GPU). Checked against official docs or repositories on 2026-12-27.

# SGLang (docs.sglang.io). --host defaults to 127.0.0.1; set --api-key before exposing it.
sglang serve --model-path Qwen/Qwen2.5-7B-Instruct --mem-fraction-static 0.8 --port 30000
# SGLang with a draft model
sglang serve --model-path Qwen/Qwen2.5-7B-Instruct --speculative-algorithm STANDALONE \
  --speculative-draft-model-path Qwen/Qwen2.5-1.5B-Instruct
# SGLang disaggregated prefill and decode on one node with two GPUs (needs an RDMA device)
sglang serve --model-path meta-llama/Llama-3.1-8B-Instruct --disaggregation-mode prefill \
  --port 30000 --disaggregation-ib-device mlx5_roce0
sglang serve --model-path meta-llama/Llama-3.1-8B-Instruct --disaggregation-mode decode \
  --port 30001 --base-gpu-id 1 --disaggregation-ib-device mlx5_roce0
sgl-router --model-id meta-llama/Llama-3.1-8B-Instruct --no-tokenizer \
  --worker-urls http://127.0.0.1:30000 http://127.0.0.1:30001 --host 127.0.0.1 --port 8000

# TensorRT LLM (NVIDIA/TensorRT-LLM quick start; run inside NVIDIA's container)
trtllm-serve "nvidia/Qwen3-8B-FP8"

# LMDeploy (InternLM/lmdeploy docs)
pip install lmdeploy
lmdeploy serve api_server internlm/internlm2_5-7b-chat --server-name 127.0.0.1 --server-port 23333

# Triton (triton-inference-server/server README) serves a model repository directory.
# It has no API key here and --net=host exposes it on every interface: private network only.
docker run --gpus=1 --rm --net=host -v "${PWD}/model_repository:/models" \
  nvcr.io/nvidia/tritonserver:26.12-py3 tritonserver --model-repository=/models

# TGI (huggingface/text-generation-inference README). Maintenance mode: existing deployments only.
docker run --gpus all --shm-size 1g -p 127.0.0.1:8080:80 -v "$PWD/data:/data" \
  ghcr.io/huggingface/text-generation-inference:3.3.5 --model-id Qwen/Qwen2.5-7B-Instruct
