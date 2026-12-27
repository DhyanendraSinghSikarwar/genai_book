# Code for chapter 7

```bash
pip install -r requirements.txt
python agent.py                  # pause, approve, one refund (scripted model)
pytest -q                        # 42 tests, no model
python memory.py                 # downloads bge-small the first time
python sandbox.py                # Linux, root; the last three probes show escapes
python claude_agent.py           # real SDK, fake transport, no network
python claude_sdk_agent.py       # builds options, tests the gate; --live needs credentials
python tool_langgraph.py ask runs.db && python tool_langgraph.py approve runs.db
python experiments.py            # local Qwen2.5-1.5B; tens of minutes on CPU
```
Separate environments: `requirements-frameworks.txt` for `tool_frameworks.py` and `tool_mem0.py`; `requirements-multiagent.txt` for `tool_crew_autogen.py`.

Status on 2026-12-26:
- Run: everything above, `tool_frameworks.py`, `tool_crew_autogen.py`, `tool_mem0.py` (all SDK demos use scripted fake models).
- NOT RUN: any real Claude, OpenAI or Gemini call; `--live` modes; `Dockerfile.sandbox`; PostgreSQL checkpointer; Mem0 with LLM extraction.
- `results.json` holds the local model measurements (one greedy run each). Other hardware or versions may differ.

## Hosted memory clients (added 2026-12-27)
`tool_hosted_memory.py` (`requirements-hosted-memory.txt`): Zep and Letta clients against a fake server. **Not run** live.
