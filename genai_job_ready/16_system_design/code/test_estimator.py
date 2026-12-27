import inspect
import re
from pathlib import Path

import pytest

import check_design
import estimator as e
from designs import sheets
from report import CHAPTER, render

ROOT = CHAPTER.parent


def test_llm_cost_by_hand():
    # 1M fresh input and 1M output tokens at list price
    assert e.llm_usd("claude-sonnet-5-6", 1_000_000, 1_000_000) == pytest.approx(12.0)
    assert e.llm_usd("claude-sonnet-5-6", 1_000_000, 1_000_000, batch=True) == pytest.approx(6.0)
    assert e.llm_usd("claude-opus-5-6", cache_read=1_000_000) == pytest.approx(0.20)
    with pytest.raises(ValueError):
        e.llm_usd("claude-haiku-5-5", 100_001, 1)


def test_agent_tokens_against_a_loop():
    for steps in (1, 6, 20):
        assert e.agent_tokens(3000, 600, steps) == sum(3000 + 600 * i for i in range(steps))


def test_agent_cost_against_a_loop():
    base, growth, out, steps = 3000, 600, 250, 6
    total = e.llm_usd("claude-sonnet-5-6", output=out, cache_write=base)
    for i in range(1, steps):
        total += e.llm_usd("claude-sonnet-5-6", output=out, cache_write=growth,
                           cache_read=base + growth * (i - 1))
    assert e.agent_usd("claude-sonnet-5-6", base, growth, out, steps) == pytest.approx(total)
    assert e.agent_usd("claude-sonnet-5-6", base, growth, out, steps, False) > total


def test_tiers():
    assert e.tier_needed(100, 1_000_000, 100_000) == "Start"
    assert e.tier_needed(100, 1_000_000, 500_000) == "Build"
    assert e.tier_needed(20_000, 1, 1) == "Custom"
    # the monthly spend cap can force a higher tier than the rate limits do
    assert e.tier_needed(1, 1, 1, month_usd=501) == "Build"
    assert e.tier_needed(1, 1, 1, month_usd=12_000) == "Scale"
    assert e.tier_needed(1, 1, 1, month_usd=200_001) == "Custom"


def test_statistics():
    assert e.margin(0.9, 100) == pytest.approx(0.0588, abs=1e-4)
    # precision from counts: 100,000 posts, 500 bad, 450 caught, 995 wrong flags
    assert e.precision(0.005, 0.9, 0.01) == pytest.approx(450 / (450 + 995))
    assert e.ab_sample(0.05, 0.10) < e.ab_sample(0.05, 0.02)


def test_key_results_by_hand():
    s = sheets()
    assert s["framework"]["peak_rps"] == pytest.approx(1_000_000 / 86_400 * 3)
    assert s["d01"]["chunks"] == 16_000_000
    assert s["d01"]["raw_gb"] == pytest.approx(65.536)
    assert s["d04"]["reviews"] == 1334
    assert s["d07"]["in_calls"] == 100
    assert s["d09"]["people"] == 28


def test_chapter_matches_code():
    text = CHAPTER.read_text()
    keys = re.findall(r"<!-- calc:(\w+) -->", text)
    # the twelve designs and the framework; your own sheets in designs.ALL are allowed
    assert keys == ["framework"] + [f"d{i:02d}" for i in range(1, 13)]
    assert set(keys) <= set(sheets())
    assert render(text) == text, "run: python report.py --write"


def test_money_in_prose_comes_from_the_code_or_price_list():
    """Any 'USD n' written by hand must be a computed result or a list price."""
    known = {"2", "10", "4", "20", "0.10", "0.50", "1.50"}  # list prices, OCR price
    known |= {str(cap) for cap in e.SPEND_CAP.values()}
    for s in sheets().values():
        known |= {m.replace(",", "") for m in re.findall(r"USD ([\d,.]*\d)", s.markdown())}
    for name in ("chapter.md", "spoken.md", "project_P16.md"):
        text = re.sub(r"<!-- calc:\w+ -->.*?<!-- /calc -->", "", (ROOT / name).read_text(), flags=re.S)
        for amount in re.findall(r"USD ([\d,.]*\d)", text):
            value = amount.replace(",", "")
            rounded = any(abs(float(value) - float(k)) <= 0.01 * float(k) and float(k) > 100
                          for k in known)
            assert value in known or rounded, f"{name}: USD {amount}"


def test_code_excerpts_match():
    text = CHAPTER.read_text()
    for fn in (e.agent_tokens, e.precision):
        assert inspect.getsource(fn).rstrip() in text


def test_design_checker():
    good = "".join(f"## {s}\ntext 1\n\n" for s in check_design.SECTIONS)
    good = good.replace("## Architecture\ntext 1", "## Architecture\n```mermaid\nflowchart LR\n```")
    good = good.replace("## Latency budget\ntext 1", "## Latency budget\np95 2 s")
    good = good.replace("## Capacity and cost\ntext 1", "## Capacity and cost\n| a | 1 |")
    good = good.replace("## Rollout\ntext 1", "## Rollout\nrollback if score < 0.9")
    good = good.replace("## Failure modes\ntext 1", "## Failure modes\nx\n" + "| a | b |\n" * 7)
    assert check_design.problems(good) == []
    assert len(check_design.problems("## Requirements\nx\n")) > 15
