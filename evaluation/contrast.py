"""Additional development probe. One frozen swap, twelve different questions."""

import asyncio
import json
from dataclasses import replace
from pathlib import Path

from .bench import trial
from .scenarios import cases

QUESTIONS = {
    "new": [
        "What broke for the first time in the candidate?",
        "Which assertion used to pass but now fails?",
        "Investigate the defect introduced by the upgrade.",
    ],
    "fixed": [
        "Which claim used to be wrong and is now correct?",
        "Show the error that disappeared from the new version.",
        "What recovery did we gain over the previous release?",
    ],
    "time": [
        "Compare user wait times at the worst point in each build.",
        "Did the model take longer to compute the response on the worst request?",
        "Which version kept the user waiting longest?",
    ],
    "combo": [
        "Explain the fresh claim error and compare latency.",
        "Inspect both the introduced status failure and peak inference times.",
        "Which assertion broke and did either run keep the user waiting longer?",
    ],
}


async def main():
    source = next(c for c in cases("dev") if c.id == "dev-mixed-2")
    records = []
    for group, questions in QUESTIONS.items():
        for i, question in enumerate(questions):
            case = replace(
                source, id=f"probe-{group}-{i}", question=question, required=group
            )
            for variant in ("rules", "candidate"):
                row, _ = await trial(case, variant)
                records.append(row)
    Path("reports/results").mkdir(parents=True, exist_ok=True)
    Path("reports/results/contrast.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in records), encoding="utf8"
    )
    for variant in ("rules", "candidate"):
        rows = [r for r in records if r["variant"] == variant]
        print(
            variant, sum(r["ok"] for r in rows), [r["id"] for r in rows if not r["ok"]]
        )


if __name__ == "__main__":
    asyncio.run(main())
