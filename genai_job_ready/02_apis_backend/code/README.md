# Code for chapter 2

```bash
pip install -r requirements.txt
pytest -q                          # 41 tests, no keys, no network
python ex01_async.py               # blocking versus async
python ex02_backoff.py             # jitter simulation
python run_local.py                # local model on 8 made-up receipts (slow on CPU)
APP_KEYS=dev-key:dev LLM_PROVIDERS=local uvicorn app:app    # Python 3.11 or later
```

`run_local.py` and `LLM_PROVIDERS=local` import `../../05_rag/code/models.py`.

## Tool examples
```bash
pip install -r requirements-tools.txt          # use a separate virtual environment
python tool_web.py ; python tool_grpc.py ; python tool_libraries.py ; python tool_auth.py
redis-server --port 6390 --save '' &
python tool_redis.py
celery -A tool_celery worker --pool=solo --loglevel=warning &
python tool_celery.py
```

## What ran (2026-12-26, Python 3.13, CPU)
| Item | Status |
|---|---|
| 41 tests, `ex01`, `ex02`, `run_local.py`, local server | Run |
| Claude, OpenAI, Gemini adapters and batch | Run only against `fake_vendor.py`. **Real providers NOT RUN** (no keys) |
| `tool_web`, `tool_grpc`, `tool_libraries`, `tool_redis`, `tool_celery`, `tool_auth` | Run locally |
| `tool_kafka.py`, `tool_temporal.py` | Imported only, **NOT RUN** (no server) |
| OpenAI batch upload | **NOT RUN** (only the input file is built) |

The fake vendor's shapes were written from documentation and SDK types. It cannot show how real services behave.

## Front ends, load tests, Django, Go (added 2026-12-27)
Install `requirements.txt` and `requirements-ui.txt`. Start `LLM_PROVIDERS=fake APP_KEYS=dev-key:dev uvicorn app:app`, then:
`python tool_ui_check.py` (Streamlit and Gradio), `python tool_django.py` (no server needed), `go run client.go`,
`locust -f locustfile.py --headless -u 5 -r 5 -t 20s -H http://127.0.0.1:8000`, `k6 run loadtest_k6.js`. All run.
Most load-test requests get 429: the default rate limit is 1 request a second per client.
