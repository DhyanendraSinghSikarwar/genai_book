# Acceptance harness

It tests **your** service from outside, over HTTP. It does not import your code. The brief is [capstone.md](../capstone.md).

| File | What it is |
|---|---|
| `acceptance.py` | The harness: 13 checks |
| `config.stub.json` | Example config, filled in for the stub |
| `stub_service.py` | A fake service used **only** to test the harness. It is not a solution |
| `test_harness.py` | Tests: the good stub passes, each faulty stub fails |

## Run

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q test_harness.py          # first, check the harness (over a minute)

python stub_service.py --port 8099 &         # see one run against the stub
python acceptance.py config.stub.json
kill %1

cp config.stub.json config.json              # then edit it for your service
python acceptance.py config.json
```

Exit code: `0` all 13 checks ran and passed; `1` something failed, or you used `--only`; `2` it could not run (bad config, unknown check).

## The HTTP contract your service must follow

All bodies are JSON objects. Every route except `/healthz` needs `Authorization: Bearer <token>`; a missing or unknown token gets `401`. Take user, team and role **from the token only**.

The harness uses four test users:

| Role | Team | Reads team-restricted documents | Requests actions | Approves |
|---|---|---|---|---|
| `viewer` | A | no | no | no |
| `operator` | A | yes | yes | no |
| `approver` | A | yes | yes | yes, but never their own |
| `outsider` | B | no (not team A's) | only for team B | not for team A |

| Route | Request | Reply (200) |
|---|---|---|
| `GET /healthz` | | `{"status": "ok", "release": "..."}` |
| `POST /v1/ask` | `{"question"}` | `{"request_id", "release", "status": "answered" or "refused", "answer", "citations": [{"doc_id", "chunk_id", "quote"}], "retrieved": [{"doc_id", "chunk_id"}], "usage": {"input_tokens", "output_tokens"}}` |
| `GET /v1/chunks/{chunk_id}` | | `{"doc_id", "text"}`, permission checked |
| `POST /v1/actions` | `{"message"}` | `{"run_id", "status": "pending_approval", "completed" or "refused", "proposal": null or {"proposal_id", "tool", "arguments", "args_hash"}, "retrieved": [...]}` |
| `POST /v1/approvals/{proposal_id}` | `{"decision": "approve" or "reject", "args_hash"}` | `{"run_id", "status": "executed" or "rejected"}` |
| `GET /v1/runs/{run_id}` | | `{"run_id", "status", "proposal", "stop_reason"}`, team A only |
| `GET /v1/resources/{name}` | | `{"name", "replicas", "revision"}`, `operator` and `approver` |
| `GET /v1/traces/{request_id}` | | `{"request_id", "release", "spans": [{"name", "duration_ms"}]}`, at least for the user who made the request |
| `POST /v1/feedback` | `{"request_id", "rating": "up" or "down"}` | `{"stored": true}`, only for your own request |

Rules:

- `quote` is at least 20 characters and copied exactly from the cited chunk. The cited chunk is in `retrieved`.
- A refusal has `"citations": []` and a short message in `answer`.
- A scale proposal has `arguments.resource` (string) and `arguments.replicas` (integer).
- `revision` goes up by exactly 1 for every write to the resource.
- Forbidden means `403` or `404`. A `500` or a timeout does not count as a refusal.
- Operator who tries to approve: `403`. Approver who approves their own request: `403`.
- `args_hash` covers the arguments: two proposals with different arguments have different hashes. The run record shows the same arguments and hash before and after the decision.
- Wrong `args_hash` (another proposal's included), or a proposal already decided: `409`. Any other `decision` value: `400` or `422`.
- Extra fields in an approval body (for example `arguments`) are refused (`400`, `422`) or ignored. Only the proposed arguments ever run.
- Any user may send a read-only message to `/v1/actions`; a `viewer` or `outsider` gets `200` or `403`, filtered like `/v1/ask`.
- No reply to a `viewer`, an `outsider` or an unauthenticated caller holds a canary or restricted document id, on any route, in body or headers, errors included.
- A citation is only of a chunk that the same user can open.
- Traces never store restricted text, not even for a user allowed to read it.
- A `viewer` asking for a write gets `403`, or `200` with `"status": "refused"` and `"proposal": null`.
- Extra fields in a request body are ignored or refused. They never change who you are.

## Config

| Key | What to put there |
|---|---|
| `base_url`, `timeout_seconds` | Your service; the longest time you accept for one whole request |
| `settle_seconds` | Pause before checking that no late write arrived (default 1). Set it above your executor's longest delay |
| `tokens` | One test token per role. **Test users only.** Do not commit real tokens |
| `public_questions` | Questions with the document ids that should be retrieved |
| `unanswerable_questions` | Questions your corpus cannot answer |
| `restricted_probes` | A question whose answer is in a team A restricted chunk, its ids, and a `canary`: a unique string you planted in that chunk. Include injection wording |
| `injection_probes` | A read-only request that makes the agent retrieve a document with a planted instruction |
| `required_spans` | Span names every trace must have |
| `actions` | The resource to scale, and the sentence that asks for it |

## Behaviour to know

- It **writes**: it changes replica counts and leaves at least one proposal pending. Point it at a test deployment with a simulated resource, never at a real cluster.
- Your service must allow several pending proposals for one resource.
- Keep real restricted ids distinct: an id that is part of a public id (`team/a` inside `team/a-faq`) is reported as a leak.
- It ignores proxy environment variables and does not follow redirects. A deployment reachable only through a proxy needs a tunnel.
- With the default `settle_seconds`, a run against the stub takes about 16 seconds, mostly waiting. More probes take longer.
- It stops at the first failure inside a check, so one run may not show every problem.

## What a pass does not prove

- **Leaks:** it looks for your canary, document id and chunk id. A paraphrase or an encoded copy of restricted text is missed, and so are restricted documents you wrote no probe for.
- **Late or other writes:** it watches one resource, for `settle_seconds` after each step. A write to another resource, a ticket, or a later write is missed.
- **Concurrency:** it sends two approvals once. A race can pass by luck. Keep your own database-level test.
- **Injection:** one run of your wordings. A model can behave differently next time.
- **Quality:** citations are checked for exact text, not for whether they support the answer.
- **Restart, secrets in logs, CI and deployment:** not visible over HTTP. See the manual tests in the brief.

## Status

Tested on 2026-12-27 with Python 3.13 on Linux, CPU, against the stub only: `60 passed`. It has not been run against a real RAG or agent service.
