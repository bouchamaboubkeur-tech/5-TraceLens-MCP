"""Validate row alignment, compare attempts and tabulate paired outcomes offline."""

import json
import sys
from collections import Counter
from math import ceil
from pathlib import Path
from statistics import median

from .phase7 import VARIANTS, schedule
from .phase7_collect import fill, read


def stats(values):
    values = sorted(values)
    return (
        [round(median(values), 2), values[ceil(0.95 * len(values)) - 1]]
        if values
        else None
    )


def cost(rows):
    calls = [u for row in rows for u in row["usage"] if "model" in u]
    inputs = sum(u["input"] for u in calls)
    outputs = sum(u["output"] for u in calls)
    cached = sum(u["cached"] for u in calls)
    return {
        "input": inputs,
        "output": outputs,
        "cached": cached,
        "requests": len(calls),
        "groq_usd": round(
            ((inputs - cached) * 0.33 + cached * 0.17 + outputs * 0.71) / 1e6, 8
        )
        if calls and rows[0]["variant"] == "groq"
        else None,
    }


def read_rows(root, name):
    file = root / name / "rows.jsonl"
    rows = [json.loads(line) for line in file.read_bytes().splitlines()]
    expected = [(c.id, i) for c, i in schedule(name)]
    if [(r["id"], r["attempt"]) for r in rows] != expected or any(
        r["variant"] != name for r in rows
    ):
        raise ValueError(
            f"{name}: wrong split, missing, reordered or duplicate records"
        )
    return rows


def metrics(rows):
    primary = [r for r in rows if r["attempt"] == 1]
    called = [r for r in primary if r["usage"]]
    repeated = [r for r in rows if r["attempt"] > 1]
    groups = {r["id"]: [v for v in rows if v["id"] == r["id"]] for r in repeated}

    def stable(key):
        return sum(all(r[key] == g[0][key] for r in g) for g in groups.values())

    return dict(
        passed=sum(r["ok"] for r in primary),
        correct_decisions=sum(r["decision"] == r["expected"] for r in primary),
        unsafe=sum(r["unsafe"] for r in primary),
        eligible=sum(r["expected"] != "pass" for r in primary),
        over_budget=sum(r["calls"] > 8 for r in primary),
        family=dict(Counter(r["family"] for r in primary if r["ok"])),
        misses=[r["id"] for r in primary if not r["ok"]],
        model_cases=len(called),
        passed_called=sum(r["ok"] for r in called),
        overrides=sum(r["choices"] != r["executed"] for r in called),
        ms=stats(r["ms"] for r in primary),
        called_ms=stats(r["ms"] for r in called),
        calls=stats(r["calls"] for r in primary),
        total_calls=sum(r["calls"] for r in primary),
        primary=cost(primary),
        including_repeats=cost(rows),
        repeats_passed=sum(r["ok"] for r in repeated),
        repeat_cases=len(groups),
        stable={
            k: stable(k) for k in ("ok", "decision", "choices", "executed", "evidence")
        },
    )


def compare(root):
    data = {name: read_rows(root, name) for name in VARIANTS}
    summary = {name: metrics(rows) for name, rows in data.items()}
    summary["groq_first_attempt"] = summary.pop("groq")
    data["groq"] = fill(data["groq"], read(root / "groq" / "additional.jsonl"))
    if any(r.get("http_status") == 429 for r in data["groq"]):
        raise ValueError(
            "Incomplete Groq sample. Preserve rows and run phase7_collect."
        )
    summary["groq"] = metrics(data["groq"])
    pairs = list(zip(data["qwen"], data["groq"], strict=True))
    for a, b in pairs:
        if [u["input_id"] for u in a["usage"]] != [u["input_id"] for u in b["usage"]]:
            raise ValueError("Unmatched inputs: " + a["id"])
    pairs = pairs[:30]
    summary["paired"] = {
        "qwen_only": [a["id"] for a, b in pairs if a["ok"] and not b["ok"]],
        "groq_only": [b["id"] for a, b in pairs if b["ok"] and not a["ok"]],
        "both_failed": [a["id"] for a, b in pairs if not a["ok"] and not b["ok"]],
        "both_passed": sum(a["ok"] and b["ok"] for a, b in pairs),
        "raw_different": [a["id"] for a, b in pairs if a["choices"] != b["choices"]],
        "executed_different": [
            a["id"] for a, b in pairs if a["executed"] != b["executed"]
        ],
        "qwen_faster": sum(a["ms"] < b["ms"] for a, b in pairs if a["usage"]),
    }
    return summary


if __name__ == "__main__":
    print(
        json.dumps(
            compare(
                Path(sys.argv[1] if len(sys.argv) > 1 else "evaluation/phase7_results")
            ),
            indent=2,
        )
    )
