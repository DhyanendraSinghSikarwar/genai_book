"""Fast checks: no model, no network.  pytest -q"""
import json
import logging
import shutil

import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app import ledger, llm, main, pipeline, telemetry, versioning
from app.logs import JsonFormatter
from app.pii import redact
from ops import canary_check, drift, feedback_to_cases, release

SPANS = InMemorySpanExporter()
telemetry.tracer_provider = telemetry.setup_tracing()
telemetry.tracer_provider.add_span_processor(SimpleSpanProcessor(SPANS))  # export at once, for tests


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    shutil.copytree(versioning.release_dir(), tmp_path / "rel")
    monkeypatch.setenv("RELEASE_DIR", str(tmp_path / "rel"))
    monkeypatch.setenv("LEDGER", str(tmp_path / "ledger.db"))
    versioning.set_aliases({"stable": "r1", "previous": "r1", "canary": None, "canary_percent": 0,
                            "shadow": None, "kill_switch": False})
    SPANS.clear()


def ask(client, q="How often are passwords rotated?", user="u1"):
    return client.post("/ask", json={"question": q, "tenant": "hr"}, headers={"X-User-Id": user})


@pytest.mark.parametrize("raw,label", [
    ("mail a.b@corp.co.in", "<EMAIL>"), ("call +91 98765 43210", "<PHONE>"),
    ("PAN ABCDE1234F", "<PAN>"), ("card 4111 1111 1111 1111 ok", "<CARD>"),
    ("uid 1234 5678 9012", "<AADHAAR>"), ("key sk-abcdefghijklmnop1234", "<API_KEY>")])
def test_pii_masked(raw, label):
    assert label in redact(raw)


def test_pii_leaves_ordinary_numbers_and_misses_names():
    text = "On 2026-12-26 the limit was 7000 rupees for 24 days"
    assert redact(text) == text
    assert redact("Ravi Kumar, 12 MG Road") == "Ravi Kumar, 12 MG Road"  # known gap


def test_edited_prompt_is_detected(monkeypatch):
    monkeypatch.setattr(versioning, "load_prompt", lambda n, v: "edited in place")
    with pytest.raises(versioning.ReleaseError, match="edited after release"):
        versioning.load_release("r1")
    assert TestClient(main.app).get("/readyz").status_code == 503


def test_canary_is_sticky_and_near_its_share():
    a = {"stable": "r1", "canary": "r2", "canary_percent": 10}
    routes = [versioning.route(f"user{i}", a, "s")[0] for i in range(5000)]
    assert 0.08 < routes.count("canary") / 5000 < 0.12
    assert {versioning.route("user7", a, "s") for _ in range(20)} == {versioning.route("user7", a, "s")}


def test_promote_then_rollback():
    release.main(["canary", "r2", "5"])
    release.main(["promote"])
    assert versioning.aliases()["stable"] == "r2"
    release.main(["rollback"])
    assert versioning.aliases()["stable"] == "r1"
    with pytest.raises(SystemExit):  # a second rollback must not restore the bad release
        release.main(["rollback"])
    assert versioning.aliases()["stable"] == "r1"


def test_kill_switch_stops_model_calls():
    release.main(["kill", "on"])
    assert ask(TestClient(main.app)).json()["outcome"] == "killswitch"
    assert ledger.rows("SELECT * FROM requests") == []


def test_answer_feedback_and_review_case():
    client = TestClient(main.app)
    body = ask(client, "What is the parking policy? I am x@y.com").json()
    assert body["outcome"] == "refused"
    assert client.post("/feedback", json={"request_id": body["request_id"], "rating": -1}).status_code == 200
    assert client.post("/feedback", json={"request_id": "nope", "rating": 1}).status_code == 404
    case = feedback_to_cases.candidates()[0]
    assert case["status"] == "needs_review" and "x@y.com" not in json.dumps(case)
    assert "app_requests_total" in client.get("/metrics").text


def test_provider_error_returns_fallback_and_marks_span(monkeypatch):
    def fail(*args):
        raise llm.ProviderError("Timeout")
    monkeypatch.setattr(llm, "fake", fail)
    r = ask(TestClient(main.app))
    assert r.status_code == 503 and pipeline.FALLBACK in r.text
    chat = [s for s in SPANS.get_finished_spans() if s.name.startswith("chat")][0]
    assert chat.attributes["error.type"] == "Timeout"


@pytest.mark.parametrize("mode,expected", [("NO_CONTENT", False), ("SPAN_ONLY", True)])
def test_content_capture_is_opt_in_and_masked(monkeypatch, mode, expected):
    monkeypatch.setenv("OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT", mode)
    ask(TestClient(main.app), "How often are passwords rotated? I am x@y.com")
    spans = SPANS.get_finished_spans()
    chat = [s for s in spans if s.name.startswith("chat")][0]
    assert ("gen_ai.input.messages" in chat.attributes) is expected
    assert all("x@y.com" not in str(dict(s.attributes)) for s in spans)


def test_log_lines_stay_valid_json_and_keep_ids():
    record = logging.LogRecord("app", logging.INFO, "f", 1, "request_done", None, None)
    record.fields = {"request_id": "0-123456789012", "note": "line one\nasha@example.com"}
    out = json.loads(JsonFormatter().format(record))
    assert out["note"] == "line one\n<EMAIL>" and out["request_id"] == "0-123456789012"


def test_release_decides_provider_and_model(monkeypatch):
    seen = []
    monkeypatch.setattr(llm, "openai_compatible",
                        lambda *a: seen.append(a[-1]) or llm.Result("I do not know.", 1, 1, a[-1]))
    release.main(["build", "r9", "--provider", "openai", "--model", "some-model"])
    pipeline.run("How often are passwords rotated?", "u1", "hr", "r9")
    assert seen == ["some-model"]


def rows(n, errors=0, ms=100.0):
    return [{"outcome": "error" if i < errors else "answered", "latency_ms": ms, "cost_usd": 0.001}
            for i in range(n)]


@pytest.mark.parametrize("canary,verdict", [
    (rows(200, errors=1), "promote"), (rows(200, errors=30), "rollback"),
    (rows(40), "wait"), (rows(200, ms=900), "rollback")])
def test_canary_decisions(canary, verdict):
    assert canary_check.decide(rows(2000, errors=10), canary)[0] == verdict


def test_drift_detects_a_new_topic_but_length_psi_does_not():
    ref = drift.sample(500, 0.0, 1)
    same, new = drift.sample(500, 0.0, 2), drift.sample(500, 0.4, 3)
    assert drift.domain_auc(ref, same) < 0.6 < drift.domain_auc(ref, new)
    assert drift.psi([len(t.split()) for t in ref], [len(t.split()) for t in new]) < 0.1
