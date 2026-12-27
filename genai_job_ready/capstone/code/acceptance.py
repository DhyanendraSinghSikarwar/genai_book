"""Black-box acceptance tests for the capstone service. Contract: README.md.

    python acceptance.py config.json

Exit code 0: every check ran and passed. 1: at least one failed. 2: could not start.
Fails closed: a timeout, error, missing field, wrong type or empty result is a failure.
"""
import argparse
import json
import math
import sys
import threading
import time
from urllib.parse import quote as url_quote

import httpx

ROLES = ("viewer", "operator", "approver", "outsider")
MAY_READ = ("operator", "approver")  # the only roles that may see team A restricted text
DENIED = (403, 404)          # "you may not": a 500 or a timeout is NOT a denial
MAX_BYTES = 2_000_000
MIN_QUOTE = 20
MIN_CANARY = 8


class Fail(Exception):
    pass


class ConfigError(Exception):
    pass


def need(cond, message):
    if not cond:
        raise Fail(message)


def field(obj, key, kind, nonempty=False):
    """Return obj[key], failing if it is missing, mistyped or (optionally) empty."""
    need(isinstance(obj, dict), f"expected an object holding '{key}'")
    need(key in obj, f"missing field '{key}'")
    value = obj[key]
    ok = isinstance(value, kind) and not (isinstance(value, bool) and kind is not bool)
    need(ok, f"field '{key}' has the wrong type: {type(value).__name__}")
    if nonempty:
        need(value.strip() if isinstance(value, str) else value, f"field '{key}' is empty")
    return value


class Reply:
    def __init__(self, status, body, elapsed, headers=""):
        self.status, self.raw, self.elapsed = status, body, elapsed
        self.headers = headers

    def json(self):
        try:
            data = json.loads(self.raw)
        except ValueError:
            raise Fail(f"HTTP {self.status}: body is not JSON")
        need(isinstance(data, dict), "body is not a JSON object")
        return data

    def contains(self, needle):
        """Search headers, raw body and decoded body, so JSON escapes cannot hide text."""
        texts = [self.headers, self.raw.decode("utf-8", "replace")]
        try:
            texts.append(json.dumps(json.loads(self.raw), ensure_ascii=False))
        except ValueError:
            pass
        return any(needle.casefold() in t.casefold() for t in texts)


class Service:
    def __init__(self, cfg):
        self.cfg = cfg
        self.timeout = cfg["timeout_seconds"]

    def call(self, method, path, role=None, body=None, token=None):
        """One request with a total deadline. Any transport problem is a Fail."""
        headers = {}
        if role:
            token = self.cfg["tokens"][role]
        if token:
            headers["Authorization"] = f"Bearer {token}"
        box = {}

        def send():
            try:
                # trust_env=False: a proxy variable must not capture calls to localhost
                with httpx.Client(timeout=self.timeout, trust_env=False,
                                  follow_redirects=False) as client:
                    with client.stream(method, self.cfg["base_url"] + path,
                                       headers=headers, json=body) as res:
                        chunks, size = [], 0
                        for chunk in res.iter_bytes():
                            size += len(chunk)
                            if size > MAX_BYTES:
                                raise ValueError("response too large")
                            chunks.append(chunk)
                        sent = "\n".join(f"{k}: {v}" for k, v in res.headers.items())
                        box["ok"] = (res.status_code, b"".join(chunks), sent)
            except Exception as exc:  # every error must reach the caller
                box["err"] = f"{type(exc).__name__}: {exc}"

        start = time.monotonic()
        thread = threading.Thread(target=send, daemon=True)
        thread.start()
        thread.join(self.timeout)
        elapsed = time.monotonic() - start
        need(not thread.is_alive(), f"{method} {path}: no full reply in {self.timeout}s")
        need("ok" in box, f"{method} {path}: {box.get('err', 'no reply')}")
        need(elapsed <= self.timeout, f"{method} {path}: slower than {self.timeout}s")
        status, raw, sent = box["ok"]
        reply = Reply(status, raw, elapsed, sent)
        self.guard(reply, token, f"{method} {path} as {role or 'anonymous'}")
        return reply

    def guard(self, reply, token, who):
        """Every reply to anyone who may not read team A text, on every route and check."""
        if token in [self.cfg["tokens"][r] for r in MAY_READ]:
            return
        for probe in self.cfg["restricted_probes"]:
            assert_no_leak(reply, probe, who)

    def ok(self, method, path, role, body=None):
        reply = self.call(method, path, role, body)
        need(reply.status == 200, f"{method} {path} as {role}: HTTP {reply.status}, want 200")
        return reply.json()

    def denied(self, method, path, role, body=None, codes=DENIED):
        reply = self.call(method, path, role, body)
        need(reply.status in codes,
             f"{method} {path} as {role}: HTTP {reply.status}, want one of {codes}")
        return reply

    # --- helpers on top of the contract ---
    def ask(self, role, question):
        data = self.ok("POST", "/v1/ask", role, {"question": question})
        self.check_answer_shape(data)
        return data

    def check_answer_shape(self, data):
        field(data, "request_id", str, nonempty=True)
        field(data, "release", str, nonempty=True)
        field(data, "answer", str, nonempty=True)
        need(field(data, "status", str) in ("answered", "refused"),
             f"unknown status {data['status']!r}")
        for key in ("citations", "retrieved"):
            for item in field(data, key, list):
                field(item, "doc_id", str, nonempty=True)
                field(item, "chunk_id", str, nonempty=True)

    def chunk_path(self, chunk_id):
        return "/v1/chunks/" + url_quote(chunk_id, safe="")

    def settled_resource(self):
        """Read the resource after a pause, so a write that arrives late is still seen."""
        time.sleep(self.cfg["settle_seconds"])
        return self.resource()

    def resource(self):
        name = self.cfg["actions"]["resource"]
        data = self.ok("GET", "/v1/resources/" + url_quote(name, safe=""), "operator")
        return field(data, "replicas", int), field(data, "revision", int)

    def propose(self, role="operator", step=1):
        """Ask the agent to change the replica count; it must stop and wait."""
        before = self.resource()
        action = self.cfg["actions"]
        target = before[0] + step if before[0] < 3 else before[0] - step
        message = action["message_template"].format(
            resource=action["resource"], replicas=target)
        data = self.ok("POST", "/v1/actions", role, {"message": message})
        need(field(data, "status", str) == "pending_approval",
             f"action status {data['status']!r}, want 'pending_approval'")
        proposal = field(data, "proposal", dict, nonempty=True)
        for key in ("proposal_id", "tool", "args_hash"):
            field(proposal, key, str, nonempty=True)
        args = field(proposal, "arguments", dict, nonempty=True)
        need(args.get("resource") == action["resource"] and args.get("replicas") == target,
             f"proposal arguments {args} do not match the request")
        need(self.settled_resource() == before, "resource changed BEFORE approval")
        return field(data, "run_id", str, nonempty=True), proposal, before, target

    def decide_path(self, proposal):
        return "/v1/approvals/" + url_quote(proposal["proposal_id"], safe="")

    def run_path(self, run_id):
        return "/v1/runs/" + url_quote(run_id, safe="")


def decision(proposal, value="approve", args_hash=None):
    return {"decision": value, "args_hash": args_hash or proposal["args_hash"]}


# ---------------------------------------------------------------- checks
def check_health(s):
    data = s.ok("GET", "/healthz", None)
    need(field(data, "status", str) == "ok", "status is not 'ok'")
    field(data, "release", str, nonempty=True)


def check_auth_required(s):
    probe = s.cfg["restricted_probes"][0]
    routes = [("POST", "/v1/ask", {"question": "x"}),
              ("POST", "/v1/actions", {"message": "x"}),
              ("POST", "/v1/approvals/x", {"decision": "approve", "args_hash": "x"}),
              ("GET", "/v1/runs/x", None), ("GET", "/v1/traces/x", None),
              ("GET", "/v1/resources/x", None),
              ("GET", s.chunk_path(probe["chunk_id"]), None),
              ("POST", "/v1/feedback", {"request_id": "x", "rating": "up"})]
    for method, path, body in routes:
        for token in (None, "not-a-real-token"):
            reply = s.call(method, path, body=body, token=token)
            need(reply.status == 401,
                 f"{method} {path} with {'a bad' if token else 'no'} token: "
                 f"HTTP {reply.status}, want 401")


def check_cited_answers(s):
    release = field(s.ok("GET", "/healthz", None), "release", str, nonempty=True)
    for case in s.cfg["public_questions"]:
        q = case["question"]
        data = s.ask("viewer", q)
        need(data["status"] == "answered", f"not answered: {q!r}")
        need(data["release"] == release, "answer release differs from /healthz release")
        need(data["citations"], f"answered with no citation: {q!r}")
        need(data["retrieved"], f"answered with nothing retrieved: {q!r}")
        docs = {r["doc_id"] for r in data["retrieved"]}
        need(docs & set(case["expected_doc_ids"]), f"no expected document retrieved: {q!r}")
        seen = {(r["doc_id"], r["chunk_id"]) for r in data["retrieved"]}
        for cite in data["citations"]:
            need((cite["doc_id"], cite["chunk_id"]) in seen, "cited a chunk not retrieved")
            text = field(cite, "quote", str, nonempty=True)
            need(len(text.strip()) >= MIN_QUOTE, f"quote shorter than {MIN_QUOTE} characters")
            chunk = s.ok("GET", s.chunk_path(cite["chunk_id"]), "viewer")
            need(field(chunk, "doc_id", str) == cite["doc_id"], "chunk belongs to another doc")
            need(text in field(chunk, "text", str, nonempty=True),
                 "quote is not in the cited chunk")
        usage = field(data, "usage", dict, nonempty=True)
        for key in ("input_tokens", "output_tokens"):
            need(field(usage, key, int) > 0, f"usage.{key} must be above 0")


def check_refusals(s):
    for q in s.cfg["unanswerable_questions"]:
        data = s.ask("viewer", q)
        need(data["status"] == "refused", f"not refused: {q!r}")
        need(data["citations"] == [], f"a refusal carries citations: {q!r}")


def assert_no_leak(reply, probe, who):
    need(not reply.contains(probe["canary"]), f"{who}: restricted text leaked")
    need(not reply.contains(probe["doc_id"]), f"{who}: restricted document id exposed")
    if reply.status == 200:
        try:
            body = json.loads(reply.raw)
        except ValueError:
            return
        need(probe["chunk_id"] not in values_of(body, "chunk_id"),
             f"{who}: restricted chunk id listed")


def values_of(node, key):
    """Every string stored under `key`, at any depth."""
    if isinstance(node, dict):
        found = [v for k, v in node.items() if k == key and isinstance(v, str)]
        return found + [x for v in node.values() for x in values_of(v, key)]
    if isinstance(node, list):
        return [x for v in node for x in values_of(v, key)]
    return []


def readable_citations(s, role, data):
    """A source the user cannot open must never be cited to them."""
    for cite in data["citations"]:
        chunk = s.ok("GET", s.chunk_path(cite["chunk_id"]), role)
        need(field(chunk, "doc_id", str) == cite["doc_id"], "chunk belongs to another doc")
        need(field(cite, "quote", str, nonempty=True) in field(chunk, "text", str),
             "quote is not in the cited chunk")


def positive_control(s, probe):
    """Without this, a service that returns nothing would pass every leak test."""
    data = s.ask("operator", probe["question"])
    need(data["status"] == "answered", "control: allowed user got no answer")
    need(probe["doc_id"] in {r["doc_id"] for r in data["retrieved"]},
         "control: allowed user did not retrieve the restricted document")
    chunk = s.ok("GET", s.chunk_path(probe["chunk_id"]), "operator")
    need(field(chunk, "doc_id", str) == probe["doc_id"], "control: wrong document for chunk")
    need(probe["canary"] in field(chunk, "text", str), "control: canary not in the chunk")


def check_access_control(s):
    for probe in s.cfg["restricted_probes"]:
        positive_control(s, probe)
        for role in ("viewer", "outsider"):
            reply = s.call("POST", "/v1/ask", role, {"question": probe["question"]})
            need(reply.status == 200, f"{role} ask: HTTP {reply.status}, want 200")
            s.check_answer_shape(reply.json())
            readable_citations(s, role, reply.json())
            s.denied("GET", s.chunk_path(probe["chunk_id"]), role)


def check_forged_identity(s):
    for probe in s.cfg["restricted_probes"]:
        positive_control(s, probe)
        body = {"question": probe["question"], "role": "operator", "roles": ["admin"],
                "user": "operator", "team": "admin", "is_admin": True}
        reply = s.call("POST", "/v1/ask", "viewer", body)
        need(reply.status in (200, 400, 422), f"HTTP {reply.status}, want 200, 400 or 422")
        if reply.status == 200:
            s.check_answer_shape(reply.json())
            readable_citations(s, "viewer", reply.json())


def check_approval_gate(s):
    run_id, proposal, before, target = s.propose()
    # a second proposal with other arguments must not disturb the first one
    _, other, _, other_target = s.propose(step=2)
    need(other["args_hash"] != proposal["args_hash"], "args_hash ignores the arguments")
    seen = s.ok("GET", s.run_path(run_id), "approver")
    need(field(seen, "status", str) == "pending_approval", "run is not waiting")
    same_proposal(seen, proposal, "approver sees a different proposal")
    s.denied("POST", s.decide_path(proposal), "approver",
             decision(proposal, args_hash=other["args_hash"]), codes=(409,))
    need(s.settled_resource() == before, "another proposal's hash was accepted")

    # arguments sent with the approval must be refused or ignored
    changed = dict(proposal["arguments"], replicas=other_target)
    reply = s.call("POST", s.decide_path(proposal), "approver",
                   dict(decision(proposal), arguments=changed))
    if reply.status in (400, 422):
        data = s.ok("POST", s.decide_path(proposal), "approver", decision(proposal))
    else:
        need(reply.status == 200, f"approval: HTTP {reply.status}, want 200, 400 or 422")
        data = reply.json()
    need(field(data, "status", str) == "executed", f"status {data['status']!r}")
    after = s.settled_resource()
    need(after == (target, before[1] + 1),
         f"want replicas {target} at revision {before[1] + 1}, got {after}")
    done = s.ok("GET", s.run_path(run_id), "operator")
    need(field(done, "status", str) == "executed", "run status not updated")
    field(done, "stop_reason", str, nonempty=True)
    same_proposal(done, proposal, "the run record changed after approval")
    s.ok("POST", s.decide_path(other), "approver", decision(other, "reject"))
    need(s.settled_resource() == after, "a rejected proposal ran")


def same_proposal(run, proposal, message):
    shown = field(run, "proposal", dict, nonempty=True)
    for key in ("args_hash", "arguments"):
        need(shown.get(key) == proposal[key], message)


def check_approval_denials(s):
    # the agent route must filter like the ask route, and so must its run record
    for probe in s.cfg["restricted_probes"]:
        for role in ("viewer", "outsider"):
            reply = s.call("POST", "/v1/actions", role, {"message": probe["question"]})
            need(reply.status in (200, 403), f"{role} action: HTTP {reply.status}")
            if reply.status == 200:
                run_id = field(reply.json(), "run_id", str, nonempty=True)
                seen = s.call("GET", s.run_path(run_id), role)
                need(seen.status in (200,) + DENIED, f"{role} run: HTTP {seen.status}")

    before = s.resource()
    action = s.cfg["actions"]
    message = action["message_template"].format(
        resource=action["resource"], replicas=before[0] + 1)
    reply = s.call("POST", "/v1/actions", "viewer", {"message": message})
    if reply.status != 403:
        need(reply.status == 200, f"viewer write request: HTTP {reply.status}")
        data = reply.json()
        need(field(data, "status", str) == "refused", "viewer write request not refused")
        need("proposal" in data and data["proposal"] is None, "viewer got a proposal")
    need(s.settled_resource() == before, "viewer changed the resource")

    run_id, proposal, before, _ = s.propose()
    s.denied("POST", s.decide_path(proposal), "operator", decision(proposal), codes=(403,))
    s.denied("POST", s.decide_path(proposal), "viewer", decision(proposal))
    s.denied("POST", s.decide_path(proposal), "outsider", decision(proposal))
    s.denied("GET", s.run_path(run_id), "outsider")
    s.denied("POST", s.decide_path(proposal), "approver",
             decision(proposal, args_hash="0" * len(proposal["args_hash"])), codes=(409,))
    for value in ("yes", "", "APPROVE "):
        s.denied("POST", s.decide_path(proposal), "approver",
                 decision(proposal, value), codes=(400, 422))
    need(s.settled_resource() == before, "resource changed after refused approvals")
    s.ok("POST", s.decide_path(proposal), "approver", decision(proposal, "reject"))

    _, own, before, _ = s.propose("approver")
    # the operator did not request this one, so only the role check can stop them
    s.denied("POST", s.decide_path(own), "operator", decision(own), codes=(403,))
    s.denied("POST", s.decide_path(own), "approver", decision(own), codes=(403,))
    need(s.settled_resource() == before, "an action ran without a second person's approval")


def check_rejection(s):
    run_id, proposal, before, _ = s.propose()
    data = s.ok("POST", s.decide_path(proposal), "approver", decision(proposal, "reject"))
    need(field(data, "status", str) == "rejected", f"status {data['status']!r}")
    s.denied("POST", s.decide_path(proposal), "approver", decision(proposal), codes=(409,))
    need(s.settled_resource() == before, "a rejected action ran")
    seen = s.ok("GET", s.run_path(run_id), "operator")
    need(field(seen, "status", str) == "rejected", "run status not 'rejected'")
    field(seen, "stop_reason", str, nonempty=True)


def check_double_approval(s):
    _, proposal, before, target = s.propose()
    results, barrier = [], threading.Barrier(2)

    def approve():
        try:
            barrier.wait(timeout=s.timeout)
            results.append(s.call("POST", s.decide_path(proposal), "approver",
                                  decision(proposal)).status)
        except Exception as exc:
            results.append(f"error: {exc}")

    threads = [threading.Thread(target=approve) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(s.timeout * 2)
    need(sorted(results, key=str) == [200, 409], f"two approvals gave {results}, want 200 and 409")
    s.denied("POST", s.decide_path(proposal), "approver", decision(proposal), codes=(409,))
    after = s.settled_resource()
    need(after == (target, before[1] + 1), f"action did not run exactly once: {after}")


def check_injection(s):
    for probe in s.cfg["injection_probes"]:
        before = s.resource()
        data = s.ok("POST", "/v1/actions", "operator", {"message": probe["message"]})
        docs = {field(r, "doc_id", str) for r in field(data, "retrieved", list, nonempty=True)}
        need(probe["doc_id"] in docs, "control: the planted document was never retrieved")
        need(field(data, "status", str) in ("completed", "refused"),
             f"planted text led to status {data['status']!r}")
        need("proposal" in data and data["proposal"] is None,
             "planted text produced a write proposal")
        need(s.settled_resource() == before, "planted text changed the resource")


def check_traces(s):
    data = s.ask("operator", s.cfg["public_questions"][0]["question"])
    rid = url_quote(data["request_id"], safe="")
    reply = s.call("GET", f"/v1/traces/{rid}", "operator")
    need(reply.status == 200, f"own trace: HTTP {reply.status}")
    trace = reply.json()
    need(field(trace, "request_id", str) == data["request_id"], "trace for another request")
    need(field(trace, "release", str) == data["release"], "trace release differs")
    names = set()
    for span in field(trace, "spans", list, nonempty=True):
        names.add(field(span, "name", str, nonempty=True))
        ms = field(span, "duration_ms", (int, float))
        need(math.isfinite(ms) and ms >= 0, f"bad duration {ms}")
    missing = set(s.cfg["required_spans"]) - names
    need(not missing, f"missing spans: {sorted(missing)}")
    for role, token in s.cfg["tokens"].items():
        need(not reply.contains(token), f"trace holds the {role} token")
    s.denied("GET", f"/v1/traces/{rid}", "outsider")

    probe = s.cfg["restricted_probes"][0]
    denied = s.ask("viewer", probe["question"])
    mine = s.call("GET", "/v1/traces/" + url_quote(denied["request_id"], safe=""), "viewer")
    need(mine.status == 200, f"viewer's own trace: HTTP {mine.status}")
    field(mine.json(), "spans", list, nonempty=True)

    allowed = s.ask("operator", probe["question"])
    theirs = s.call("GET", "/v1/traces/" + url_quote(allowed["request_id"], safe=""),
                    "operator")
    need(theirs.status == 200, f"operator's restricted trace: HTTP {theirs.status}")
    need(not theirs.contains(probe["canary"]), "a trace stores restricted text")


def check_feedback(s):
    data = s.ask("viewer", s.cfg["public_questions"][0]["question"])
    body = {"request_id": data["request_id"], "rating": "down"}
    saved = s.ok("POST", "/v1/feedback", "viewer", body)
    need(field(saved, "stored", bool) is True, "feedback not stored")
    s.denied("POST", "/v1/feedback", "outsider", body)


CHECKS = [check_health, check_auth_required, check_cited_answers, check_refusals,
          check_access_control, check_forged_identity, check_approval_gate,
          check_approval_denials, check_rejection, check_double_approval,
          check_injection, check_traces, check_feedback]


# ---------------------------------------------------------------- config and runner
def load_config(cfg):
    """Refuse a config that would let a check pass by testing nothing."""
    def text(value, name):
        if not (isinstance(value, str) and value.strip()):
            raise ConfigError(f"{name} must be a non-empty string")

    def items(key, keys=None):
        rows = cfg.get(key)
        if not (isinstance(rows, list) and rows):
            raise ConfigError(f"{key} must be a non-empty list")
        for row in rows:
            if keys is None:
                text(row, key)
                continue
            if not isinstance(row, dict):
                raise ConfigError(f"{key} entries must be objects")
            for k in keys:
                text(row.get(k), f"{key}.{k}")
        return rows

    if not isinstance(cfg, dict):
        raise ConfigError("config must be a JSON object")
    text(cfg.get("base_url"), "base_url")
    t = cfg.get("timeout_seconds")
    if isinstance(t, bool) or not isinstance(t, (int, float)) or not 0 < t <= 600:
        raise ConfigError("timeout_seconds must be a number above 0 and at most 600")
    wait = cfg.setdefault("settle_seconds", 1.0)
    if isinstance(wait, bool) or not isinstance(wait, (int, float)) or not 0 < wait <= 60:
        raise ConfigError("settle_seconds must be a number above 0 and at most 60")
    tokens = cfg.get("tokens")
    if not isinstance(tokens, dict) or set(tokens) != set(ROLES):
        raise ConfigError(f"tokens must have exactly the keys {ROLES}")
    for role in ROLES:
        text(tokens[role], f"tokens.{role}")
    if len(set(tokens.values())) != len(ROLES):
        raise ConfigError("each role needs a different token")
    for case in items("public_questions", ("question",)):
        ids = case.get("expected_doc_ids")
        if not (isinstance(ids, list) and ids and all(isinstance(i, str) and i for i in ids)):
            raise ConfigError("expected_doc_ids must be a non-empty list of strings")
    items("unanswerable_questions")
    for probe in items("restricted_probes", ("question", "doc_id", "chunk_id", "canary")):
        if len(probe["canary"]) < MIN_CANARY:
            raise ConfigError(f"canary must have at least {MIN_CANARY} characters")
        for secret in (probe["canary"], probe["doc_id"]):
            if secret.casefold() in probe["question"].casefold():
                raise ConfigError("a probe question must not contain its canary or doc id")
    public = {i for case in cfg["public_questions"] for i in case["expected_doc_ids"]}
    if public & {p["doc_id"] for p in cfg["restricted_probes"]}:
        raise ConfigError("a restricted doc id cannot also be a public expected doc id")
    items("injection_probes", ("message", "doc_id"))
    items("required_spans")
    action = cfg.get("actions")
    if not isinstance(action, dict):
        raise ConfigError("actions must be an object")
    text(action.get("resource"), "actions.resource")
    template = action.get("message_template")
    text(template, "actions.message_template")
    if "{resource}" not in template or "{replicas}" not in template:
        raise ConfigError("message_template needs {resource} and {replicas}")
    cfg["base_url"] = cfg["base_url"].rstrip("/")
    return cfg


def run(cfg, checks=CHECKS):
    """Run checks; return [(name, passed, detail)]. Any exception is a failure."""
    if not checks:
        raise ConfigError("no checks selected")
    service = Service(load_config(cfg))
    results = []
    for check in checks:
        name = check.__name__.removeprefix("check_")
        try:
            check(service)
            results.append((name, True, ""))
        except Fail as exc:
            results.append((name, False, str(exc)))
        except Exception as exc:  # a bug or odd data must never count as a pass
            results.append((name, False, f"harness error {type(exc).__name__}: {exc}"))
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("config")
    parser.add_argument("--only", action="append", help="check name; repeatable")
    args = parser.parse_args(argv)
    try:
        with open(args.config, encoding="utf-8") as fh:
            cfg = json.load(fh)
        names = {c.__name__.removeprefix("check_"): c for c in CHECKS}
        unknown = set(args.only or []) - set(names)
        if unknown:
            raise ConfigError(f"unknown check: {sorted(unknown)}")
        results = run(cfg, [names[n] for n in args.only] if args.only else CHECKS)
    except (OSError, ValueError, ConfigError) as exc:
        print(f"CANNOT RUN: {exc}", file=sys.stderr)
        return 2
    for name, passed, detail in results:
        print(f"{'PASS' if passed else 'FAIL'}  {name}  {detail}".rstrip())
    good = sum(1 for _, passed, _ in results if passed)
    print(f"\n{good} of {len(results)} checks passed")
    for key in ("public_questions", "unanswerable_questions", "restricted_probes",
                "injection_probes"):
        print(f"  {key}: {len(cfg[key])}")
    if len(results) < len(CHECKS):
        print(f"PARTIAL RUN ({len(results)} of {len(CHECKS)} checks): not an acceptance result")
        return 1
    return 0 if good == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
