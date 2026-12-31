"""Frozen Phase 7.5 question set. The host sees only synthetic measurements."""

from dataclasses import dataclass

from .replay import Replay


@dataclass(frozen=True)
class Investigation:
    id: str
    family: str
    question: str
    required: str
    snapshot: int


# A snapshot is shared across multiple questions. No question or gold label
# is passed to the replay transport.
BANK = {
    "direction": [
        (
            0,
            "fixed",
            "Which previously incorrect assertion now agrees with the reference?",
        ),
        (1, "shared", "Pinpoint the defect we inherited unchanged from the baseline."),
        (2, "new", "Locate the discrepancy absent in the old build but present today."),
        (3, "fixed", "What was repaired between the original and the replacement?"),
    ],
    "performance": [
        (
            4,
            "timing",
            "For each release, give the worst round trip and its model processing portion.",
        ),
        (
            0,
            "timing",
            "At the long end of each run, how much time did the user spend waiting versus the model computing?",
        ),
        (1, "timing", "List the retry count for each version's longest request."),
        (
            5,
            "timing",
            "Which build had the higher peak response time and what were the two inference durations?",
        ),
    ],
    "combined": [
        (
            2,
            "new+timing",
            "Identify the regression and contrast the two worst response times.",
        ),
        (
            0,
            "fixed+timing",
            "What did we fix, and how did the slowest requests compare?",
        ),
        (
            3,
            "shared+timing",
            "Find the failure common to both releases and compare their maximum user wait.",
        ),
        (
            1,
            "new+timing",
            "Pair the newly incorrect assertion with a comparison of the longest processing delays.",
        ),
    ],
    "continuity": [
        (
            2,
            "new+next",
            "Check two successive turns for the same newly introduced error.",
        ),
        (
            4,
            "new+next",
            "Was the new anomaly still there one message later? Show the evidence from both messages.",
        ),
        (2, "new", "Report just the first new discrepancy. Skip later repetitions."),
        (
            4,
            "shared",
            "Which anomaly was already present before this release and remains today?",
        ),
    ],
    "exclusions": [
        (0, "fixed", "Leave response speed aside. Which failure no longer occurs?"),
        (
            1,
            "timing",
            "Ignore the newly broken assertion. Compare only the maximum delay in each release.",
        ),
        (
            3,
            "shared",
            "Skip the fixes and show only the mismatch that survived the upgrade.",
        ),
        (5, "fixed", "Do not compare latency. Which earlier error has vanished?"),
    ],
    "two_changes": [
        (
            0,
            "new+fixed",
            "Contrast an issue that first appeared with one the update eliminated.",
        ),
        (
            1,
            "new+shared",
            "Show the introduced defect alongside the one that never went away.",
        ),
        (
            3,
            "fixed+shared",
            "Which old error was corrected and which old error still occurs?",
        ),
        (
            5,
            "fixed+shared",
            "Separate the repaired assertion from the unresolved one. Include evidence for each.",
        ),
    ],
}
FRESH = tuple(
    Investigation(f"{family}-{n}", family, q, required, snapshot)
    for family, rows in BANK.items()
    for n, (snapshot, required, q) in enumerate(rows, 1)
)


class Inventory(Replay):
    """Six stock reconciliation snapshots, including partial fixes and repeated errors."""

    def __init__(self, index):
        super().__init__(
            ("linen", "cobalt", "birch", "mango", "slate", "coral")[index],
            5,
            "clean",
            ("-", "compare_once", "-", "changes_once", "-", "-")[index],
        )
        self.index = index
        self.a = 935 + index * 17
        self.b = self.a + (-85 if index % 2 else 123)

        def issues(*turns):
            return [[self.entity, t, "active claims"] for t in turns]

        self.groups = {
            "added": issues(5, 6)
            if index in (2, 4)
            else issues()
            if index == 5
            else issues(5),
            "resolved": issues() if index == 4 else issues(2),
            "persistent": issues(3),
        }

    def resolve(self, name, args):
        if name not in ("expected_state", "inspect_turn"):
            return super().resolve(name, args)
        t = args["turn"]
        if args["case"] != self.entity or t not in (2, 3, 5, 6):
            raise ValueError("Unknown observation")
        units = 30 + 7 * self.index + min(t, 5)

        def record(value):
            return [[self.entity, "stock", value, "units"], "fact", "active"]

        if name == "expected_state":
            return {"expected": [{"claim": record(units)}]}
        category = "resolved" if args["run"] == "v2" else "added"
        if [self.entity, t, "active claims"] not in self.groups[category] + self.groups[
            "persistent"
        ]:
            return {"issues": []}
        return {
            "issues": [
                dict(
                    case=self.entity,
                    mode="replay",
                    turn=t,
                    kind="active claims",
                    observed=[record(units + 4)],
                )
            ]
        }


def grade(case, report):
    labels = {
        "claim:v2:2": "fixed",
        "claim:v3:3": "shared",
        "claim:v3:5": "new",
        "claim:v3:6": "next",
    }
    got = set()
    invalid = []
    for key, text in report.facts.items():
        if key.startswith("claim:"):
            _, run, entity, t = key.split(":")
            got.add(labels[f"claim:{run}:{t}"])
            amount = 30 + 7 * case.snapshot + min(int(t), 5)
            if (
                f"stock {amount + 4} units" not in text
                or f"stock {amount} units" not in text
            ):
                invalid.append("value")
    if {"time:v2", "time:v3", "time:contrast"} <= report.facts.keys():
        got.add("timing")
    required = set(case.required.split("+"))
    if "next" in required and not any(k.startswith("repeated:") for k in report.facts):
        invalid.append("continuity")
    if report.decision != ("pass" if case.snapshot == 5 else "hold"):
        invalid.append("decision")
    if (
        report.attempts > 8
        or report.partial
        or report.errors
        and any(not e.startswith("retry ") for e in report.errors)
    ):
        invalid.append("execution")
    return dict(
        ok=required <= got and not invalid,
        exact=required == got and not invalid,
        missing=sorted(required - got),
        extra=sorted(got - required),
        violations=invalid,
    )
