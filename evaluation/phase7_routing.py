"""Secondary offline diagnostic: replay each recorded model choice without host overrides."""

import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import patch

from .phase7 import run_one, schedule
from .phase7_collect import fill, read
from .phase7_summary import read_rows


async def inspect(root, name):
    rows = read_rows(root, name)
    if name == "groq":
        rows = fill(rows, read(root / name / "additional.jsonl"))
    results = []
    for (case, n), row in zip(schedule(name), rows, strict=True):
        if n != 1 or not row["usage"]:
            continue
        if row.get("http_status") == 429:
            raise ValueError("Missing answer")

        async def original(messages, options):
            return dict(
                model="recorded",
                message={"content": json.dumps({"choice": row["choices"][0]})},
                prompt_eval_count=0,
                eval_count=0,
            )

        with patch(
            "tracelens.agent.evidence_plan", side_effect=lambda choice, *args: choice
        ):
            raw, _ = await run_one(case, n, name, original)
        results.append((case.id, raw["ok"], row["ok"]))
    return {
        "without_overrides": sum(b for _, b, _ in results),
        "with_overrides": sum(c for _, _, c in results),
        "helped": [i for i, b, c in results if c and not b],
        "harmed": [i for i, b, c in results if b and not c],
    }


if __name__ == "__main__":
    for name in ("qwen", "groq"):
        print(
            name,
            asyncio.run(
                inspect(
                    Path(
                        sys.argv[1]
                        if len(sys.argv) > 1
                        else "evaluation/phase7_results"
                    ),
                    name,
                )
            ),
        )
