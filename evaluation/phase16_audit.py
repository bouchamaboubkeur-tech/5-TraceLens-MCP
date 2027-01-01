"""Network-free verification and paired scoring of the frozen Phase 16 logs."""

import asyncio
import json
import math
from collections import Counter, defaultdict
from statistics import median

from evaluation.phase16_cases import DECISION, OUT, OUTCOME, cases, fixture
from tracelens.lab.investigate import reconcile, verify_report

ARMS = ("before", "after")
PROVIDERS = ("qwen", "groq")
GROUPS = [(a, p) for a in ARMS for p in PROVIDERS]


def wilson(x, n):
    z = 1.96
    p = x / n
    center = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round(100 * (center + t * margin) / (1 + z * z / n), 1) for t in (-1, 1)]


def assess(item, row):
    expected = set(item["goals"])
    report = row["report"]
    chosen = set(report["goals"])
    methods = [a["tool"].split("__")[1] for a in report["trace"]]
    needed = {"compare_cases"}
    if expected & {"fixed", "regression", "persistent"}:
        needed.update({"get_case", "get_observation", "get_requirement"})
    if "regression" in expected:
        needed.add("list_regressions")
    if "latency" in expected:
        needed.add("get_observation")
    success = row["status"] == "ok"
    complete = (
        success
        and expected <= chosen
        and needed <= set(methods)
        and not report["partial"]
    )
    verdict = DECISION[OUTCOME[item["condition"]]].upper()
    return dict(
        id=item["id"],
        domain=item["domain"],
        profile=item["condition"],
        provider_ok=success,
        single=len(expected) == 1,
        complete=complete,
        exact=complete and chosen == expected,
        raw_exact=success and set(row["raw"].split("+")) == expected,
        corrected=success and set(row["raw"].split("+")) != chosen,
        tools_exact=success and set(methods) == needed,
        tools=len(report["attempts"]),
        blocker_explained=success
        and verdict == "HOLD"
        and {"get_requirement", "get_observation", "get_case"} <= set(methods),
        expected=verdict,
        decision=row["decision"],
        correct=verdict == row["decision"],
        raw=row["raw"],
        selected="+".join(report["goals"]),
        status=row["status"],
        ms=row["ms"],
        elapsed_ms=row["elapsed_ms"],
        input=row["input"],
        output=row["output"],
    )


async def check(item, row, data, d, change):
    report = row["report"]
    assert row["id"] == report["run"] == item["id"]
    assert report["asked"] == item["question"] == report["question"]
    assert row["decision"] == d["decision"] and row["blocked"] == d["blocked"]
    assert row["change"] == change and change["outcome"] == OUTCOME[item["condition"]]
    assert len(report["attempts"]) <= 8 and len(report["trace"]) == len(
        report["attempts"]
    )
    assert set(report["protocols"]) == {"runs", "specs"}
    for side in ("base", "candidate"):
        answer = item[side]
        label = (
            "error"
            if answer is None
            else "pass"
            if answer == item["expected"]
            else "fail"
        )
        assert change[side]["status"] == label
    if d["decision"] == "HOLD":
        assert (
            change["candidate"]["status"] == "fail"
            and change["candidate"]["evidence"] == item["id"] + "-candidate"
        )
        assert all("[P1]" in text for text in row["blocked"])
    if row["status"] == "ok":
        assert (
            row["model"]
            == {"groq": "openai/gpt-oss-120b", "qwen": "qwen3:8b"}[row["provider"]]
        )
        goals = (
            row["raw"].split("+")
            if row["arm"] == "before"
            else reconcile(item["question"], row["raw"])
        )
        assert goals == report["goals"] and not report["partial"]
    else:
        assert report["partial"] and row["raw"] is None
    await verify_report(data, report)


def summarize(rows, all_attempts):
    n = len(rows)
    counts = {
        k: sum(r[k] for r in rows)
        for k in (
            "provider_ok",
            "complete",
            "exact",
            "raw_exact",
            "corrected",
            "tools_exact",
            "tools",
            "correct",
            "blocker_explained",
            "input",
            "output",
        )
    }
    times = sorted(r["ms"] for r in rows if r["provider_ok"])
    counts.update(
        n=n,
        median_ms=round(median(times), 2) if times else None,
        p95_ms=times[math.ceil(0.95 * len(times)) - 1] if times else None,
        median_investigation_ms=round(
            median(r["elapsed_ms"] for r in rows if r["provider_ok"]), 2
        )
        if times
        else None,
        attempts=len(all_attempts),
        statuses=dict(Counter(r["status"] for r in all_attempts)),
        completion_interval=wilson(counts["complete"], n),
        false_holds=sum(
            r["decision"] == "HOLD" and r["expected"] == "PASS" for r in rows
        ),
        false_passes=sum(
            r["decision"] == "PASS" and r["expected"] == "HOLD" for r in rows
        ),
    )
    for category in ("domain", "single", "profile"):
        counts[category] = {}
        for label in sorted({r[category] for r in rows}):
            subset = [r for r in rows if r[category] == label]
            counts[category][str(label)] = [
                sum(r["complete"] for r in subset),
                sum(r["exact"] for r in subset),
                len(subset),
            ]
    return counts


async def audit(root=OUT):
    items = list(cases())
    assert len(items) == len({i["id"] for i in items}) == 30
    datasets = {i["id"]: fixture(i) for i in items}
    table = {}
    stats = {}
    packets = {}
    for arm, name in GROUPS:
        logs = defaultdict(list)
        for line in (
            (root / arm / f"{name}.jsonl").read_text(encoding="utf8").splitlines()
        ):
            r = json.loads(line)
            assert r["arm"] == arm and r["provider"] == name
            logs[r["id"]].append(r)
        assert logs.keys() == datasets.keys()
        first = []
        last = []
        attempts = []
        for item in items:
            history = logs[item["id"]]
            assert 1 <= len(history) <= 3 and all(
                r["status"] != "ok" for r in history[:-1]
            )
            for n, row in enumerate(history, 1):
                assert row["attempt"] == n
                assert row["packet"] == packets.setdefault(
                    (arm, item["id"]), row["packet"]
                )
                await check(item, row, *datasets[item["id"]])
            first.append(assess(item, history[0]))
            last.append(assess(item, history[-1]))
            attempts.extend(history)
        label = f"{arm}_{name}"
        table[label] = last
        stats[label] = {
            "initial": summarize(first, first),
            "final": summarize(last, attempts),
        }
    comparisons = {}
    for left, right in [
        ("before_qwen", "after_qwen"),
        ("before_groq", "after_groq"),
        ("before_qwen", "before_groq"),
        ("after_qwen", "after_groq"),
    ]:
        comparisons[left + "__" + right] = {}
        for metric in ("complete", "exact", "raw_exact"):
            pairs = Counter(
                (a[metric], b[metric])
                for a, b in zip(table[left], table[right], strict=True)
            )
            comparisons[left + "__" + right][metric] = dict(
                both=pairs[True, True],
                lost=pairs[True, False],
                gained=pairs[False, True],
                neither=pairs[False, False],
            )
    return dict(groups=stats, paired=comparisons), table


def matrix(rows):
    labels = list(rows)
    lines = [
        "# Phase 16 · All 30 paired comparisons",
        "",
        "Q = local Qwen3 8B. G = GPT-OSS 120B. Each cell shows the executed plan. ✓ marks an exact plan, + indicates complete with an extra goal, × indicates missing evidence. An asterisk marks a host correction to the raw choice.",
        "",
        "| Case | Investigation question | Required | Q before | G before | Q after | G after |",
        "|---|---|---|---|---|---|---|",
    ]
    for n, item in enumerate(cases()):
        cells = [item["id"], item["question"], "+".join(item["goals"])]
        for label in labels:
            row = rows[label][n]
            symbol = "✓" if row["exact"] else "+" if row["complete"] else "×"
            cells.append(
                f"{symbol} \x60{row['selected']}\x60"
                + (" ⋆" if row["corrected"] else "")
            )
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    summary, rows = asyncio.run(audit())
    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf8"
    )
    (OUT / "CASES.md").write_text(matrix(rows), encoding="utf8")
    for group, metrics in summary["groups"].items():
        print(group, metrics["final"])
    print(summary["paired"])
