"""Counterfactual publication of corrupted copies of recorded claims."""

import json
from pathlib import Path

from tracelens.agent import Task
from tracelens.verify import verify


def run(root):
    counts = {"supported": 0, "retained": 0, "corrupted": 0, "leaked": 0}
    for path in sorted(root.glob("candidate-dev-*.json")):
        data = json.loads(path.read_bytes())
        report = data["report"]
        task = Task.model_validate(report["task"])
        facts = report["facts"]
        if not facts:
            continue

        def check(proposals):
            return verify(proposals, task, data["trace"], "same")

        counts["supported"] += len(facts)
        counts["retained"] += len(check(facts))
        for altered in (
            {k: v.replace("[E", "[E999") for k, v in facts.items()},
            {k: v + " Therefore the prompt caused it." for k, v in facts.items()},
        ):
            counts["corrupted"] += len(altered)
            counts["leaked"] += len(check(altered))
    if not counts["supported"]:
        raise ValueError("Run candidate first")
    return counts


if __name__ == "__main__":
    print(run(Path("reports/bench")))
