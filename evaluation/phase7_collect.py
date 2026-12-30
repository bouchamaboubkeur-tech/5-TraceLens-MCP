"""Separately collect unanswered synthetic HTTP 429 slots. Never overwrite a trial."""

import asyncio
import json
import os

from .groq_eval import Groq
from .phase7 import OUT, run_one, schedule


def key(row):
    return row["id"], row["attempt"]


def read(path):
    return (
        [json.loads(line) for line in path.read_bytes().splitlines()]
        if path.exists()
        else []
    )


def fill(rows, additional):
    slots = {key(r): r for r in rows}
    for answer in additional:
        original = slots[key(answer)]
        if (
            original.get("http_status") != 429
            or answer["variant"] != "groq"
            or original["usage"][0]["input_id"] != answer["usage"][0]["input_id"]
        ):
            raise ValueError("Invalid replacement")
        if answer.get("http_status") == 200:
            slots[key(answer)] = answer
    return list(slots.values())


async def collect(model):
    root = OUT / "groq"
    path = root / "additional.jsonl"
    original = read(root / "rows.jsonl")
    lookup = {(case.id, n): case for case, n in schedule("groq")}
    if list(lookup) != [key(r) for r in original]:
        raise ValueError("Finish the scheduled runs first")
    rows = fill(original, read(path))
    for item in rows:
        if item.get("http_status") != 429:
            continue
        case = lookup[key(item)]
        for _ in range(3):
            await asyncio.sleep(max(9.5, model.delay + 1))
            model.delay = 0
            row, trace = await run_one(case, item["attempt"], "groq", model)
            row["http_status"] = model.last_status
            if row["usage"][0]["input_id"] != item["usage"][0]["input_id"]:
                raise RuntimeError("Input changed")
            with path.open("a", encoding="utf8") as f:
                print(json.dumps(row), file=f)
            print(row["id"], row["attempt"], row["http_status"], flush=True)
            if model.last_status == 200:
                (root / f"{row['id']}-{row['attempt']}-additional.json").write_text(
                    json.dumps(trace, indent=2), encoding="utf8"
                )
                break
            if model.last_status != 429:
                raise RuntimeError("Unexpected provider status")


if __name__ == "__main__":
    asyncio.run(collect(Groq(os.getenv("GROQ_API_KEY"))))
