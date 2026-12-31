import asyncio
import json
from collections import Counter

import pytest

from evaluation.fresh import FRESH, Inventory
from evaluation.phase75 import pairs, trial
from evaluation.phase75_capacity import reachable
from evaluation.scenarios import cases
from tracelens.agent import Task, investigate
from tracelens.planner import menus


def test_freshness_and_balance():
    old = {c.question for s in ("dev", "blind") for c in cases(s)}
    assert len({c.question for c in FRESH} - old) == 24
    assert len({c.id for c in FRESH}) == 24
    assert Counter(a for _, a in list(pairs())[::2]) == {"before": 12, "after": 12}


def test_menus_exclude_unavailable_requests():
    assert set(menus({})) == {"timing"}
    assert "new+next" not in menus({"added status": [("v3", "a", 1), ("v3", "b", 2)]})
    assert "new+next" not in menus({"added status": [("v3", "a", 1), ("v3", "a", 3)]})
    assert "new+next" in menus({"added status": [("v3", "a", 1), ("v3", "a", 2)]})


@pytest.mark.parametrize("case", FRESH, ids=lambda c: c.id)
def test_all_exact_plans_are_reachable(case):
    result = asyncio.run(reachable(case, "after"))
    assert case.required in result["exact"]


def answer(choice):
    async def model(messages, options):
        return {
            "message": {"content": json.dumps({"choice": choice})},
            "model": "scripted",
            "prompt_eval_count": 0,
            "eval_count": 0,
        }

    return model


def test_extra_information_does_not_count_as_exact():
    row, report, _ = asyncio.run(trial(FRESH[0], "after", answer("fixed+timing")))
    assert row["ok"] and not row["exact"] and row["extra"] == ["timing"]
    assert report.model_steps[0]["completed"] == ["fixed", "timing"]


def test_no_fabricated_targets():
    host = Inventory(0)
    report = asyncio.run(
        investigate(
            host, Task(base="v2", candidate="v3"), answer("new+next"), "semantic"
        )
    )
    assert report.partial and report.attempts == 3 and not report.analysis
    assert len(report.model_steps) == 2


def test_second_probe_failure_keeps_first_measurement():
    host = Inventory(0)
    host.fault = "slow_down"
    report = asyncio.run(
        investigate(
            host, Task(base="v2", candidate="v3"), answer("fixed+timing"), "semantic"
        )
    )
    assert report.partial and report.attempts == 7
    assert report.model_steps[-1]["completed"] == ["fixed"]
    assert "claim:v2:linen:2" in report.facts
    assert not any(key.startswith("time:") for key in report.facts)


def test_two_goals_survive_a_transient_error():
    host = Inventory(1)
    report = asyncio.run(
        investigate(
            host, Task(base="v2", candidate="v3"), answer("new+fixed"), "semantic"
        )
    )
    assert report.attempts == 8 and not report.partial
    assert report.model_steps[-1]["completed"] == ["new", "fixed"]


def test_default_compound_route():
    host = Inventory(0)
    report = asyncio.run(
        investigate(
            host,
            Task(base="v2", candidate="v3", question="Compare the fix and the wait."),
            answer("fixed+timing"),
        )
    )
    assert report.model_steps[-1]["completed"] == ["fixed", "timing"]
    assert report.attempts == 7 and "time:contrast" in report.facts
    assert "claim:v2:linen:2" in report.facts


def test_audit_rejects_changed_retry_input(tmp_path):
    from evaluation.phase75_audit import read

    root = tmp_path / "groq"
    root.mkdir()
    original = {
        "id": "direction-1",
        "arm": "before",
        "usage": [{"input_id": "one"}],
        "choices": [None],
        "ok": False,
    }
    retry = {**original, "usage": [{"input_id": "two", "model": "openai/gpt-oss-120b"}]}
    (root / "rows.jsonl").write_text(json.dumps(original) + "\n" + json.dumps(retry))
    with pytest.raises(ValueError, match="Retry changed"):
        read(tmp_path, "groq")
