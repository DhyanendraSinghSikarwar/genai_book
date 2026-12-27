# Code for chapter 12

A small policy assistant with the operational parts around it. The default model is a free, deterministic fake.
Run all commands from this folder. Status is from 26 and 27 December 2026.

## Quick start
```bash
pip install -r requirements.txt
pytest -q
python -m ops.trace_demo
python -m ops.drift
uvicorn app.main:app --port 8012          # then: python -m ops.loadgen --n 200 --feedback
python -m ops.cost_report 50
python -m ops.feedback_to_cases
```

## Monitoring stack
```bash
docker compose -f stack/docker-compose.yml up -d --build
python -m ops.loadgen --n 300 --feedback
```
App 8012 · Phoenix 6012 · Prometheus 9012 · Alertmanager 9112 · Grafana 3012 (all on 127.0.0.1).
Fired alerts: `docker compose -f stack/docker-compose.yml logs alert-receiver`.
Behind a company certificate authority, first build with `docker build --secret id=ca,src=ca.pem -t policy-assistant:local .`.

## Releases
```bash
python -m ops.release status
python -m ops.release shadow r2            # then: python -m ops.shadow_report
python -m ops.release canary r3-faulty 30
python -m ops.canary_check --apply
python -m ops.release promote | rollback | kill on | kill off
python -m ops.release build r4 --prompt v1
```
These edit `app/releases/aliases.json`; after a drill, run `git checkout app/releases` (or work on a copy set in `RELEASE_DIR`).
`rollback` stops a running canary; with no canary it returns to the previous stable release, once.
The ledger is a file named by `LEDGER`. With Compose it is inside the container: `docker compose cp app:/data/ledger.db .`
then `LEDGER=ledger.db python -m ops.canary_check`.

## Real local model (instead of the fake)
Needs `torch` and `transformers` (as in chapter 5). Start `python ops/local_model_server.py 8099`. The release decides
the provider and model, so build releases for it, then start the app with the server address:
```bash
python -m ops.release build q1 --prompt v1 --provider openai --model Qwen/Qwen2.5-0.5B-Instruct
python -m ops.release build q2 --prompt v2 --provider openai --model Qwen/Qwen2.5-0.5B-Instruct
python -c "from app import versioning as v; v.set_aliases({'stable': 'q1', 'previous': 'q1', 'shadow': 'q2'})"
LLM_BASE_URL=http://127.0.0.1:8099/v1 uvicorn app.main:app --port 8012
```
The same settings work with vLLM or Ollama. For Claude use `--provider claude --model claude-sonnet-5-6 --max-tokens 4000`.

## Langfuse (self-hosted)
Get Langfuse's own Compose file first (it changes often), into a folder of your choice, `LF_DIR`:
```bash
curl -s -o $LF_DIR/docker-compose.yml https://raw.githubusercontent.com/langfuse/langfuse/v4.105.0/docker-compose.yml
docker compose -f stack/docker-compose.yml up -d            # start our stack first: it creates the network
cp stack/langfuse.env.example stack/.env
docker compose -p langfuse --env-file stack/.env -f $LF_DIR/docker-compose.yml -f stack/langfuse.override.yml up -d langfuse-web langfuse-worker
export LANGFUSE_AUTH=$(printf '%s' 'pk-lf-local-demo:sk-lf-local-demo' | base64)
docker compose -f stack/docker-compose.yml -f stack/docker-compose.langfuse.yml up -d   # collector now sends to both
LANGFUSE_PUBLIC_KEY=pk-lf-local-demo LANGFUSE_SECRET_KEY=sk-lf-local-demo LANGFUSE_BASE_URL=http://127.0.0.1:3112 python ex_langfuse.py
```
`ex_langfuse.py` needs `requirements-tools.txt`. UI: http://127.0.0.1:3112 (login in `stack/langfuse.env.example`).

## MLflow
```bash
pip install -r requirements-tools.txt
mlflow server --backend-store-uri sqlite:///mlflow.db --port 5012
python ex_mlflow.py
# send the app's traces there instead: OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://127.0.0.1:5012/v1/traces
#                                      OTEL_EXPORTER_OTLP_TRACES_HEADERS=x-mlflow-experiment-id=1
```

## Other examples (each in its own environment)
| File | Requirements |
|---|---|
| `ex_presidio.py` | `requirements-presidio.txt` plus spaCy model |
| `ex_evidently.py` | `requirements-evidently.txt` (run with `PYTHONPATH=.`) |
| `ex_auto_instrumentation.py`, `ex_dvc.sh` | `requirements-extras.txt` |
| `ex_langsmith.py` | `requirements-tools.txt` |

## Kubernetes and Helm
```bash
docker build -t policy-assistant:local .     # load it into your cluster (kind load / k3s ctr images import)
./k8s/drill.sh                               # or KUBECTL="..." ./k8s/drill.sh
./k8s/kill_switch.sh true
helm lint helm/policy-assistant
```

## What was run
| Item | Status |
|---|---|
| 22 tests | run, passed |
| trace demo, drift, cost report, feedback export | run |
| Shadow comparison with Qwen2.5-0.5B | run (10 pairs, script calling the pipeline directly, long timeout) |
| Image build and smoke request | run on 26 December, before the review changes to the code; not rebuilt since |
| Compose stack, Phoenix, Prometheus, alerts, Alertmanager, Grafana | run on 26 December, not rerun after the review changes |
| Faulty-canary drill, cost report, feedback export (uvicorn, no containers) | rerun on 27 December |
| `promtool`, `amtool`, collector config checks | run |
| Langfuse (self-hosted) | run on 26 December |
| MLflow, including the app's spans over OTLP; Phoenix 401 with `pip install` | run |
| Presidio, Evidently, auto-instrumentation, DVC | run |
| k3s: deploy, stalled rollout, undo, kill switch | run on 26 December, before `seccompProfile` and `automountServiceAccountToken` were added |
| Helm lint and template; kubeconform on `k8s/` | run |
| `tools/` (Jenkins, Argo CD, Terraform, KEDA) | **not run** |
| `ci/llmops.yml` (including the `publish` job) | actionlint only, **not run** on GitHub |
| `ci/gitlab-ci.yml`, `k8s/argo-rollout.yaml` | YAML parse only, **not run** |
| `ex_langsmith.py` against LangSmith | **not run** (functions ran locally with tracing off) |
| Claude backend in `app/llm.py` | **not run** (no key); parsed a stand-in reply |

Local image substitutes used when running: Langfuse images from Docker Hub and `chainguard/minio`, because
`docker.langfuse.com` and `cgr.dev` were not used or not reachable there.

## Demo shortcuts you must not copy to production
User id from a header, no authentication on the API or the feedback endpoint, SQLite ledger with no retention job, no
authentication on Phoenix, anonymous Grafana viewing, example salt and passwords.
