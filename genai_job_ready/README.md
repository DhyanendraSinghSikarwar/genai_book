# Generative AI, Job Ready

17 chapters, a project after each, a capstone and a tool index. Written for someone with a data science or ML background who is new to building GenAI.

## How to use
- Start at [INDEX.md](INDEX.md). Study order and time estimates are in [PLAN.md](PLAN.md). Interview soon? Do chapters 5, 6, 7, 2, 12, 13, 16 first.
- Read `chapter.md`, run its `code/` (each folder has a README), then build the project yourself.
- `spoken.md` files are for listening. To be quizzed, say "teach me GenAI" in Claude Code.
- Rebuild the single file with `python3 build_book.py`.

## What was not run
Much code ran only with small local models, fake servers or scripted stand-ins, so it shows the mechanics, not how a real model behaves. Not run, in general:
- Calls to real hosted model APIs (Claude, OpenAI, Gemini and others): no keys.
- AWS, Azure, Google Cloud and Databricks deployments, and other paid or hosted services: no accounts.
- Most GPU work (serving engines, large-model training and quantization): no GPU.
- Some clusters, CI pipelines, servers and gated or blocked downloads.

Each chapter and code README says what was run and what was not. Prices, model names, limits and retirement dates were checked in late December 2026 and change often; check the vendor's page before you rely on one. Some figures are marked "search only" or "not opened".

The projects and the capstone are for you to build; no solutions are included.
