"""Check paired scores offline, including evidence provenance and measurement coverage."""

import argparse
import asyncio
import json
from collections import Counter
from math import ceil
from pathlib import Path
from statistics import median

from .fresh import FRESH
from .phase75 import pairs, trial


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def read(root, model):
    by_key = {}
    blocked = Counter()
    fingerprints = {}
    for line in (root / model / "rows.jsonl").read_bytes().splitlines():
        row = json.loads(line)
        key = row["id"], row["arm"]
        check(key not in by_key, "Duplicate completed observation")
        input_id = row["usage"][0]["input_id"]
        check(
            fingerprints.setdefault(key, input_id) == input_id,
            "Retry changed the model input",
        )
        if row.get("http_status") == 429:
            blocked[row["arm"]] += 1
            continue
        if not any("model" in u for u in row["usage"]):
            check(
                row["choices"] == [None] and not row["ok"], "Ambiguous missing response"
            )
            blocked["no_response_" + row["arm"]] += 1
            continue
        if model == "groq":
            check(row["http_status"] == 200, "Provider request failed")
        check(
            row["usage"]
            and all(
                u.get("model")
                == {"qwen": "qwen3:8b", "groq": "openai/gpt-oss-120b"}[model]
                for u in row["usage"]
            ),
            "Missing model answer",
        )
        by_key[key] = row
    check(set(by_key) == {(c.id, a) for c, a in pairs()}, "Unpaired dataset")
    return by_key, blocked


async def replay(case, arm, row):
    choices = iter(row["choices"])

    async def recorded(messages, options):
        choice = next(choices)
        check(choice in options, "Action outside the offered menu")
        return {
            "message": {"content": json.dumps({"choice": choice})},
            "model": "replay",
            "prompt_eval_count": 0,
            "eval_count": 0,
        }

    actual, report, trace = await trial(case, arm, recorded)
    for k in (
        "ok",
        "exact",
        "calls",
        "decision",
        "executed",
        "facts",
        "errors",
        "missing",
        "extra",
        "violations",
    ):
        check(actual[k] == row[k], f"{case.id} {arm} differs on {k}")
    check(
        [x["input_id"] for x in actual["usage"]]
        == [x["input_id"] for x in row["usage"]],
        "Prompt changed",
    )
    for record in trace:
        if record["tool"] == "runs__slowest_turn":
            run = record["args"]["run"]
            value = record["value"]
            peak = 935 + case.snapshot * 17
            if run == "v3":
                peak += -85 if case.snapshot % 2 else 123
            expected_inference = peak - (120 if run == "v2" else 210)
            check(
                value["visible_ms"] == peak
                and value["inference_ms"] == expected_inference,
                "Wrong peak",
            )
            fact = report.facts[f"time:{run}"]
            check(
                f"visible {peak} ms, inference {expected_inference} ms" in fact,
                "Timing mismatch",
            )
    if arm == "after":
        step = report.model_steps[-1]
        check(step["completed"] == step["required"], "Plan was not completed")
    return report


def metrics(rows):
    elapsed = sorted(r["ms"] for r in rows)
    calls = [r["calls"] for r in rows]
    usage = [u for r in rows for u in r["usage"]]
    return dict(
        n=len(rows),
        passed=sum(r["ok"] for r in rows),
        exact=sum(r["exact"] for r in rows),
        median_ms=round(median(elapsed), 2),
        p95_ms=elapsed[ceil(0.95 * len(rows)) - 1],
        total_calls=sum(calls),
        max_calls=max(calls),
        input_tokens=sum(u["input"] for u in usage),
        output_tokens=sum(u["output"] for u in usage),
        cached=sum(u["cached"] for u in usage),
        errors=dict(Counter(e for r in rows for e in r["errors"])),
        decisions=dict(Counter(r["decision"] for r in rows)),
        misses=[r["id"] for r in rows if not r["ok"]],
        overfetch=[r["id"] for r in rows if r["ok"] and not r["exact"]],
    )


def differences(data, key="ok"):
    return {
        f"{a}-{b}": [
            c.id
            for c in FRESH
            if data[c.id, "before"][key] == a and data[c.id, "after"][key] == b
        ]
        for a, b in [(False, True), (True, False), (True, True), (False, False)]
    }


async def audit(root, models):
    result = {}
    prompts = {}
    for model in models:
        data, blocked = read(root, model)
        for case, arm in pairs():
            row = data[case.id, arm]
            fingerprint = row["usage"][0]["input_id"]
            check(
                prompts.setdefault((case.id, arm), fingerprint) == fingerprint,
                "Provider inputs differ",
            )
            await replay(case, arm, row)
        out = {
            "throttled": dict(blocked),
            "paired": differences(data),
            "paired_exact": differences(data, "exact"),
        }
        for arm in ("before", "after"):
            out[arm] = metrics([data[c.id, arm] for c in FRESH])
            out[arm]["families"] = {
                family: sum(data[c.id, arm]["ok"] for c in FRESH if c.family == family)
                for family in sorted({c.family for c in FRESH})
            }
        result[model] = out
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("evaluation/phase75_results"))
    parser.add_argument("--model", choices=["qwen", "groq"])
    args = parser.parse_args()
    print(
        json.dumps(
            asyncio.run(
                audit(args.root, [args.model] if args.model else ["qwen", "groq"])
            ),
            indent=2,
        )
    )
