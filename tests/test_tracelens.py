import asyncio
import json
from pathlib import Path

import jsonschema
import pytest

from tracelens.agent import Task, investigate
from tracelens.host import connect
from tracelens.runs import compare_runs, inspect_turn, list_changes
from tracelens.specs import expected_state

ROOT = Path(__file__).resolve().parents[1]
TASKS = json.loads((ROOT / "evaluation/tasks.json").read_bytes())


def test_status_regression():
    data = compare_runs("v2", "v3", "replay")
    assert data["status_delta_pp"] == -16.67
    for run in ("base", "candidate"):
        assert data[run]["entity_f1"] == data[run]["relationship_f1"] == 1
    assert list_changes("v2", "v3", "replay")["added"] == [
        ("nova", 5, "active claims"),
        ("nova", 6, "active claims"),
    ]


def test_distinct_modes():
    assert ("burst", 4, "InferenceError") in list_changes("v2", "v3", "burst")[
        "resolved"
    ]
    assert inspect_turn("v2", "burst", 4)["timing"] is None
    assert compare_runs("v2", "v3", "isolated")["base"]["relationship_f1"] is None


def test_corrected_budget():
    before = expected_state("nova", 4)["expected"][-1]
    after = expected_state("nova", 6)["expected"][-1]
    assert before["claim"][0][2] == 250
    assert after == {
        "claim": [["nova", "budget", 350, "EUR"], "constraint", "active"],
        "source_turn": 5,
    }


@pytest.mark.parametrize("turn", [0, -1, 7])
def test_bad_turn(turn):
    with pytest.raises(ValueError):
        expected_state("atlas", turn)


def test_live_mcp_without_inference():
    async def exercise():
        async with connect() as host:
            assert len(host.catalog) == 7
            assert set(host.protocols) == {"runs", "specs"}
            with pytest.raises(jsonschema.ValidationError):
                await host.call(
                    "runs__inspect_turn", run="../other", case="nova", turn=5
                )
            for row in TASKS:
                host.trace.clear()
                report = await investigate(host, Task.model_validate(row))
                assert report.decision == row["decision"]
                if "added" in row:
                    assert [
                        f"{c}:{n}" for c, n, _ in host.trace[2]["value"]["added"]
                    ] == row["added"]
                if row["decision"] == "hold":
                    assert "350 EUR (fact, active)" in report.facts["claim:v3:nova:6"]
                    assert (
                        "350 EUR (constraint, active)"
                        in report.facts["claim:v3:nova:6"]
                    )
            for intent in ("added status", "latency"):
                host.trace.clear()

                async def model(messages, options):
                    choice = next(
                        (k for k in options if k.startswith(intent)), "finish"
                    )
                    return {
                        "message": {
                            "content": json.dumps({"choice": choice})
                            if options
                            else "done"
                        }
                    }

                report = await investigate(
                    host, Task(base="v2", candidate="v3", question=intent), model
                )
                assert (
                    report.calls <= 8
                    and report.analysis
                    and "done" not in report.analysis
                )
                assert host.trace[3]["tool"] == (
                    "runs__slowest_turn"
                    if intent == "latency"
                    else "runs__inspect_turn"
                )
            # Loss of a discovered capability must not erase the release blocker.
            host.catalog.pop("specs__expected_state")
            partial = await investigate(host, Task(base="v2", candidate="v3"))
            assert partial.partial and partial.decision == "hold"
            assert not partial.analysis and "added" in partial.facts

    asyncio.run(exercise())


def test_substitute_runs_server():
    async def exercise():
        async with connect({"runs": "fixture_runs"}) as host:
            assert "runs__unapproved" not in host.catalog
            report = await investigate(host, Task(base="v2", candidate="v3"))
            assert report.decision == "pass"

    asyncio.run(exercise())


def test_turn_continuity_differs_from_cross_run_persistence():
    from tracelens.agent import evidence_plan

    actions = {"added status": [], "persistent status": []}
    assert (
        evidence_plan(
            "persistent status",
            actions,
            "Did the new mismatch continue on the next turn?",
        )
        == "added status"
    )
    assert (
        evidence_plan(
            "persistent status", actions, "What persisted across both releases?"
        )
        == "persistent status"
    )
