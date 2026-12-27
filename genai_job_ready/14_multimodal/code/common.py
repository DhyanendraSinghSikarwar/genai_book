"""Shared settings: paths, threads and model names for chapter 14."""
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLES = HERE / "samples"
THREADS = int(os.getenv("CH14_THREADS", "2"))
os.environ.setdefault("OMP_NUM_THREADS", str(THREADS))
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

CLIP_MODEL = "laion/CLIP-ViT-B-32-laion2B-s34B-b79K"       # MIT, 605 MB
VLM_SMALL = "HuggingFaceTB/SmolVLM-256M-Instruct"          # Apache-2.0, 513 MB
VLM_MEDIUM = "HuggingFaceTB/SmolVLM-500M-Instruct"         # Apache-2.0, 1.0 GB
COLSMOL = "vidore/colSmol-256M"                            # MIT adapter on a 456 MB base
ASR_SMALL = "Systran/faster-whisper-tiny.en"               # MIT, 78 MB
ASR_MEDIUM = "Systran/faster-whisper-base.en"              # MIT, 148 MB
PIPER_REPO = "rhasspy/piper-voices"
PIPER_VOICE = "en/en_US/ljspeech/medium/en_US-ljspeech-medium.onnx"  # voice data: public domain
EMBED_MODEL = "BAAI/bge-small-en-v1.5"
LOCAL_LLM = "Qwen/Qwen2.5-0.5B-Instruct"


def set_threads():
    import torch
    torch.set_num_threads(THREADS)
