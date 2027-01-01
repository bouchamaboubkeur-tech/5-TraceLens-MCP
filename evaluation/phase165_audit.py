"""Check both frozen arms and score question-specific evidence offline."""

import asyncio
import hashlib
import json
from statistics import median

from evaluation.phase15_ablate import Local
from evaluation.phase165 import OUT, cases, fixture
from tracelens.lab.investigate import investigate, reconcile, refine, verify_report


def required(item):
    """Minimum reads under the cited-detail contract, derived from fixture labels."""
    reads = {("runs__compare_cases", None)}
    for goal in item["goals"]:
        for symbol in {
            "counterexample": "NS",
            "regression": "N",
            "fixed": "F",
            "persistent": "P",
        }.get(goal, ""):
            if symbol not in item["layout"]:
                continue
            key = f"P{item['layout'].index(symbol) + 1}"
            reads.update(
                {
                    ("runs__get_observation", key),
                    ("specs__get_case", key),
                    ("specs__get_requirement", item["domain"]),
                }
            )
    return reads


async def grade(item, data, decision, changes, row, arm, provider):
    report = row["report"]
    assert row["id"] == item["id"] and row["arm"] == arm and row["provider"] == provider
    assert row["model"] == {"qwen": "qwen3:8b", "groq": "openai/gpt-oss-120b"}[provider]
    assert row["status"] == "ok"
    assert (
        row["decision"] == decision["decision"]
        and row["blocked"] == decision["blocked"]
    )
    assert (
        row["change"] == changes
        and report["asked"] == item["question"] == report["question"]
    )
    assert report.get("revision", 1) == (2 if arm == "after" else 1)
    assert report["goals"] == (refine if arm == "after" else reconcile)(
        item["question"], row["raw"]
    )
    assert report["trace"] and not report["partial"] and report["facts"]
    await verify_report(data, report)
    replay = await investigate(
        Local(data), data, item["question"], None, recorded=(report["goals"], "frozen")
    )
    await verify_report(data, replay)
    assert not replay["partial"]
    assert [s.split(" [E")[0] for s in replay["facts"]] == [
        s.split(" [E")[0] for s in report["facts"]
    ]
    needed = required(item)
    attempts = [(r["tool"], r["args"].get("key")) for r in report["attempts"]]
    goals = set(item["goals"])
    executed = set(report["goals"])
    facts = " ".join(report["facts"])
    complete = goals <= executed and needed <= set(attempts)
    if complete:
        if "coverage" in goals:
            assert (
                f"{len(item['layout'].replace('E', ''))}/{len(item['layout'])} scored checks"
                in facts
            )
        if "latency" in goals:
            pairs = data["runs"]["tools"]["compare_cases"]["all"]["pairs"]
            delta = max(
                r["candidate_ms"] - r["base_ms"]
                for r in pairs.values()
                if r["candidate_ms"] is not None
            )
            assert f"{delta:+.3f} ms" in facts
        if "counterexample" in goals:
            assert "a passing example" in facts
        if "regression" in goals and "N" not in item["layout"]:
            assert "No matched regression" in facts
    return dict(
        attempt=row["attempt"],
        raw=set(row["raw"].split("+")) == goals,
        complete=complete,
        exact=complete and goals == executed,
        calls=len(attempts),
        reuse_only=len(replay["attempts"]),
        extra=len(attempts) - len(needed.intersection(attempts)),
        missing=len(needed - set(attempts)),
        ms=row["ms"],
        elapsed=row["elapsed_ms"],
        input=row["input"],
        output=row["output"],
        plan="+".join(report["goals"]),
        choice=row["raw"],
    )


async def audit(root=OUT, providers=("qwen", "groq")):
    inventory = list(cases())
    assert len({x["question"] for x in inventory}) == len(inventory) == 30
    assert (
        hashlib.sha256(json.dumps(inventory, sort_keys=True).encode()).hexdigest()
        == "39ec2b32198bfffad12b7951b978f1acb90a91781187ec6a2993bb0575d44771"
    )
    packets = {}
    fixtures = {x["id"]: fixture(x) for x in inventory}
    result = {}
    for provider in providers:
        arms = {}
        for arm in ("before", "after"):
            rows = [
                json.loads(line)
                for line in (root / arm / f"{provider}.jsonl").read_text().splitlines()
            ]
            index = {}
            for row in rows:
                key = row["id"]
                assert (
                    key in fixtures
                    and row["provider"] == provider
                    and row["arm"] == arm
                )
                prior = index.get(key)
                assert row["attempt"] == (1 if not prior else prior["attempt"] + 1) <= 3
                if prior:
                    assert prior["status"] == "429" and prior["raw"] is None
                    assert (
                        prior["report"]["partial"]
                        and prior["report"]["asked"] == row["report"]["asked"]
                    )
                    await verify_report(fixtures[key][0], prior["report"])
                index[key] = row
                assert (
                    packets.setdefault((arm, row["id"]), row["packet"]) == row["packet"]
                )
            if provider == "groq" and arm == "after":
                assert set(index) == {x["id"] for x in inventory[17:]}
                for i in (17, 19):
                    failed = index.pop(inventory[i]["id"])
                    assert (
                        failed["status"] == "429"
                        and failed["raw"] is None
                        and failed["report"]["partial"]
                    )
                    await verify_report(fixtures[failed["id"]][0], failed["report"])
            else:
                assert set(index) == set(fixtures)
            arms[arm] = [
                await grade(x, *fixtures[x["id"]], index[x["id"]], arm, provider)
                for x in inventory
                if x["id"] in index
            ]
        ids = [x["id"] for x in inventory if x["id"] in index]
        subset = [x for x in inventory if x["id"] in ids]
        arms["before"] = [
            r for x, r in zip(inventory, arms["before"], strict=True) if x["id"] in ids
        ]
        matched = [
            i
            for i in range(len(ids))
            if all(rows[i]["complete"] for rows in arms.values())
        ]
        summary = {}
        for arm, rows in arms.items():
            summary[arm] = {
                k: sum(r[k] for r in rows)
                for k in (
                    "attempt",
                    "raw",
                    "complete",
                    "exact",
                    "calls",
                    "reuse_only",
                    "extra",
                    "missing",
                    "input",
                    "output",
                )
            }
            summary[arm]["first_exact"] = sum(
                r["exact"] and r["attempt"] == 1 for r in rows
            )
            for key in ("ms", "elapsed"):
                summary[arm][key + "_median"] = round(median(r[key] for r in rows), 2)
                summary[arm][key + "_p95"] = sorted(r[key] for r in rows)[
                    len(rows) - 1 - len(rows) // 20
                ]
            summary[arm]["matched_calls"] = sum(rows[i]["calls"] for i in matched)
            summary[arm]["compound"] = sum(
                r["exact"]
                for x, r in zip(subset, rows, strict=True)
                if len(x["goals"]) == 2
            )
        result[provider] = dict(
            ids=ids, summary=summary, matched=len(matched), arms=arms
        )
    return result


def totals(result):
    return {
        k: dict(n=len(v["ids"]), matched=v["matched"], **v["summary"])
        for k, v in result.items()
    }


def render(result):
    lines = [
        "# Phase 16.5 trial ledger",
        "",
        "Each cell shows raw choice → executed plan, then MCP calls. ✓ means exact, + means complete with extra goals, × means incomplete. A dash excludes unpaired trials from both columns.",
        "",
        "| Question | Required | Qwen before | Qwen after | GPT-OSS before | GPT-OSS after |",
        "|---|---|---|---|---|---|",
    ]
    for i, x in enumerate(cases()):
        cells = [x["id"] + " · " + x["question"], "+".join(x["goals"])]
        for model in result.values():
            for rows in model["arms"].values():
                if x["id"] not in model["ids"]:
                    cells.append("—")
                    continue
                r = rows[model["ids"].index(x["id"])]
                mark = "✓" if r["exact"] else "+" if r["complete"] else "×"
                cells.append(f"{r['choice']} → {r['plan']} · {r['calls']} {mark}")
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    result = asyncio.run(audit())
    print(
        json.dumps(
            {k: [v["matched"], v["summary"]] for k, v in result.items()}, indent=2
        )
    )
    (OUT / "summary.json").write_text(
        json.dumps(totals(result), indent=2) + "\n", encoding="utf8"
    )
    (OUT / "CASES.md").write_text(render(result), encoding="utf8")
