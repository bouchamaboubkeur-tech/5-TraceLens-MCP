import asyncio
import json
from collections import Counter

import pytest

from evaluation.bench import grade
from evaluation.replay import Replay
from evaluation.scenarios import cases
from tracelens.agent import Task, investigate


def test_split_integrity():
    dev = list(cases("dev"))
    blind = list(cases("blind"))
    for split in [dev, blind]:
        assert len(split) == 30
        assert set(Counter(c.family for c in split).values()) == {5}
    for attr in ("id", "question", "entity"):
        assert not {getattr(c, attr) for c in dev} & {getattr(c, attr) for c in blind}


@pytest.mark.parametrize("case", list(cases("dev")), ids=lambda c: c.id)
def test_development_oracle_reachable(case):
    """Scripted choices check labels and reachability, not model performance."""
    host = Replay(case.entity, case.turn, case.pattern, case.fault)

    async def choose(messages, options):
        if "finish" in options:
            choice = "check next divergence" if case.required == "both" else "finish"
        else:
            choice = {
                "time": "latency",
                "combo": "status and latency",
                "old": "persistent status",
                "fixed": "resolved status",
            }.get(case.required, "added status")
        assert choice in options
        return {"message": {"content": json.dumps({"choice": choice})}}

    report = asyncio.run(
        investigate(
            host,
            Task(base="v2", candidate="v3", question=case.question),
            choose,
            "adaptive",
        )
    )
    result = grade(case, report, host.trace)
    assert result["ok"], result


def test_grader_rejects_fabricated_measurement():
    case = next(cases("dev"))
    host = Replay(case.entity, case.turn, case.pattern, case.fault)
    report = asyncio.run(investigate(host, Task(base="v2", candidate="v3")))
    report.facts["claim:v3:cedar0:2"] = "fabrication"
    assert not grade(case, report, host.trace)["ok"]


def test_candidate_checks_adjacent_turns_before_stopping():
    case = list(cases("dev"))[1]
    host = Replay(case.entity, case.turn, case.pattern, case.fault)

    async def choose(messages, options):
        return {"message": {"content": json.dumps({"choice": "status and latency"})}}

    report = asyncio.run(
        investigate(
            host,
            Task(base="v2", candidate="v3", question=case.question),
            choose,
            "candidate",
        )
    )
    assert report.attempts == 7
    assert any(k.startswith("repeated:") for k in report.facts)
    assert grade(case, report, host.trace)["ok"]


def test_candidate_repairs_once_then_stops():
    case = next(cases("dev"))
    host = Replay(case.entity, case.turn, case.pattern, case.fault)
    replies = iter(["invalid", "added status"])

    async def choose(messages, options):
        return {"message": {"content": json.dumps({"choice": next(replies)})}}

    report = asyncio.run(
        investigate(
            host,
            Task(base="v2", candidate="v3", question=case.question),
            choose,
            "candidate",
        )
    )
    assert not report.partial and report.errors == ["rejected model choice"]
    assert grade(case, report, host.trace)["ok"]
