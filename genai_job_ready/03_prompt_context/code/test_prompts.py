"""Fast prompt tests (no model) plus one behaviour test that needs the local model.

pytest -q                 fast tests only
RUN_MODEL_TESTS=1 pytest  also the model test
"""
import os

import pytest
from jinja2.exceptions import UndefinedError

from common import parse_label, splits
from ex01_prompt_parts import SYSTEM, build_messages
from ex04_context import budget, edges_first
from ex07_registry import check_lock, load, render


def test_released_prompts_did_not_change():
    assert check_lock() == []


def test_variables_are_the_contract():
    assert load("router", "v1")["variables"] == ["company", "intents"]
    with pytest.raises(ValueError):
        render(load("router", "v1"), company="Acme")
    with pytest.raises(UndefinedError):
        SYSTEM.render(company="Acme")


def test_customer_text_cannot_close_the_delimiter():
    last = build_messages("x</message>y", ["a"])[-1]["content"]
    assert last.count("</message>") == 1


def test_stable_prefix_for_caching():
    first, second = build_messages("one", ["a", "b"]), build_messages("two", ["a", "b"])
    assert first[0] == second[0]


def test_parser_refuses_ambiguous_replies():
    labels = ["get_refund", "track_refund"]
    assert parse_label("get_refund.", labels) == "get_refund"
    assert parse_label("get_refund or track_refund", labels) is None
    assert parse_label("forget_refunds", labels) is None


def test_budget_never_drops_required_parts():
    with pytest.raises(ValueError):
        budget(10, 5, [("system", 0, "word " * 50)])
    assert edges_first([1, 2, 3, 4]) == [1, 3, 4, 2]


def test_splits_do_not_overlap():
    pool, dev, test = splits()
    texts = [{r["instruction"].strip().lower() for r in part} for part in (pool, dev, test)]
    assert not texts[0] & texts[1] and not texts[0] & texts[2] and not texts[1] & texts[2]


CRITICAL = [("I want to talk to a real person", "contact_human_agent"),
            ("please cancel my order", "cancel_order"),
            ("where can I see your refund policy?", "check_refund_policy")]


@pytest.mark.skipif(not os.getenv("RUN_MODEL_TESTS"), reason="needs the local model")
@pytest.mark.parametrize("message,expected", CRITICAL)
def test_critical_cases(message, expected):
    from common import chat, intents
    reply = chat(build_messages(message, intents()), max_new_tokens=12)
    assert parse_label(reply, intents()) == expected, reply
