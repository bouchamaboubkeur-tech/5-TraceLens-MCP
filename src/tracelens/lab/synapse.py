"""Adapt bundled replay measurements to the paired grade format."""

import json
from pathlib import Path

from .contract import Grade
from .scoring import pair, summarize


def synapse(base, candidate):
    if base == candidate or not {base, candidate} <= {"v2", "v3", "v4"}:
        raise ValueError("Choose distinct bundled versions")
    data = Path(__file__).resolve().parents[3] / "examples"
    specs = json.loads((data / "specs.json").read_bytes())
    expected = {
        (case, n)
        for case, item in specs["cases"].items()
        if item["mode"] == "replay"
        for n in range(1, len(item["messages"]) + 1)
    }
    snapshots = []
    metrics = {}
    for name in (base, candidate):
        snapshot = json.loads((data / f"{name}.json").read_bytes())
        turns = {
            (t["case"], t["n"]) for t in snapshot["turns"] if t["mode"] == "replay"
        }
        failures = {
            (i["case"], i["turn"])
            for i in snapshot["issues"]
            if i["mode"] == "replay" and i["kind"] == "active claims"
        }
        m = snapshot["modes"]["replay"]
        if (
            snapshot["fixture"] != specs["fixture"]
            or turns != expected
            or not failures <= expected
            or m["completed"] != len(expected)
            or m["status_cases"] != len(expected)
            or m["status_ok"] != len(expected) - len(failures)
        ):
            raise ValueError("Incompatible snapshot")
        metrics[name] = m
        snapshots.append(
            [
                Grade(
                    target=name,
                    case=c,
                    turn=n,
                    repeat=1,
                    rule="active_claims",
                    source=snapshot["source"],
                    severity="normal",
                    status="fail" if (c, n) in failures else "pass",
                    evidence=f"{name}/{c}/{n}",
                    observed=(c, n) not in failures,
                    expected=True,
                    reason="Recorded active claim check",
                    method="synapse-replay",
                    revision="unknown",
                )
                for c, n in sorted(expected)
            ]
        )
    return dict(
        version=1,
        metrics=metrics,
        **summarize([pair(a, b) for a, b in zip(*snapshots, strict=True)]),
    )
