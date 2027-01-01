"""Offline gates for the local-only development benchmark."""

import asyncio
import json
from hashlib import sha256

import pytest

from evaluation.phase15_ablate import ablations
from evaluation.phase15_audit import ROOT, audit, load, results
from evaluation.phase15_cases import DOMAINS, project
from evaluation.phase15_grades import grades
from evaluation.reserve16 import reserve
from tracelens.lab.investigate import reconcile
from tracelens.lab.planning import duplicate, schedule


@pytest.mark.parametrize("domain", list(DOMAINS))
def test_priority_and_diversity(domain):
    p = project(domain)
    choices = schedule(p)
    assert [c.id for c in choices[:2]] == ["sample4", "sample3"]
    assert sorted(c.id for c in choices) == sorted(c.id for c in p.cases)
    p.cases.pop(2)
    assert schedule(p)[0].id == p.rules[1].id


def test_duplicate_filter_preserves_number_order():
    c = project("shop").cases[0]
    c.turns[0].prompt = "From 10 to 30 dollars"
    proposal = c.turns[0].model_copy(update={"prompt": "Dollars from 10 to 30"})
    assert duplicate([proposal], [c])
    proposal.prompt = "From 30 to 10 dollars"
    assert not duplicate([proposal], [c])


@pytest.mark.parametrize(
    "question,proposal,wanted",
    [
        ("Which regression was fixed?", "fixed+regression", {"fixed", "regression"}),
        (
            "Which new failure also affected latency?",
            "latency",
            {"latency", "regression"},
        ),
        (
            "What did both versions fail and what broke only in the candidate?",
            "persistent",
            {"persistent", "regression"},
        ),
        ("How did request duration change?", "latency", {"latency"}),
        (
            "Compare consecutive turns and response timing",
            "adjacent",
            {"adjacent", "latency"},
        ),
        (
            "Show a passing counterexample for this regression",
            "counterexample",
            {"counterexample"},
        ),
    ],
)
def test_scope(question, proposal, wanted):
    assert set(reconcile(question, proposal)) == wanted


def test_independent_grades_and_report():
    expected = load(ROOT / "summary.json")
    assert results() == expected
    assert (
        list(grades())
        == load(ROOT / "before" / "grades.json")
        == load(ROOT / "after" / "grades.json")
    )
    assert (
        expected["after"]["false_pass"] == 0 and expected["after"]["false_alarm"] == 0
    )
    assert expected["after"]["defects"] == 15
    for domain in DOMAINS:
        trials = audit("after")["rows"]
        assert [trials[domain, "unstable", i]["decision"] for i in range(3)] == [
            "HOLD",
            "PASS",
            "HOLD",
        ]
        assert trials[domain, "wording", 0]["retest"]


def test_ablations():
    assert asyncio.run(ablations()) == load(ROOT / "ablations.json")


def test_reservation_identity():
    data = reserve()
    assert (
        sha256(data).hexdigest()
        == "34c6b3173373c4a25fbca40d9684c766aba24a2839b4e287d630385d10bb794c"
    )
    assert len({item["id"] for item in json.loads(data)}) == 30
