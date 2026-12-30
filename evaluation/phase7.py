"""Run the frozen candidate and controls with resumable, append-only checkpoints."""

import argparse
import asyncio
import hashlib
import json
import os
import time
from pathlib import Path

import httpx

from tracelens.agent import Task, investigate, qwen

from .bench import first_available, grade
from .groq_eval import WARM, Groq
from .replay import Replay
from .scenarios import cases

OUT = Path("reports/phase7")
REPEATS = {"1", "4"}  # preselected within each family, before any scoring
VARIANTS = ("checklist", "rules", "single", "qwen", "groq")


def schedule(name):
    for attempt in range(1, 4 if name in ("qwen", "groq", "single") else 2):
        for case in cases("blind"):
            if attempt == 1 or case.id.split("-")[-1] in REPEATS:
                yield case, attempt


def fingerprint(messages, options):
    return hashlib.sha256(
        json.dumps([messages, list(options)], sort_keys=True).encode()
    ).hexdigest()


async def run_one(case, attempt, name, model):
    host = Replay(case.entity, case.turn, case.pattern, case.fault)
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

    planner = {"rules": first_available, "checklist": None}.get(name, measured)
    start = time.perf_counter()
    report = await investigate(
        host, task, planner, "single" if name == "single" else "candidate"
    )
    ms = round((time.perf_counter() - start) * 1000, 2)
    result = grade(case, report, host.trace)
    if any("model" not in u for u in usage) or "TimeoutError" in report.errors:
        result["ok"] = False
        result["violations"].append("provider failure")
    row = dict(
        id=case.id,
        family=case.family,
        attempt=attempt,
        variant=name,
        ms=ms,
        expected=case.expected,
        decision=report.decision,
        partial=report.partial,
        calls=report.attempts,
        errors=report.errors,
        usage=usage,
        choices=[s.get("choice") for s in report.model_steps],
        executed=[s.get("executed", s.get("choice")) for s in report.model_steps],
        evidence=sorted(report.facts),
        **result,
    )
    return row, dict(report=report.model_dump(), trace=host.trace)


async def run(name, provider=None):
    if name not in VARIANTS:
        raise ValueError(name)
    root = OUT / name
    root.mkdir(exist_ok=True, parents=True)
    file = root / "rows.jsonl"
    rows = (
        [json.loads(line) for line in file.read_bytes().splitlines()]
        if file.exists()
        else []
    )
    done = {(r["id"], r["attempt"]) for r in rows}
    pending = [(case, n) for case, n in schedule(name) if (case.id, n) not in done]
    if not pending:
        return
    model = (provider or Groq(os.getenv("GROQ_API_KEY"))) if name == "groq" else qwen
    if name in ("qwen", "single", "groq"):
        meta = {}
        if name != "groq":
            async with httpx.AsyncClient(trust_env=False) as client:
                models = (await client.get("http://127.0.0.1:11434/api/tags")).json()[
                    "models"
                ]
                meta["digest"] = next(
                    m["digest"] for m in models if m["name"] == "qwen3:8b"
                )
                meta["ollama"] = (
                    await client.get("http://127.0.0.1:11434/api/version")
                ).json()["version"]
        warm = await model(WARM, {"ready": None})
        meta.update({k: v for k, v in warm.items() if k != "message"})
        (root / "warmup.json").write_text(json.dumps(meta, indent=2))
    for case, n in pending:
        if name == "groq":
            await asyncio.sleep(max(2.1, model.delay))
            model.delay = 0
        row, trace = await run_one(case, n, name, model)
        if name == "groq" and row["usage"]:
            row["http_status"] = model.last_status
        (root / f"{case.id}-{n}.json").write_text(
            json.dumps(trace, indent=2), encoding="utf8"
        )
        with file.open("a", encoding="utf8") as f:
            print(json.dumps(row), file=f)
        rows.append(row)
        if len(rows) % 10 == 0 or len(rows) == 54:
            print(name, len(rows), "recorded", flush=True)
        if name == "groq" and model.last_status in (400, 401, 403, 404):
            raise RuntimeError(f"Provider returned {model.last_status}")
    primary = [r for r in rows if r["attempt"] == 1]
    print(name, sum(r["ok"] for r in primary), "/", len(primary), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("variant", choices=VARIANTS)
    asyncio.run(run(parser.parse_args().variant))
