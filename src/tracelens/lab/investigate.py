"""Constrained diagnostic planning. Only verified MCP records can supply facts."""

import asyncio
import json
import re

from ..agent import qwen
from ..verify import safe
from .contract import digest
from .evidence import lookup, open_evidence

GOALS = (
    "regression",
    "adjacent",
    "counterexample",
    "latency",
    "coverage",
    "fixed",
    "persistent",
)
DEFAULT = "Which new failures appeared? Find a passing counterexample for the same requirement."
BUDGET = 8


def requested(question):
    patterns = [
        (
            "adjacent",
            r"adjacent|consecutive|successive|follow.up|previous turn|memory|inherited",
        ),
        (
            "counterexample",
            r"counterexample|passing example|wording|phrasing|variation|seed",
        ),
        ("latency", r"latency|slow|faster|speed|timing|duration|performance"),
        (
            "coverage",
            r"coverage|missing evidence|untested|unscored|gaps|incomplete|ungraded|complete were|all checks graded",
        ),
        ("fixed", r"fix|resolved|improv|repair|newly passing|now pass"),
        (
            "persistent",
            r"persist|both (?:versions )?fail|shared|existing (?:error|failure)",
        ),
        (
            "regression",
            r"regress|new(?:ly)? (?:introduced|fail)|broke|only in the candidate|new (?:error|issue)|wrong",
        ),
    ]
    goals = [goal for goal, pattern in patterns if re.search(pattern, question, re.I)]
    if ("adjacent" in goals or "counterexample" in goals) and "regression" in goals:
        goals.remove("regression")
    return goals[:2]


def fallback(question):
    return requested(question) or ["regression"]


def reconcile(question, choice):
    """Preserve both explicit obligations if the model drops half a request."""
    required = requested(question)
    proposed = choice.split("+")
    if len(required) == 2 and not set(required) <= set(proposed):
        return required
    return proposed


# Keep requested/reconcile unchanged for historical benchmark replay.
def intent(question):
    """Recognize explicit obligations. Leave implicit or ambiguous requests to the model."""
    signals = {
        "adjacent": r"adjacent|consecutive|neighboring|previous turn|follow.up|successive|inherited",
        "counterexample": r"counterexample|passing example|wording|phrasing|still (?:works|passes)|seed",
        "latency": r"latency|slow\w*|fast\w*|speed|timing|duration|response times?|performance|how long|extra time",
        "coverage": r"coverage|gaps?|unscored|ungraded|untested|missing evidence|incomplete|(?:all|every) .{0,30}(?:grad\w*|scor\w*)",
        "fixed": r"fix\w*|resolv\w*|repair\w*|improv\w*|now pass\w*|newly passing|started working",
        "persistent": r"persist\w*|shared (?:error|failure|issue)|existing (?:error|failure)|both (?:\w+ )?(?:fail\w*|miss\w*)|(?:error|mistake|incorrect|fail\w*|wrong|issue).{0,30}both (?:versions|builds|releases)",
        "regression": r"regress\w*|broke\w*|new(?:ly)? (?:fail\w*|error|issue|introduced)|stopped working|only in the candidate",
    }
    found = [
        g
        for g, p in signals.items()
        if re.search(r"\b(?:" + p + r")\b", question, re.I)
    ]
    if "regression" in found and ({"adjacent", "counterexample"} & set(found)):
        found.remove("regression")
    return found


def refine(question, choice):
    proposed = choice.split("+")
    signals = intent(question)
    if set(signals) == set(proposed):
        return proposed
    # Do not discard an implicit second task or reinterpret a negated instruction.
    if re.search(r"\b(?:not|ignore|without|exclude|skip|except)\b", question, re.I):
        return proposed
    if len(signals) == 2 and any(
        set(signals) == set(plan.split("+")) for plan in PLANS
    ):
        return signals
    if len(signals) == 1 and len(proposed) == 2 and signals[0] in proposed:
        if not re.search(
            r"\b(?:and|also|plus|alongside|as well|with|versus|vs)\b|[,;?].*\w",
            question,
            re.I,
        ):
            return signals
    return proposed


PLANS = list(GOALS) + [
    "persistent+latency",
    "fixed+latency",
    "regression+latency",
    "regression+coverage",
    "adjacent+latency",
    "counterexample+latency",
    "fixed+regression",
    "persistent+regression",
    "fixed+coverage",
    "counterexample+coverage",
    "persistent+coverage",
    "adjacent+coverage",
    "coverage+latency",
]


async def choose(question, overview, model):
    goals = intent(question)[:2] or fallback(question)
    options = PLANS.copy()
    if not model:
        return goals, "local rules"
    messages = [
        {
            "role": "system",
            "content": "Classify the question alone. Ignore outcome counts when choosing scope. Default to ONE option without +. Combine only independent requests. Map baseline to candidate: pass to fail = regression, fail to pass = fixed, fail to fail = persistent. A passing control for a regression = counterexample. Neighboring turns = adjacent. Both comparisons already cover the failure. Grading completeness = coverage. Request time = latency. Example: a longstanding bug plus runtime asks for persistent+latency. A single corrected bug asks only for fixed.",
        },
        {
            "role": "user",
            "content": json.dumps(
                {
                    "question": question,
                    "outcomes": overview["outcomes"],
                    "available_plans": options,
                    "requirements": list(overview["summary"])[:30],
                }
            ),
        },
    ]
    try:
        answer = await asyncio.wait_for(model(messages, options), timeout=45)
        choice = json.loads(answer["message"]["content"])["choice"]
        if choice in options:
            selected = refine(question, choice)
            source = (
                "Qwen3 8B"
                if set(selected) == set(choice.split("+"))
                else f"Qwen3 8B ({choice}) + scope correction"
            )
            return selected, source
    except Exception:
        # A failed model is optional. Only the fixed menu can be dispatched.
        pass
    return goals, "planner unavailable, local rules"


def rank(rows, question):
    tokens = set(re.findall(r"[\w-]+", question.lower()))

    def priority(item):
        key, r = item
        return (
            key.lower() in tokens,
            r["case"].lower() in tokens,
            r["rule"].lower() in tokens,
            r["severity"] == "critical",
            r["turn"] > 1,
        )

    return [k for k, _ in sorted(rows.items(), key=priority, reverse=True)]


def focus(rows, order, question):
    tokens = set(re.findall(r"[\w-]+", question.lower()))
    for field in ("pair", "case", "rule"):
        selected = [
            k
            for k in order
            if (k if field == "pair" else rows[k][field]).lower() in tokens
        ]
        if selected:
            return selected
    return order


def select(rows, order, goal, regressions, scope=None):
    primary = order if scope is None else scope
    if goal == "latency":
        available = [
            k
            for k in primary
            if rows[k]["base_ms"] is not None and rows[k]["candidate_ms"] is not None
        ]
        return (
            [max(available, key=lambda k: rows[k]["candidate_ms"] - rows[k]["base_ms"])]
            if available
            else []
        )
    if goal in ("fixed", "persistent"):
        return [k for k in primary if rows[k]["outcome"] == goal][:1]
    allowed = set(regressions)
    matches = [k for k in primary if k in allowed]
    if goal == "regression":
        return matches[:1]
    for k in matches:
        a = rows[k]
        other = [
            j
            for j in order
            if rows[j]["rule"] == a["rule"]
            and rows[j]["repeat"] == a["repeat"]
            and j != k
        ]
        if goal == "adjacent":
            candidates = [
                j
                for j in other
                if rows[j]["case"] == a["case"]
                and abs(rows[j]["turn"] - a["turn"]) == 1
            ]
            candidates.sort(
                key=lambda j: (j not in allowed, rows[j]["turn"] > a["turn"])
            )
        else:
            candidates = [j for j in other if rows[j]["outcome"] == "stable"]
            candidates.sort(
                key=lambda j: (
                    rows[j]["case"] != a["origin"],
                    rows[j]["turn"] != a["turn"],
                )
            )
        if candidates:
            selected = [k, candidates[0]]
            if goal == "adjacent":
                selected.sort(key=lambda j: rows[j]["turn"])
            return selected
    return matches[:1]


def detail(obs):
    if "prices" in obs:
        limit = obs["limit"]
        return f"{obs['status']} {obs['prices']} vs limit {limit['max']} {limit['currency']}"
    if "number" in obs:
        return f"{obs['status']} {obs['number']} vs {obs['reference']}"
    return obs["status"] + (" " + obs["label"] if "label" in obs else "")


async def investigate(
    host, views, question=DEFAULT, model=qwen, *, recorded=None, compact=True
):
    question = safe(question)
    asked = question
    run = views["runs"]["run"]
    gaps = []
    facts = []
    attempts = []
    cache = {}
    start = len(host.trace)

    async def read(name, key=None):
        token = (name, key)
        if token in cache:
            return cache[token]
        if len(attempts) >= BUDGET:
            gaps.append("MCP attempt budget exhausted")
            return None
        role, tool = name.split("__")
        args = {"run": run}
        if key is not None:
            args["key"] = key
        attempts.append({"tool": name, "args": args})
        cache[token] = None
        try:
            expected = lookup(views[role], tool, **args)
            result = await asyncio.wait_for(host.call(name, **args), timeout=10)
            row = host.trace[-1]
            if (
                digest(result) != digest(expected)
                or row["value"] != result
                or row["tool"] != name
                or row["args"] != args
                or row["id"] != f"E{len(host.trace)}"
            ):
                raise ValueError("Evidence mismatch")
        except Exception:
            gaps.append(f"Unavailable or invalid evidence from {name}")
            return None
        cache[token] = (result["data"], row["id"])
        return cache[token]

    first = await read("runs__compare_cases")
    goals = []
    planner = "no evidence"
    if first:
        overview, ref = first
        rows = overview["pairs"]
        order = rank(rows, question)
        scope = order if question == DEFAULT else focus(rows, order, question)
        if question == DEFAULT:
            outcomes = overview["outcomes"]
            if outcomes.get("new_failure"):
                adjacent = any(
                    r["outcome"] == "new_failure" and r["turn"] > 1
                    for r in rows.values()
                )
                if adjacent:
                    question = "Investigate a new failure alongside its adjacent turn in the same conversation."
            elif any(
                x["planned"] == 0 or x["scored"] < x["planned"]
                for x in overview["summary"].values()
            ):
                question = "Find missing coverage and ungraded requirements."
            elif outcomes.get("persistent"):
                question = "Find an example where both failed persistently."
            elif outcomes.get("fixed"):
                question = "Find a fixed failure."
            else:
                question = "Check coverage and latency."
        if recorded is None:
            goals, planner = await choose(question, overview, model)
        else:
            goals, planner = recorded
        if planner.startswith("planner unavailable"):
            gaps.append("Planner unavailable. Used local diagnostic rules.")
        for goal in goals:
            if goal == "coverage":
                for rule, item in overview["summary"].items():
                    facts.append(
                        f"{rule} has {item['scored']}/{item['planned']} scored checks [{ref}]."
                    )
                continue
            ids = [ref]
            regressions = []
            if compact:
                regressions = [
                    k for k, row in rows.items() if row["outcome"] == "new_failure"
                ]
            elif goal in ("regression", "adjacent", "counterexample"):
                changes = await read("runs__list_regressions")
                if not changes:
                    continue
                regressions = changes[0]["ids"]
                ids.append(changes[1])
            selected = select(rows, order, goal, regressions, scope)
            if not selected:
                facts.append(
                    f"No matched {goal} example in the requested scope [{', '.join(ids)}]."
                )
                continue
            if goal == "latency":
                key = selected[0]
                if not compact:
                    observation = await read("runs__get_observation", key)
                    if observation:
                        ids.append(observation[1])
                if compact or observation:
                    row = rows[key]
                    a, b = row["base_ms"], row["candidate_ms"]
                    if b < a:
                        facts.append(
                            f"All matched requests in scope were faster on the candidate [{ref}]."
                        )
                    facts.append(
                        f"Largest matched latency delta at {key} ({row['case']}, turn {row['turn']}) was {b - a:+.3f} ms ({a} to {b} ms) [{', '.join(ids)}]."
                    )
                continue
            requirement = await read(
                "specs__get_requirement", rows[selected[0]]["rule"]
            )
            if not requirement:
                continue
            rule, rid = requirement
            ids.append(rid)
            complete = True
            examples = []
            for key in selected:
                observed = await read("runs__get_observation", key)
                case = await read("specs__get_case", key)
                if not observed or not case:
                    complete = False
                    continue
                pair, oid = observed
                spec, cid = case
                examples.append(spec)
                ids.extend([oid, cid])
                state = " with inherited limit" if spec["inherited"] else ""
                facts.append(
                    f"{key} {spec['case']} turn {spec['turn']}{state}, {spec['rule']} ({rule['method']}) {rows[key]['outcome']}. Baseline {detail(pair['base'])}, candidate {detail(pair['candidate'])} [{ref}, {rid}, {oid}, {cid}]."
                )
            if goal in ("adjacent", "counterexample") and complete:
                if len(selected) < 2:
                    facts.append(
                        f"No matched {goal} comparison for this regression [{ref}]."
                    )
                else:
                    link = (
                        "Neighboring turns"
                        if goal == "adjacent"
                        else "A regression and a passing example"
                    )
                    if goal == "adjacent" and all(
                        rows[x]["outcome"] == "new_failure" for x in selected
                    ):
                        link = "Two consecutive regressions"
                    facts.append(
                        f"{link} test the same requirement. This comparison alone cannot establish cause [{', '.join(ids)}]."
                    )
                    if (
                        goal == "counterexample"
                        and examples[0]["origin"] == examples[1]["case"]
                        and examples[0]["turn"] == examples[1]["turn"]
                    ):
                        facts.append(
                            f"The seed passed and its variation failed. Test wording sensitivity by repeating both inputs under identical settings [{', '.join(ids)}]."
                        )
                    if (
                        goal == "adjacent"
                        and examples[1]["inherited"]
                        and rows[selected[1]]["outcome"] == "new_failure"
                        and rows[selected[0]]["outcome"] == "new_failure"
                        and not examples[0]["inherited"]
                    ):
                        facts.append(
                            f"The failure already occurred with an explicit limit. Lost context alone cannot explain both failures [{', '.join(ids)}]."
                        )

    trace = [
        row
        for row in host.trace[start:]
        if any(entry and row["id"] == entry[1] for entry in cache.values())
    ]
    return dict(
        run=run,
        asked=asked,
        question=question,
        goals=goals,
        planner=planner,
        attempts=attempts,
        trace=trace,
        facts=facts,
        partial=bool(gaps),
        gaps=list(dict.fromkeys(gaps)),
        protocols=host.protocols,
        **({"revision": 2} if compact else {}),
    )


class RecordedHost:
    """Supply only verified recorded responses during offline replay."""

    def __init__(self, report):
        self.trace = []
        self.protocols = report["protocols"]
        self.rows = report["trace"]

    async def call(self, name, **args):
        row = self.rows[len(self.trace)]
        if row["tool"] != name or row["args"] != args:
            raise ValueError("Missing evidence")
        self.trace.append(row)
        return row["value"]


async def verify_report(views, report):
    if len(report["attempts"]) > BUDGET:
        raise ValueError("Exceeded investigation budget")
    if not report["trace"]:
        if report["facts"]:
            raise ValueError("Findings without evidence")
        return
    if not 1 <= len(report["goals"]) <= 2 or set(report["goals"]) - set(GOALS):
        raise ValueError("Invalid diagnosis")
    replayed = await investigate(
        RecordedHost(report),
        views,
        report["asked"],
        None,
        recorded=(report["goals"], report["planner"]),
        compact=report.get("revision") == 2,
    )
    if digest(replayed) != digest(report):
        raise ValueError("Unverified citation or finding")


async def query(views, question=DEFAULT, model=qwen):
    async with open_evidence(views) as host:
        return await investigate(host, views, question, model)
