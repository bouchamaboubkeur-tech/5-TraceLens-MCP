"""Secondary planning stress check. No fixture execution or tuning on these questions."""

import asyncio
import json
import sys
from pathlib import Path

from tracelens.agent import qwen
from tracelens.lab.investigate import choose

PROBES = [
    ("Which behavior survived the upgrade in a broken state?", ["persistent"]),
    ("Show me the case that went from red to green.", ["fixed"]),
    ("Did we leave any requirements unchecked?", ["coverage"]),
    ("Where did the second build take longer to answer?", ["latency"]),
    ("What worked previously but no longer works?", ["regression"]),
    (
        "Is there a working version of the same request expressed differently?",
        ["counterexample"],
    ),
    ("Compare neighboring messages in that conversation.", ["adjacent"]),
    ("Show what we gained and what we lost.", ["fixed", "regression"]),
    (
        "What was broken in both builds, and what stopped working just now?",
        ["persistent", "regression"],
    ),
    (
        "Which tests lacked a grade and where did we spend more time waiting?",
        ["coverage", "latency"],
    ),
    (
        "Did the alternate wording pass, and is every rule accounted for?",
        ["counterexample", "coverage"],
    ),
    (
        "Which cases recovered, and are any checks still outstanding?",
        ["fixed", "coverage"],
    ),
]


async def probe():
    overview = {
        "summary": {"price": {}, "stock": {}},
        "outcomes": {
            "stable": 4,
            "new_failure": 2,
            "persistent": 1,
            "fixed": 1,
            "error": 1,
        },
    }
    rows = []
    for question, required in PROBES:
        for name, model in [("rules", None), ("qwen", qwen)]:
            goals, planner = await choose(question, overview, model)
            rows.append(
                dict(
                    question=question,
                    expected=required,
                    goals=goals,
                    arm=name,
                    planner=planner,
                    exact=set(goals) == set(required),
                )
            )
    return rows


if __name__ == "__main__":
    rows = asyncio.run(probe())
    with Path(sys.argv[1]).open("x", encoding="utf8") as f:
        json.dump(rows, f, indent=2)
    for arm in ("rules", "qwen"):
        print(arm, sum(r["exact"] for r in rows if r["arm"] == arm))
