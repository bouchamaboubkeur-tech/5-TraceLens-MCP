"""Phase 16.5 synthetic mixed-outcome investigation benchmark."""

import argparse
import asyncio
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

import httpx

from evaluation.phase16 import Provider, run_trials
from tracelens.lab import investigate as agent
from tracelens.lab.contract import Project
from tracelens.lab.evidence import views
from tracelens.lab.planning import plan
from tracelens.lab.release import decide
from tracelens.lab.runner import execute
from tracelens.lab.scoring import score

OUT = Path(__file__).parent / "phase165_results"
IDENTITY = {
    "before": "32d60674c50805d9a88e32ae621569757d47cfb7a1971212577f002a28e1661f",
    "after": "cfe2c1f0eb6cd5466abd2d424ee42671321a177a74d0c0caf550f71d425a8859",
}
DOMAINS = [
    ("parcel", "dispatch", "Route prepaid package"),
    ("campus", "enroll", "Process approved enrollment"),
    ("venue", "admit", "Handle valid ticket"),
]
TASKS = [
    (
        "coverage",
        "Are there any gaps in grading?|Did every check receive a score?|How complete was the evaluation?",
    ),
    (
        "latency",
        "Which request took the most extra time?|How much slower was the worst request?|Show the largest jump in response time.",
    ),
    (
        "regression",
        "What stopped working after the update?|Show a new failure.|What did the old build get right that the new build missed?",
    ),
    (
        "fixed",
        "Which mistake is now resolved?|What started working in the latest build?|Show one repair.",
    ),
    (
        "persistent",
        "What was incorrect in both releases?|Which failure carried over from the baseline?|Show a persistent error.",
    ),
    (
        "persistent latency",
        "Find a shared failure and compare overall latency.|Which mistake survived the update and which request slowed down most?|Show an error in both builds plus the biggest timing change.",
    ),
    (
        "fixed coverage",
        "Which error was repaired and are any checks unscored?|Show a newly passing case and check for gaps.|What improved and did every test get graded?",
    ),
    (
        "regression latency",
        "Which check broke and what was the largest latency increase?|Show a regression and compare response times.|Find a new issue and the biggest slowdown.",
    ),
    (
        "counterexample",
        "Contrast a regression with a passing example of the same rule.|Show a failure introduced by the update alongside a case that still works for that rule.|Find a counterexample to a new failure.",
    ),
    (
        "persistent regression",
        "Separate an existing failure from a newly introduced one.|Show a persistent issue and a regression.|Which mistake appeared only after the update and which affected both builds?",
    ),
]
OUTCOMES = {
    "S": "stable",
    "N": "new_failure",
    "F": "fixed",
    "P": "persistent",
    "E": "error",
}


def cases():
    for d, (domain, expected, prompt) in enumerate(DOMAINS):
        for t, (goals, questions) in enumerate(TASKS):
            i = d * 10 + t
            layout = "SNFP" + ("E" if (t in (0, 6) and d != 1) or t == 4 else "")
            if t == 1:
                layout = "SSSS"
            if t == 2 and d == 1:
                layout = "SSFP"
            shift = i % len(layout)
            yield dict(
                id=f"{domain}-{i + 101}",
                domain=domain,
                index=i,
                expected=expected,
                prompt=prompt,
                layout=layout[shift:] + layout[:shift],
                question=questions.split("|")[d],
                goals=goals.split(),
            )


def fixture(item):
    run_id = item["id"]
    prompts = [f"{item['prompt']} {run_id}-{i}" for i in range(len(item["layout"]))]
    p = Project(
        purpose="Verify reference routing decisions.",
        max_calls=len(prompts) * 2,
        targets=[
            dict(id=t, url=f"https://fixture.invalid/{t}", response="answer")
            for t in ("base", "candidate")
        ],
        rules=[
            dict(
                id=item["domain"],
                kind="exact",
                expected=item["expected"],
                source=run_id,
                description="Apply the approved action.",
                severity="critical",
            )
        ],
        cases=[
            dict(
                id=f"{run_id}-{i}",
                category="routing",
                turns=[dict(prompt=q, rules=[item["domain"]])],
            )
            for i, q in enumerate(prompts)
        ],
    )

    def respond(req):
        messages = json.loads(req.content)["messages"]
        kind = item["layout"][prompts.index(messages[0]["content"])]
        base = req.url.path == "/base"
        if not base and kind == "E":
            return httpx.Response(503)
        correct = kind in ("SNE" if base else "SF")
        return httpx.Response(
            200, json={"answer": item["expected"] if correct else "decline"}
        )

    suite = plan(p, 0)
    run = execute(p, suite, httpx.MockTransport(respond))
    run.run = run_id
    for i, o in enumerate(run.observations):
        o.id = f"{run_id}-obs-{i}"
        o.ms = 100 if o.target == "base" else 85 + (i * 7 + item["index"]) % 53
    results = score(p, suite, run)
    assert results["outcomes"] == Counter(OUTCOMES[c] for c in item["layout"])
    return views(p, suite, run, results), decide(p, suite, run), results["outcomes"]


class SyntheticProvider(Provider):
    async def groq(self, messages, options):
        expected = dict(
            question=self.item["question"],
            outcomes=Counter(OUTCOMES[c] for c in self.item["layout"]),
            requirements=[self.item["domain"]],
            available_plans=options,
        )
        if (
            len(messages) != 2
            or self.item not in list(cases())
            or json.loads(messages[-1]["content"]) != expected
        ):
            raise ValueError("Non-benchmark packet")
        return await self._send_groq(messages, options)


async def main(arm, folder, key, providers, retry, interval=6.1):
    if (
        hashlib.sha256(
            Path(agent.__file__).read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
        != IDENTITY[arm]
    ):
        raise ValueError("Select frozen source on PYTHONPATH")
    await run_trials(
        arm,
        folder,
        key,
        providers,
        retry,
        cases,
        fixture,
        SyntheticProvider,
        max(interval, 6.1),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=IDENTITY)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--providers", nargs="+", choices=["qwen", "groq"], default=["qwen"]
    )
    parser.add_argument("--retry", action="store_true")
    parser.add_argument(
        "--interval",
        type=float,
        default=6.1,
        help="Minimum seconds between Groq requests",
    )
    args = parser.parse_args()
    asyncio.run(
        main(
            args.arm,
            args.out / args.arm,
            os.environ.pop("GROQ_API_KEY", None),
            args.providers,
            args.retry,
            args.interval,
        )
    )
