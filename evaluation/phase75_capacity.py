"""Enumerate legal choices offline to separate capability limits from routing mistakes."""

import asyncio
import json

from .fresh import FRESH
from .phase75 import pairs, trial


async def reachable(case, arm):
    candidates = []

    async def enumerate_choice(messages, options):
        if not candidates:
            candidates.extend(options)
        action = candidates[len(attempts)]
        return dict(
            model="scripted",
            message={"content": json.dumps({"choice": action})},
            prompt_eval_count=0,
            eval_count=0,
        )

    attempts = []
    while not attempts or len(attempts) < len(candidates):
        row, _, _ = await trial(case, arm, enumerate_choice)
        attempts.append(row)
    return {
        score: [row["choices"][0] for row in attempts if row[score]]
        for score in ("ok", "exact")
    }


async def capacity():
    menus = {(c.id, arm): await reachable(c, arm) for c, arm in pairs()}
    return {
        arm: {
            k: [c.id for c in FRESH if not menus[c.id, arm][k]] for k in ("ok", "exact")
        }
        for arm in ("before", "after")
    }


if __name__ == "__main__":
    print(json.dumps(asyncio.run(capacity()), indent=2))
