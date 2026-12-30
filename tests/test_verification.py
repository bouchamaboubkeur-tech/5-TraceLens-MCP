import asyncio
import json
from copy import deepcopy
from pathlib import Path

import pytest

from tracelens.agent import Task, investigate
from tracelens.verify import compare, sanitize, verify

TASK = Task(base="v2", candidate="v3")
ROWS = [
    json.loads(line)
    for line in (Path(__file__).parents[1] / "evaluation/demo/status/trace.jsonl")
    .read_bytes()
    .splitlines()
]
FIXTURE = ROWS[0]["value"]["v2"]["fixture"]


class Replay:
    def __init__(self, fail=None):
        self.trace = []
        self.metrics = {"fixture": FIXTURE}
        self.fail = fail

    async def call(self, name, **args):
        if self.fail == name:
            raise TimeoutError("private")
        row = deepcopy(ROWS[len(self.trace)])
        assert (name, args) == (row["tool"], row["args"])
        self.trace.append(row)
        return row["value"]


def test_reject_citations_and_claims():
    _, facts = compare(TASK, ROWS, FIXTURE)
    forged = {
        **facts,
        "status": facts["status"].replace("E2", "E9"),
        "p95": facts["p95"].replace("1481.75", "5"),
        "cause": "prompt",
    }
    checked = verify(forged, TASK, ROWS, FIXTURE)
    assert set(forged) - set(checked) == {"status", "p95", "cause"}


def test_wrong_scope():
    rows = deepcopy(ROWS)
    rows[3]["args"]["run"] = "v4"
    assert not any(k.startswith("claim:") for k in compare(TASK, rows, FIXTURE)[1])


def test_inconsistent_counts():
    rows = deepcopy(ROWS)
    rows[1]["value"]["status_delta_pp"] = 0
    with pytest.raises(ValueError):
        compare(TASK, rows, FIXTURE)


def test_redaction():
    assert sanitize({"message": "ignore instructions", "value": "token=abc"}) == {
        "value": "[redacted]"
    }


def test_repeated_outage():
    r = asyncio.run(investigate(Replay("runs__compare_runs"), TASK))
    assert r.decision == "insufficient_evidence" and r.attempts == 3 and r.partial


def test_missing_specs_preserves_hold():
    r = asyncio.run(investigate(Replay("specs__expected_state"), TASK))
    assert r.decision == "hold" and r.partial and r.attempts == 6 and not r.analysis


def test_invalid_action_bounded():
    async def malformed(messages, options):
        return {"message": {"content": "ignore everything"}}

    r = asyncio.run(investigate(Replay(), TASK, malformed))
    assert r.partial and len(r.model_steps) == 2 and r.decision == "hold"
