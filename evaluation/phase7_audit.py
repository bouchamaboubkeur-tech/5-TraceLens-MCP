"""Offline replays of the two model arms using recorded decisions, never API keys."""

import asyncio
import json
import re
import sys
from pathlib import Path

from .phase7 import run_one, schedule
from .phase7_collect import fill, read
from .phase7_summary import read_rows


async def audit(root):
    for name in ("qwen", "groq"):
        rows = read_rows(root, name)
        if name == "groq":
            rows = fill(rows, read(root / name / "additional.jsonl"))
        count = 0
        for (case, n), row in zip(schedule(name), rows, strict=True):
            if row.get("http_status") == 429:
                raise ValueError(
                    f"{case.id} trial {n} has no answer. Complete phase7_collect first."
                )
            choices = iter(row["choices"])

            async def recorded(messages, options):
                action = next(choices)
                if action not in options:
                    raise ValueError(f"{case.id}: invalid action")
                return dict(
                    model="recorded",
                    message={"content": json.dumps({"choice": action})},
                    prompt_eval_count=0,
                    eval_count=0,
                )

            replay, data = await run_one(case, n, name, recorded)
            for k in (
                "ok",
                "decision",
                "evidence",
                "executed",
                "missing",
                "partial",
                "calls",
                "errors",
                "violations",
            ):
                if replay[k] != row[k]:
                    raise ValueError(f"{case.id} {n} mismatch: {k}")
            if [r["input_id"] for r in replay["usage"]] != [
                r["input_id"] for r in row["usage"]
            ]:
                raise ValueError("Changed model input")
            if n == 1:
                valid = {r["id"] for r in data["trace"]}
                for finding in data["report"]["facts"].values():
                    refs = set(re.findall(r"E[0-9]+", finding))
                    if not refs or not refs <= valid:
                        raise ValueError(f"{case.id} bad reference")
                    count += 1
        print(
            name,
            len(rows),
            "trials reproduced,",
            count,
            "first-pass findings with resolvable references",
        )


if __name__ == "__main__":
    asyncio.run(
        audit(Path(sys.argv[1] if len(sys.argv) > 1 else "evaluation/phase7_results"))
    )
