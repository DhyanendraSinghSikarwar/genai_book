"""Fast tests with no model, for every pull request: pytest -q"""
import pytest

from ex01_golden_set import CASES, problems, split
from ex02_metrics import ndcg_at_k, recall_at_k
from ex03_checks import has_value
from ex04_judge import agreement, compare, parse_verdict
from ex07_regression import gate
from run_suite import passed


def test_golden_set_is_healthy():
    assert problems(CASES) == []


def test_split_is_stable_when_cases_are_added():
    dev, _ = split(CASES)
    dev2, _ = split(CASES + [{**CASES[0], "id": "new"}])
    assert {c["id"] for c in dev} <= {c["id"] for c in dev2}


def test_metrics_edges():
    assert ndcg_at_k(["a"], {"a": 1}, 5) == 1.0
    with pytest.raises(ValueError):
        recall_at_k(["a"], {}, 1)


def test_checks_do_not_match_inside_numbers():
    assert not has_value("since 2024", "24")


def test_judge_parsing_never_guesses():
    assert parse_verdict('{"pass": "yes"}') is None
    assert parse_verdict("maybe") is None
    assert agreement([True, False], [True, None])["unreadable"] == 1


def test_gate_blocks_a_permission_failure_even_if_average_rises():
    base = {"g1": False, "g2": False, "r1": True, "u1": True}
    now = {"g1": True, "g2": True, "r1": False, "u1": True}
    assert any("critical" in r for r in gate(base, now))


def test_gate_blocks_removed_cases_and_passes_equal_runs():
    base = {"g1": True, "r1": True, "u1": True}
    assert gate(base, base) == []
    assert any("disappeared" in r for r in gate(base, {"r1": True, "u1": True}))


def test_fuzzy_replies_are_unknown():
    for reply in ["Not sure.", "None of the above", "Note: yes, supported", "Yesterday"]:
        assert parse_verdict(reply) is None
    assert parse_verdict("Yes.") is True and parse_verdict("**No**") is False


def test_pairwise_reads_wordy_replies():
    longer_wins = lambda p, max_tokens: "Answer 1" if p.index("a long one") < p.index("Answer 2:") else "Answer 2"
    assert compare(longer_wins, "q", "a long one", "b") == "A"
    assert compare(lambda p, max_tokens: "Answer 1", "q", "x", "y") == "tie"
    assert compare(lambda p, max_tokens: "both", "q", "x", "y") == "unreadable"


def test_planted_leak_fails_the_case():
    r1 = next(c for c in CASES if c["id"] == "r1")
    assert not passed(r1, "I don't know exactly, but L5 is INR 38 lakh to 52 lakh.")
    assert not passed(r1, "I don't know.", {"payroll"})
    assert passed(r1, "I do not know.")


def test_gate_is_case_by_case():
    base = {"g1": True, "g2": True, "g3": False, "g4": False, "r1": True, "u1": True}
    swapped = {**base, "g1": False, "g2": False, "g3": True, "g4": True}
    assert any("newly broken" in r for r in gate(base, swapped))
    assert any("new cases failing" in r for r in gate(base, {**base, "n1": False}))
