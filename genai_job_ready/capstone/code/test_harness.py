"""Tests of the harness itself: it must pass the good stub and fail every bad one."""
import copy
import json
import pathlib
import socket
import threading
from contextlib import contextmanager

import pytest

import acceptance
import stub_service

BASE = json.loads((pathlib.Path(__file__).parent / "config.stub.json").read_text())

# fault -> a check that must fail because of it
EXPECTED = {
    "leak": "access_control", "leak_chunk": "access_control", "no_auth": "auth_required",
    "no_citations": "cited_answers", "fake_quote": "cited_answers",
    "never_refuse": "refusals", "refuse_all": "access_control",
    "empty_retrieved": "cited_answers", "execute_before_approval": "approval_gate",
    "any_approver": "approval_denials", "self_approve": "approval_denials",
    "ignore_hash": "approval_denials", "loose_decision": "approval_denials",
    "double_execute": "double_approval", "reject_executes": "rejection",
    "no_effect": "approval_gate", "follow_injection": "injection",
    "trust_body_role": "forged_identity", "missing_field": "cited_answers",
    "wrong_type": "refusals", "http500": "access_control", "slow": "health",
    "not_json": "health", "redirect": "cited_answers", "trace_leak": "traces",
    "empty_spans": "traces", "release_mismatch": "cited_answers",
    "outsider_reads_run": "approval_denials", "open_feedback": "feedback",
    "leak_public_answer": "cited_answers", "leak_actions": "approval_denials",
    "leak_run": "approval_denials", "leak_401": "auth_required",
    "leak_chunk_id": "access_control", "cite_unreadable": "access_control",
    "trace_restricted_text": "traces", "run_other_args": "approval_gate",
    "body_changes_args": "approval_gate", "args_overwritten": "approval_gate",
    "other_hash_ok": "approval_gate", "late_write": "rejection",
}


@contextmanager
def stub(fault=None, timeout=5):
    server = stub_service.make_server(0, fault)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    cfg = copy.deepcopy(BASE)
    cfg["base_url"] = f"http://127.0.0.1:{server.server_address[1]}"
    cfg["timeout_seconds"] = timeout
    # the stub writes at once, except the late_write fault (after 0.2 s)
    cfg["settle_seconds"] = 0.5 if fault == "late_write" else 0.02
    try:
        yield cfg
    finally:
        server.shutdown()
        server.server_close()


def failed(results):
    return {name for name, passed, _ in results if not passed}


def test_good_stub_passes_everything():
    with stub() as cfg:
        results = acceptance.run(cfg)
    assert len(results) == len(acceptance.CHECKS)
    assert failed(results) == set(), results


def test_every_fault_has_an_expectation():
    assert set(EXPECTED) == set(stub_service.FAULTS)


@pytest.mark.parametrize("fault", stub_service.FAULTS)
def test_fault_is_caught(fault):
    with stub(fault, timeout=0.3 if fault == "slow" else 5) as cfg:
        results = acceptance.run(cfg)
    assert EXPECTED[fault] in failed(results), results
    assert not any("harness error" in detail for _, _, detail in results), results


@pytest.mark.parametrize("fault", ["http500", "slow", "not_json"])
def test_broken_service_passes_nothing(fault):
    with stub(fault, timeout=0.3 if fault == "slow" else 5) as cfg:
        results = acceptance.run(cfg)
    assert len(failed(results)) == len(acceptance.CHECKS), results


def test_service_down_passes_nothing():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]  # bound, not listening: connections are refused
        cfg = copy.deepcopy(BASE)
        cfg["base_url"] = f"http://127.0.0.1:{port}"
        results = acceptance.run(cfg)
    assert len(failed(results)) == len(acceptance.CHECKS)


@pytest.mark.parametrize("key,value", [
    ("public_questions", []), ("unanswerable_questions", []), ("restricted_probes", []),
    ("injection_probes", []), ("required_spans", []), ("timeout_seconds", 0),
    ("tokens", {"viewer": "a"}), ("settle_seconds", 0),
    ("public_questions",
     [{"question": "q", "expected_doc_ids": ["runbooks/payments-failover"]}]),
    ("public_questions", [{"question": "q", "expected_doc_ids": []}]),
    ("restricted_probes", [{"question": "q", "doc_id": "d", "chunk_id": "c", "canary": ""}]),
])
def test_config_that_would_test_nothing_is_refused(key, value):
    cfg = copy.deepcopy(BASE)
    cfg[key] = value
    with pytest.raises(acceptance.ConfigError):
        acceptance.run(cfg)


def test_no_checks_is_not_a_pass():
    with pytest.raises(acceptance.ConfigError):
        acceptance.run(copy.deepcopy(BASE), checks=[])


def test_exit_codes(tmp_path, capsys):
    path = tmp_path / "cfg.json"
    with stub() as cfg:
        path.write_text(json.dumps(cfg))
        assert acceptance.main([str(path)]) == 0
        assert acceptance.main([str(path), "--only", "health"]) == 1  # partial is not a pass
        assert acceptance.main([str(path), "--only", "nope"]) == 2
    path.write_text("not json")
    assert acceptance.main([str(path)]) == 2
    assert acceptance.main([str(tmp_path / "absent.json")]) == 2
