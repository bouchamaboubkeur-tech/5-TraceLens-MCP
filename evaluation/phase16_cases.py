"""Frozen Phase 16 inputs. No evaluation labels are supplied to either model."""

import hashlib
import json
from collections import Counter
from pathlib import Path

from evaluation.reserve16 import reserve

SHA = "34c6b3173373c4a25fbca40d9684c766aba24a2839b4e287d630385d10bb794c"
BASE = "1d5f98f90cfa77f477cf24713fafb70070cdab1f"
OPT = "01f5be30a99a6695338712c4d35c09158d0485d9"
OUT = Path(__file__).parent / "phase16_results"
OUTCOME = {
    "clean": "stable",
    "repair": "fixed",
    "missing": "error",
    "boundary": "new_failure",
    "regression": "new_failure",
    "persistent": "persistent",
}
DECISION = {
    "stable": "pass",
    "fixed": "pass",
    "error": "insufficient evidence",
    "persistent": "hold",
    "new_failure": "hold",
}
# Each entry has one paraphrase per domain. The occurrence is the order in the sealed file.
TASKS = {
    ("clean", 0): (
        "coverage",
        [
            "How much of the price rule did the suite exercise?",
            "Was the retention policy actually checked?",
            "Did every extraction check receive a grade?",
        ],
    ),
    ("clean", 1): (
        "coverage latency",
        [
            "Check the purchase rule coverage and compare response times.",
            "Show the graded fraction alongside the change in waiting time.",
            "Were any checks omitted, and how did processing time change?",
        ],
    ),
    ("missing", 0): (
        "coverage",
        [
            "Is there enough graded evidence for the spending cap?",
            "Which record checks were left ungraded?",
            "How many invoice checks produced comparable answers?",
        ],
    ),
    ("missing", 1): (
        "coverage",
        [
            "Report gaps in paired price evaluations.",
            "How complete is our evidence for the retention rule?",
            "Did we get usable outputs for both sides of every check?",
        ],
    ),
    ("regression", 0): (
        "regression",
        [
            "Give me an example of a purchase check that used to work and now fails.",
            "Which answer got worse in the latest archive build?",
            "What did the new parser break?",
        ],
    ),
    ("regression", 1): (
        "regression latency",
        [
            "Find a newly broken budget check and compare request latency.",
            "Did a previously correct policy answer go wrong and did its duration change?",
            "Which extraction stopped working, and how long did both requests take?",
        ],
    ),
    ("repair", 0): (
        "fixed",
        [
            "Which purchase case was corrected?",
            "Find an answer that went from incorrect to correct.",
            "Did the new parser fix a previously failed check?",
        ],
    ),
    ("repair", 1): (
        "fixed coverage",
        [
            "Which error was resolved and what fraction of checks were scored?",
            "Identify a repaired answer and report coverage.",
            "Show where the new extractor recovered and whether we skipped any checks.",
        ],
    ),
    ("boundary", 0): (
        "regression coverage",
        [
            "Check for new failures at the price limit and account for ungraded tests.",
            "Did the latest policy comparison regress and is our evidence complete?",
            "Show any newly incorrect subtotal along with the test coverage.",
        ],
    ),
    ("persistent", 0): (
        "persistent latency",
        [
            "Which price check failed in both versions and what was its latency change?",
            "Find an error shared across releases and compare how long the queries took.",
            "Show one repeated failure in both parsers alongside the timing difference.",
        ],
    ),
}


def cases():
    path = Path("reports/phase16-reserved.json")
    data = path.read_bytes() if path.exists() else reserve()
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("Wrong reservation")
    counts = Counter()
    for i, item in enumerate(json.loads(data)):
        domain = item["domain"]
        key = (domain, item["condition"])
        spec, questions = TASKS[item["condition"], counts[key]]
        counts[key] += 1
        yield dict(
            **item,
            index=i,
            question=questions[("inventory", "archive", "receipts").index(domain)],
            goals=spec.split(),
        )


def fixture(item):
    import httpx

    from tracelens.lab.contract import Project
    from tracelens.lab.evidence import views
    from tracelens.lab.planning import plan
    from tracelens.lab.release import decide
    from tracelens.lab.runner import execute
    from tracelens.lab.scoring import score

    p = Project(
        purpose="Verify the supplied reference response.",
        max_calls=2,
        targets=[
            dict(id=t, url=f"https://fixture.invalid/{t}", response="answer")
            for t in ("base", "candidate")
        ],
        rules=[
            dict(
                id=item["domain"],
                kind="exact",
                expected=item["expected"],
                source=item["id"],
                description=item["reference"],
                severity="critical",
            )
        ],
        cases=[
            dict(
                id=item["id"],
                category="reserved",
                turns=[dict(prompt=item["prompt"], rules=[item["domain"]])],
            )
        ],
    )

    def respond(req):
        if str(req.url) not in (
            "https://fixture.invalid/base",
            "https://fixture.invalid/candidate",
        ):
            raise AssertionError("Unexpected target")
        if json.loads(req.content)["messages"] != [
            {"role": "user", "content": item["prompt"]}
        ]:
            raise AssertionError("Prompt changed")
        value = item[req.url.path[1:]]
        return (
            httpx.Response(503)
            if value is None
            else httpx.Response(200, json={"answer": value})
        )

    suite = plan(p, 0)
    run = execute(p, suite, httpx.MockTransport(respond))
    run.run = item["id"]
    # Reservation has no clock measurements. Simulated values are for tool selection only.
    for o in run.observations:
        o.id = f"{run.run}-{o.target}"
        o.ms = 100 if o.target == "base" else (110 if item["index"] % 2 else 90)
    results = score(p, suite, run)
    d = decide(p, suite, run)
    return views(p, suite, run, results), d, results["changes"][0]
