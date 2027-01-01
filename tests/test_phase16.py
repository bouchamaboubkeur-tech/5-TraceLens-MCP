"""Offline gates for the reserved Phase 16 comparison."""

import asyncio
import json
from collections import Counter
from copy import deepcopy

import pytest

from evaluation.phase16 import Provider
from evaluation.phase16_audit import audit, check, matrix, wilson
from evaluation.phase16_cases import DECISION, OUT, OUTCOME, cases, fixture


def test_reserved_balance():
    items = list(cases())
    assert Counter(i["domain"] for i in items) == {
        "archive": 10,
        "receipts": 10,
        "inventory": 10,
    }
    assert len(set(i["question"] for i in items)) == 30
    assert Counter(len(i["goals"]) for i in items) == {1: 15, 2: 15}
    assert Counter(DECISION[OUTCOME[i["condition"]]] for i in items) == {
        "pass": 12,
        "hold": 12,
        "insufficient evidence": 6,
    }
    assert wilson(30, 30) == [88.6, 100.0]


@pytest.mark.parametrize("arm", ["before", "after"])
def test_modified_trace_rejected(arm):
    row = json.loads((OUT / arm / "qwen.jsonl").read_text().splitlines()[0])
    item = next(i for i in cases() if i["id"] == row["id"])
    data = fixture(item)
    for key in ["trace", "grade", "verdict"]:
        altered = deepcopy(row)
        if key == "trace":
            altered["report"]["trace"][0]["value"]["run"] = "changed"
        if key == "grade":
            altered["change"]["candidate"]["status"] = "invented"
        if key == "verdict":
            altered["decision"] = "RELEASE"
        with pytest.raises((AssertionError, ValueError)):
            asyncio.run(check(item, altered, *data))


def test_groq_rejects_non_reserved_packet(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("Unexpected network attempt")

    monkeypatch.setattr("httpx.AsyncClient", blocked)
    item = next(cases())
    provider = Provider("groq", "unused", item)
    messages = [
        {"role": "system", "content": "test"},
        {"role": "user", "content": json.dumps({"question": "unrelated"})},
    ]
    with pytest.raises(ValueError):
        asyncio.run(provider.groq(messages, ["coverage"]))


def test_all_recordings_verified_without_network(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("Network is forbidden in replay")

    monkeypatch.setattr("httpx.AsyncClient", blocked)
    summary, rows = asyncio.run(audit())
    assert summary == json.loads((OUT / "summary.json").read_bytes())
    assert matrix(rows) == (OUT / "CASES.md").read_text(encoding="utf8")
    for group in summary["groups"].values():
        assert group["final"]["provider_ok"] == 30
        assert group["final"]["correct"] >= 27 and group["final"]["false_passes"] == 0
