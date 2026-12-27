# Project P12: put your policy assistant into production

Build it yourself on top of P5 and P6. No full solution unless you ask.

## Business problem
The assistant may be used by all staff only if the team can see what it does, release changes safely, undo them in minutes, and show what it costs.

## Data
Your P5 circulars and P6 golden set. Traffic: a load script plus a few friends, if allowed. No real personal data.

## Architecture
API container → versioned index → model (local or a provider) · OTel → collector → one trace backend · Prometheus → Alertmanager → a webhook · Grafana · ledger and feedback in Postgres · CI pipeline → image registry → Compose or a small Kubernetes.

## Milestones
| # | Deliverable |
|---|---|
| 1 | SLOs: availability, p95 latency, quality proxy, daily cost |
| 2 | Release manifest: code, prompt, model, data, index |
| 3 | Traces for every step with GenAI attribute names |
| 4 | Masked JSON logs with trace id; retention written down |
| 5 | Metrics, one dashboard, three tested alerts |
| 6 | Docker image; Compose or Kubernetes deployment with probes |
| 7 | CI: tests, P6 gate, image build, smoke test |
| 8 | Shadow and canary with written rollback rules; kill switch |
| 9 | Feedback endpoint and review queue into the golden set |
| 10 | Game day: inject a fault and a bad prompt; write one incident review |

## Acceptance tests
- From a request id you can show the trace, release, prompt version and retrieved documents in under 2 minutes.
- Editing a released prompt file fails CI and the readiness check.
- A planted email and phone number appear in no log, trace or database.
- Stopping the trace backend does not slow or break requests, and an alert or log shows it.
- A faulty canary is rolled back by the written rules.
- Rollback takes one command and no rebuild; you timed it.
- An unhealthy new version never receives traffic.
- The image runs as non-root and holds no secrets.
- Each alert fired at least once in a test.

## Metrics to report
p50 and p95 latency, error share, refusal and uncited share, tokens and cost per successful answer, time to detect and time to roll back in your drill, image size, pipeline duration.

## Hints
- Do tracing before dashboards: you will debug everything else with it.
- Send one hand-made span to your backend and check how it is shown.
- Write rollback rules before the canary.
- Test alerts with `promtool` before waiting for real traffic.
- A fake model makes pipeline tests free; keep one real-model run for quality.

## Stretch goals
Tail sampling; a second backend from the same collector; TTFT with streaming; nightly drift report; Argo Rollouts or a feature-flag service; a gateway with per-team budgets; deploy to a cloud (chapter 15).

## Mock interview questions
1. A user says yesterday's answer was wrong. Walk me through what you open.
2. What exactly is in a release, and how do you roll it back?
3. Which alert woke you in the drill, and why that threshold?
4. What can your canary not detect?
5. Where could personal data still leak?
6. What would break first at 100 times the traffic?

## Resume bullet template (only numbers you measured)
- Productionised a RAG assistant with OpenTelemetry tracing, ___ dashboards and ___ tested alerts; p95 latency ___ s at ___ requests per minute.
- Built shadow and canary releases with automatic rollback rules; rolled back a planted fault in ___ minutes.
- CI gate of ___ tests and ___ eval cases blocked ___; cost per successful answer ___.

State that it is a personal project.
