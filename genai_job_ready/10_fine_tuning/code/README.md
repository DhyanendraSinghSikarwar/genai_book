# Code for chapter 10

```bash
pip install -r requirements.txt
python -B ex01_data_prep.py
python -B ex02_baselines.py
python -B ex03_hparams.py        # writes work/sweep.json
python -B ex04_lora_sft.py       # needed by ex05, ex06, ex08, ex12, ex13, ex15
python -B ex04_lora_sft.py --qlora
python -B ex05_lora_from_scratch.py
python -B ex06_compare.py
python -B ex07_peft_variants.py  # ex07 to ex17 as needed
```

- Everything runs on CPU. The first run downloads the model and data from Hugging Face. `ex15` also downloads `Qwen2.5-0.5B-Instruct`.
- If model downloads fail behind a proxy, set `HF_HUB_DISABLE_XET=1`.
- Adapters and results go to `work/` (or the folder in `FT_WORK`). Never commit them. Threads: `FT_THREADS` (default 1).
- Times depend on your machine. A GPU changes nothing in the method, only the speed.

## Files
| File | Shows |
|---|---|
| `common.py`, `train_lora.py` | data, scoring, one LoRA run with TRL |
| `ex01_data_prep.py` | splits, duplicates, leakage, loss mask |
| `ex02_baselines.py` | TF-IDF, zero-shot, 10-shot |
| `ex03_hparams.py` | learning rate and rank on validation |
| `ex04_lora_sft.py` | LoRA and QLoRA, the main run |
| `lora_scratch.py`, `ex05_lora_from_scratch.py` | LoRA by hand, checked against PEFT |
| `ex06_compare.py`, `checks.py` | intervals, paired differences, near-duplicates, forgetting |
| `ex07` to `ex10` | PEFT variants, merging, memory, NF4 |
| `ex11` to `ex15` | DPO, GRPO, distillation, continued pretraining, synthetic data |
| `ex16`, `ex17` | hosted requests (offline), DDP and FSDP2 |

## What was run (26 and 27 December 2026)
- `ex01` to `ex17` ran on CPU with Python 3.13. `ex16` is **offline**: it validates request shapes against the SDKs and sends nothing.
- `torch` was a 2.16.0 CUDA build used on CPU only, because the CPU wheel host was blocked. No GPU was used.
- Each training run used up to about 4.5 GB of RAM. Run them one at a time; side by side, the system killed some on a shared 15 GB machine.
- LoRA training took 25 to 32 minutes per run on a shared, loaded CPU.
- The learning rate 1e-2 was added to `ex03` afterwards and run on its own (`run(1e-2, 8)`).
- Review on 27 December: `ex01`, `ex06`, `ex10`, `ex14`, `ex16`, `ex17`, the adapter-folding half of `ex08` and the TF-IDF part of `ex02` were run again. The other numbers come from the first runs (logs and saved predictions were checked); they were not repeated.
- `ex14` now seeds the random generator before it builds the adapter. The LoRA row still moved between three runs (two before that fix, one after): banking 14.4 to 15.1, other English 47.5 to 48.8, general questions 4 to 6 of 12. The chapter shows the last run.
- `ex17` needs `torchrun --nproc_per_node 2 ex17_distributed.py`.
- `not_run/` needs a GPU, another environment or an account. **Not run.** For these, only names or config keys were checked (Unsloth, Axolotl, Tinker against the package contents; the mergekit file against its config class and method docs; the DeepSpeed offload keys against the DeepSpeed source).
- `lora_scratch.py` is imported by `ex05`; `common.py`, `train_lora.py` and `checks.py` are shared.
