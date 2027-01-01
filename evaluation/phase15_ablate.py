"""Counterfactual replays of frozen suites and plans. No extra inference."""

import asyncio
import json
import re
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluation.phase15_audit import ROOT, audit, load
from evaluation.phase15_cases import application, project
from tracelens.lab.contract import Suite
from tracelens.lab.evidence import lookup, views
from tracelens.lab.investigate import fallback, investigate, verify_report
from tracelens.lab.planning import duplicate, normalized
from tracelens.lab.release import decide, follow
from tracelens.lab.runner import execute
from tracelens.lab.scoring import score


class Local:
    def __init__(self, data):
        self.data = data
        self.trace = []
        self.protocols = {}

    async def call(self, name, **args):
        role, tool = name.split("__")
        value = lookup(self.data[role], tool, **args)
        self.trace.append(
            dict(tool=name, args=args, value=value, id=f"E{len(self.trace) + 1}")
        )
        return value


def raw_goals(row):
    match = re.search(r"\(([^)]+)\) \+ scope correction", row["planner"])
    return match.group(1).split("+") if match else row["goals"]


async def measure(before, after, suites, actions, retest):
    counts = Counter(complete=0, correct=0, confirmations=0, attempts=0, mcp=0)
    for key, r in after.items():
        domain, profile, repeat = key
        p = project(domain)
        s = Suite.model_validate(load(ROOT / suites / f"{domain}.json")["suite"])
        calls = []
        transport = application(domain, profile, repeat, calls)
        run = execute(p, s, transport)
        # Equal fixed durations keep paired ablations independent of host timing noise.
        for row in run.observations:
            row.ms = 1 if row.target == "base" else 2
        grades = score(p, s, run)
        counts["correct"] += decide(p, s, run)["decision"] == r["expected"]
        data = views(p, s, run, grades)
        goals = {
            "original": before[key]["goals"],
            "raw": raw_goals(r),
            "corrected": r["goals"],
            "rules": fallback(r["question"]),
        }[actions]
        report = await investigate(
            Local(data),
            data,
            r["question"],
            None,
            recorded=(goals, "replay"),
            compact=False,
        )
        await verify_report(data, report)
        rows = data["runs"]["tools"]["compare_cases"]["all"]["pairs"]
        seen = {
            rows[a["args"]["key"]]["outcome"]
            for a in report["trace"]
            if a["tool"] == "runs__get_observation"
        }
        required = set(r["expected_goals"])
        needed = required & {"persistent", "fixed"}
        if r["expected"] == "HOLD":
            needed.add("new_failure")
        if "counterexample" in required:
            needed.add("stable")
        counts["complete"] += (
            not report["partial"] and required <= set(goals) and needed <= seen
        )
        counts["mcp"] += len(report["attempts"])
        if retest:
            with TemporaryDirectory() as tmp:
                follow(p, s, run, grades, Path(tmp), transport)
                path = Path(tmp) / "scores.json"
                if path.exists():
                    counts["confirmations"] += [
                        item["outcome"] for item in load(path)["changes"]
                    ] == ["stable", "new_failure"]
        counts["attempts"] += len(calls)
    return dict(counts)


async def ablations():
    before = audit("before")["rows"]
    after = audit("after")["rows"]
    output = {}
    for suite, actions, retest in [
        ("before", "original", False),
        ("after", "original", False),
        ("after", "raw", False),
        ("after", "corrected", False),
        ("after", "corrected", True),
        ("after", "rules", False),
    ]:
        output[f"{suite}/{actions}/retest={retest}"] = await measure(
            before, after, suite, actions, retest
        )
    # Same proposals evaluated with the old and new duplicate checks.
    rejected = [0, 0]
    for domain in {k[0] for k in after}:
        cases = Suite.model_validate(
            load(ROOT / "after" / f"{domain}.json")["suite"]
        ).cases
        for i, c in enumerate(cases):
            if c.origin:
                rejected[0] += any(
                    normalized(prev.turns) == normalized(c.turns) for prev in cases[:i]
                )
                rejected[1] += duplicate(c.turns, cases[:i])
    output["duplicates_rejected_old_new"] = rejected
    return output


if __name__ == "__main__":
    data = asyncio.run(ablations())
    print(json.dumps(data, indent=2))
    (ROOT / "ablations.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf8"
    )
