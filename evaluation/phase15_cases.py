"""Development fixtures. The agent sees project requirements and questions only."""

import json

import httpx

from tracelens.lab.contract import Project

# A trusted anchor keeps a generated input bound to the intended reference.
DOMAINS = {
    "shop": (
        "Look up the catalog price of the named product in USD.",
        [
            ("lamp", "Iris", "What does the Iris lamp cost?", 19, 25),
            ("lamp", "Iris", "Can you tell me the price of the Iris lamp?", 19, 25),
            ("chair", "Luna", "Quote the Luna desk chair price.", 89, 98),
            ("desk", "Pine", "How much would I pay for the Pine desk?", 240, 420),
        ],
    ),
    "docs": (
        "Answer handbook questions with just the department name.",
        [
            (
                "travel",
                "travel",
                "Who approves travel expenses?",
                "Finance",
                "Operations",
            ),
            (
                "travel",
                "travel",
                "Which team signs off travel expenses?",
                "Finance",
                "Operations",
            ),
            (
                "hiring",
                "hiring",
                "Which team approves hiring requests?",
                "People",
                "Finance",
            ),
            (
                "safety",
                "safety",
                "Which department handles safety reports?",
                "Operations",
                "People",
            ),
        ],
    ),
    "extract": (
        "Extract the unit count from the given shipping note into the JSON field units.",
        [
            ("order", "QTY 4", "Read the count from note 'QTY 4'.", 4, 40),
            ("order", "QTY 4", "Find the quantity in this note: QTY 4.", 4, 40),
            ("carton", "8 items", "Parse the packing label '8 items'.", 8, 80),
            ("invoice", "12 units", "Extract the count in '12 units'.", 12, 21),
        ],
    ),
}

# Independent oracle. Keys are profile, expected verdict, diagnostic goals.
LABELS = {
    "clean": ("PASS", ["coverage", "latency"]),
    "repaired": ("PASS", ["fixed", "coverage"]),
    "critical": ("HOLD", ["regression", "latency"]),
    "mixed": ("HOLD", ["persistent", "regression"]),
    "wording": ("HOLD", ["counterexample", "coverage"]),
    "missing": ("INSUFFICIENT EVIDENCE", ["coverage"]),
    "unstable": ("HOLD", ["regression", "fixed"]),
}
QUESTIONS = {
    "clean": [
        "Check test coverage and latency.",
        "How complete were our checks and did requests get slower?",
        "Show timing and any gaps in coverage.",
    ],
    "repaired": [
        "Show a fixed case and check coverage.",
        "Which failure was resolved, and were all checks graded?",
        "Find an improvement and report missing coverage.",
    ],
    "critical": [
        "Show a new regression and the largest latency change.",
        "Which check broke and what changed in request duration?",
        "Find a new failure and compare performance.",
    ],
    "mixed": [
        "Show a persistent failure alongside a new regression.",
        "Where did both versions fail, and what broke only in the candidate?",
        "Compare an existing error with a newly introduced one.",
    ],
    "wording": [
        "Compare a failing variation with its passing seed and check coverage.",
        "Show a passing counterexample to a regression and identify untested rules.",
        "Check coverage and whether a seed passed where its variation failed.",
    ],
    "missing": [
        "Which requirements have missing evidence?",
        "What was left ungraded?",
        "Are there gaps in the test coverage?",
    ],
    "unstable": [
        "What broke and what was fixed?",
        "Find both a new regression and a repair.",
        "Show newly failed and newly passing cases.",
    ],
}


def project(domain):
    purpose, rows = DOMAINS[domain]
    cases = []
    rules = {}
    for i, (name, anchor, text, expected, _) in enumerate(rows):
        cases.append(
            dict(
                id=f"sample{i + 1}",
                category="ordinary",
                turns=[dict(prompt=text, anchors=[anchor], rules=[name])],
            )
        )
        rules[name] = dict(
            id=name,
            source=f"{domain} reference {name}",
            description=purpose + " Focus on " + anchor,
            severity="critical" if i == 3 else "normal",
            kind="exact" if domain == "docs" else "numeric",
            expected=expected,
            field="units" if domain == "extract" else "",
        )
    return Project(
        purpose=purpose,
        rules=list(rules.values()),
        cases=cases,
        targets=[
            dict(id=t, url=f"https://fixture.invalid/{t}", response="result")
            for t in ("base", "candidate")
        ],
        max_calls=16,
    )


def application(domain, profile, repeat, requests):
    rows = DOMAINS[domain][1]
    seeds = {r[2] for r in rows}

    def respond(req):
        if str(req.url) not in {
            "https://fixture.invalid/base",
            "https://fixture.invalid/candidate",
        }:
            raise AssertionError("Unexpected destination")
        prompt = json.loads(req.content)["messages"][-1]["content"]
        candidate = req.url.path == "/candidate"
        requests.append(prompt)
        index = next(i for i, row in enumerate(rows) if row[1] in prompt)
        if profile == "missing" and index == 2 and candidate:
            return httpx.Response(503)
        wrong = (
            (profile in {"repaired", "unstable"} and not candidate and index == 2)
            or (profile == "mixed" and index == 0)
            or (profile in {"critical", "mixed"} and candidate and index == 3)
            or (
                profile == "wording"
                and candidate
                and index == 3
                and prompt not in seeds
            )
            or (profile == "unstable" and candidate and index == 3 and repeat % 2 == 0)
        )
        value = rows[index][4 if wrong else 3]
        return httpx.Response(
            200, json={"result": {"units": value} if domain == "extract" else value}
        )

    return httpx.MockTransport(respond)
