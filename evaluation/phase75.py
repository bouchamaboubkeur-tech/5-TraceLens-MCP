"""Counterbalanced Phase 7.5 pairs. Preserve failures, never resample a model answer."""

import asyncio
import json
import os
import sys
import time
from pathlib import Path

from tracelens.agent import Task, investigate, qwen

from .fresh import FRESH, Inventory, grade
from .groq_eval import WARM, Groq
from .phase7 import fingerprint

ROOT = Path("reports/phase75")


def pairs():
    for i, case in enumerate(FRESH):
        for arm in ("before", "after") if i % 2 == 0 else ("after", "before"):
            yield case, arm


async def trial(case, arm, model):
    host = Inventory(case.snapshot)
    task = Task(base="v2", candidate="v3", question=case.question)
    usage = []

    async def measured(messages, options):
        record = {"input_id": fingerprint(messages, options)}
        usage.append(record)
        result = await model(messages, options)
        record.update(
            model=result["model"],
            input=result["prompt_eval_count"],
            output=result["eval_count"],
            cached=result.get("cached", 0),
        )
        return result

    start = time.perf_counter()
    report = await investigate(
        host, task, measured, "candidate" if arm == "before" else "semantic"
    )
    elapsed = round((time.perf_counter() - start) * 1000, 2)
    return (
        dict(
            id=case.id,
            arm=arm,
            ms=elapsed,
            decision=report.decision,
            calls=report.attempts,
            usage=usage,
            choices=[s.get("choice") for s in report.model_steps],
            executed=[s.get("executed") for s in report.model_steps],
            errors=report.errors,
            facts=sorted(report.facts),
            **grade(case, report),
        ),
        report,
        host.trace,
    )


async def run(name, provider=None):
    if name not in ("qwen", "groq"):
        raise ValueError(name)
    root = ROOT / name
    root.mkdir(exist_ok=True, parents=True)
    file = root / "rows.jsonl"
    rows = (
        [json.loads(line) for line in file.read_bytes().splitlines()]
        if file.exists()
        else []
    )
    done = {
        (r["id"], r["arm"])
        for r in rows
        if r.get("http_status") != 429 and all("model" in u for u in r["usage"])
    }
    model = qwen if name == "qwen" else provider or Groq(os.getenv("GROQ_API_KEY"))
    if name == "qwen":
        await qwen(WARM, {"ready": None})
    for case, arm in pairs():
        if (case.id, arm) in done:
            continue
        for attempt in range(2):
            if name == "groq" and rows:
                await asyncio.sleep(max(9.5, model.delay + 1))
                model.delay = 0
            row, report, trace = await trial(case, arm, model)
            if name == "groq":
                row["http_status"] = model.last_status
            rows.append(row)
            with file.open("a", encoding="utf8") as f:
                print(json.dumps(row), file=f)
            (root / f"{len(rows):02d}.json").write_text(
                json.dumps(dict(report=report.model_dump(), trace=trace), indent=2),
                encoding="utf8",
            )
            print(
                name,
                len(rows),
                case.id,
                arm,
                row.get("http_status", "local"),
                flush=True,
            )
            if row.get("http_status") != 429:
                if any("model" not in u for u in row["usage"]):
                    raise RuntimeError("Missing model response")
                break
            if sum(r.get("http_status") == 429 for r in rows) >= 4:
                raise RuntimeError("Pause after repeated throttling")


if __name__ == "__main__":
    asyncio.run(run(sys.argv[1]))
