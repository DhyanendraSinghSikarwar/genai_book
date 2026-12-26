# Chapter 9 code

Tested on 2026-12-26: Linux, Python 3.13.18, 4 CPU cores, `mcp` 2.4.1. All data is synthetic.

## Run

```bash
pip install -r requirements.txt
python server.py                # MCP server on stdio (a host normally starts this)
python ex01_wire.py             # raw JSON-RPC, no SDK on the client side
python ex02_client.py           # SDK client: resources, prompt, confirmation, tampered state
python ex03_http_auth.py        # Streamable HTTP with OAuth on localhost
python ex04_host.py             # host with a local model (downloads Qwen2.5-1.5B once; slow on CPU)
python ex05_attacks.py          # rug pull, scanner, token passthrough, confused deputy
python ex06_model_attacks.py    # injected tool result and poisoned description, with the model
python ex07_scale.py            # two replicas, small load test
python ex08_a2a.py              # A2A agent and client
python ex09_skills.py           # Agent Skill loading, Skills over MCP
python ex10_claude.py           # needs ANTHROPIC_API_KEY for the model part
python ex16_tracing.py          # OpenTelemetry spans
python ex18_apps.py             # MCP Apps: a tool with its own UI resource
pytest -q tests                 # 17 tests
```

## Examples that need something else

| Example | Setup |
|---|---|
| `ex11_langchain.py` | second environment from `requirements-langchain.txt`; set `SHOP_SERVER_PYTHON` to the main environment's Python |
| `ex12_fastmcp.py` | environment from `requirements-fastmcp.txt` |
| `ex13_call_typescript.py` | Node 22 or newer; `cd typescript && npm install` |
| `ex14_openai_agents.py` | environment from `requirements-openai-agents.txt`; `SHOP_SERVER_PYTHON` |
| `ex15_google_adk.py` | environment from `requirements-adk.txt`; `SHOP_SERVER_PYTHON` |
| `Dockerfile` | `docker build -t shop-mcp .` then set `SHOP_ISSUER`, `SHOP_JWKS_URL` (your provider's `jwks_uri`), `SHOP_RESOURCE`, `SHOP_HOSTS`, `SHOP_STATE_KEY` |
| `ex17_browser.py` | Node and Chrome or Chromium; downloads `@playwright/mcp@0.0.88` through `npx`. When running as root, put `--no-sandbox` in the `PLAYWRIGHT_MCP` command, inside a container only |
| `sandbox.sh` | Docker |

## What ran and what did not

**Ran:** every Python example above, the tests, MCP Inspector 2.21.0 (CLI: `tools/list` and `tools/call` against `server.py`), the TypeScript server, `ex17_browser.py` (using a locally installed copy of the Playwright MCP server), `claude mcp add` plus `claude mcp list` for `server.py` (connected; no model), the Docker image (build, start, `/health`, `401`, metadata) and `sandbox.sh`.

**Ran only in part**
- `ex10_claude.py`: tool conversion and a call through the wrapper. No API key, so no Claude call and no connector call.
- `ex11`, `ex14`, `ex15`: tool listing (and calling, except ADK). No model was attached.
- The Docker build needed two extra lines on the test machine to trust its network proxy's certificate. They are not in the `Dockerfile`.

**Not run:** Claude API and connector, OpenAI API, Gemini, AWS AgentCore, computer use, browser login with PKCE, a real identity provider, Claude Desktop / Cursor / VS Code configuration, the Tasks extension, AG-UI, ACP, AP2.

## Notes

- `auth_server.py` is a demo identity provider with hard-coded demo secrets. Never deploy it.
- `ex07_scale.py` load numbers were taken while other jobs ran on the machine. Yours will differ.
- `ex04` and `ex06` show one greedy run of one small model. They say nothing about other models.
