# Code for chapter 8

Every example does the same job (look up a damaged order, refund it after approval), so
you can compare frameworks line by line.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python ex01_plain_agent.py start && python ex01_plain_agent.py approve
python ex02_langgraph_agent.py start && python ex02_langgraph_agent.py approve
pytest -q                          # 7 tests, both agents, no model
python measure.py                  # requests and characters sent, per framework
```

| File | Shows | Environment |
|---|---|---|
| `shop.py`, `fake_llm.py` | Synthetic orders database; fake model server (OpenAI and Anthropic formats) | any |
| `ex01` | No framework: loop, checkpoint, approval | `requirements.txt` |
| `ex02`, `ex03` | LangGraph: the same agent; streaming, subgraphs, Send, retries, functional API | same |
| `ex04` to `ex06` | LangChain, LlamaIndex, Haystack | same |
| `ex07` to `ex12` | OpenAI Agents SDK, Claude tool runner, Claude Agent SDK, Google ADK, Pydantic AI, Agent Framework | same |
| `ex13`, `ex14` | AutoGen (archived), DSPy | same |
| `ex15` | CrewAI Crew and Flow | `requirements-crewai.txt` |
| `ex16` | Semantic Kernel | `requirements-sk.txt` |
| `ex17`, `ex19` | Strands Agents; the Bedrock AgentCore runtime contract with staff-only approval, locally | `requirements-strands.txt` |
| `ex20` | AgentCore harness call (NOT RUN) | `requirements-strands.txt` |
| `ex18` | Deep Agents | `requirements-deepagents.txt` |
| `nocode/` | An n8n workflow | Node 24, `n8n@2.50.20` |

**The fake model** follows fixed rules. It proves the wiring (tools run, pauses hold,
resume works). It says nothing about model quality.

**A real small model** (optional, needs `torch` and `transformers`):
```bash
LLM_MODE=local python fake_llm.py 8765        # first terminal
export LLM_BASE_URL=http://127.0.0.1:8765     # second terminal, then run ex01 or ex02
```

Set `CH08_WORKDIR` to choose where the SQLite files go (default: the system temp folder).

## Status on 2026-12-26 (Python 3.13, Linux, CPU)
- Run with the fake model: `ex01` to `ex19`, `test_agents.py`, `measure.py`, the n8n workflow.
- Run with Qwen2.5-1.5B: `ex01` and `ex02`.
- NOT RUN: any real Claude, OpenAI, Gemini or Bedrock call (including `ex08 --real`);
  any AWS deployment; `ex20`; Flowise; the n8n editor in a browser.
- If LlamaIndex raises `PermissionError: ... multiply-linked file` after installing with
  `uv`, reinstall with `--link-mode=copy` (seen here with its `nltk` data).
