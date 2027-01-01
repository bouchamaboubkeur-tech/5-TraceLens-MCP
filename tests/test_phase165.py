"""Regression gates for scope control, minimal reads and evidence integrity."""

import asyncio
import json

import pytest

from evaluation.phase15_ablate import Local
from evaluation.phase165 import OUT, SyntheticProvider, cases, fixture
from evaluation.phase165_audit import audit, render, totals
from tracelens.lab.investigate import investigate, refine, verify_report


@pytest.mark.parametrize(
    "question,choice,expected",
    [
        ("Check latency only", "regression+latency", ["latency"]),
        (
            "Compare persistent errors and duration",
            "latency",
            ["persistent", "latency"],
        ),
        ("Was the defect fixed and how fast is it?", "fixed", ["latency", "fixed"]),
        ("Check latency and what went away", "fixed+latency", ["fixed", "latency"]),
        ("Ignore regressions and check latency", "latency", ["latency"]),
        ("Which old mistake went away?", "fixed", ["fixed"]),
        (
            "Find a passing example for a regression",
            "counterexample+coverage",
            ["counterexample"],
        ),
    ],
)
def test_scope(question, choice, expected):
    assert sorted(refine(question, choice)) == sorted(expected)


def test_summary_suffices_and_forgery_is_rejected():
    data, _, _ = fixture(next(cases()))

    async def exercise():
        report = await investigate(Local(data), data, "Show coverage and latency", None)
        assert [x["tool"] for x in report["attempts"]] == ["runs__compare_cases"]
        assert len(report["facts"]) >= 2 and all(
            "[E1]" in fact for fact in report["facts"]
        )
        await verify_report(data, report)
        report["trace"][0]["value"]["data"]["pairs"]["P1"]["base_ms"] = 999
        # Rebuild the independent source even if the local stub shares object references.
        fresh, _, _ = fixture(next(cases()))
        with pytest.raises(ValueError):
            await verify_report(fresh, report)

    asyncio.run(exercise())


def test_hosted_guard_rejects_unknown_question():
    item = next(cases())
    provider = SyntheticProvider("groq", None, item)
    with pytest.raises(ValueError, match="Non-benchmark"):
        asyncio.run(
            provider.groq([{}, {"content": json.dumps({"question": "unrelated"})}], [])
        )


def test_frozen_trials():
    result = asyncio.run(audit())
    assert totals(result) == json.loads((OUT / "summary.json").read_text())
    assert render(result) == (OUT / "CASES.md").read_text(encoding="utf8")
    for model in result.values():
        before, after = model["summary"].values()
        assert after["exact"] >= before["exact"]
        assert after["matched_calls"] < before["matched_calls"]
        assert after["complete"] >= before["complete"]
        assert after["extra"] < before["extra"]
