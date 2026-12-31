"""Deterministic release rules over verified observations, independent of the planner."""

from decimal import Decimal
from statistics import median

from .contract import Suite, digest, uid
from .runner import execute
from .scoring import score
from .storage import checkpoint, read, recover, save


def decide(p, s, run):
    try:
        results = score(p, s, run)
    except ValueError:
        return dict(
            decision="INSUFFICIENT EVIDENCE",
            blocked=[],
            gaps=["Run identity or comparison integrity failed"],
            summary={},
        )
    required = {r.id for r in p.rules if r.kind != "explore"}
    summary = {
        k: dict(planned=0, scored=0, new=0, fixed=0, persistent=0)
        for k in sorted(required)
    }
    gaps = []
    blocks = []
    matched = []
    failures = []
    comparable = {"stable", "new_failure", "persistent", "fixed"}
    for i, item in enumerate(results["changes"], 1):
        a, b = item["base"], item["candidate"]
        if b["rule"] not in required:
            continue
        row = summary[b["rule"]]
        row["planned"] += 1
        if item["outcome"] not in comparable:
            continue
        row["scored"] += 1
        if item["outcome"] != "stable":
            row["new" if item["outcome"] == "new_failure" else item["outcome"]] += 1
        ref = f"P{i}"
        if item["outcome"] == "new_failure":
            failures.append(ref)
        if b["severity"] == "critical" and b["status"] == "fail":
            blocks.append(f"Critical {b['rule']} violation [{ref}]")
        matched.append((a["evidence"], b["evidence"], b["status"]))
    if not required:
        gaps.append("No trusted checks")
    for rule, row in summary.items():
        if not row["planned"] or row["scored"] != row["planned"]:
            gaps.append(f"{rule} has {row['scored']}/{row['planned']} verified pairs")
    if run.state != "completed":
        gaps.append(f"Run is {run.state}")
    if len(failures) > p.policy.max_new_failures:
        blocks.append(
            f"{len(failures)} new failures exceed allowance {p.policy.max_new_failures} [{', '.join(failures[:5])}]"
        )
    rate = (
        sum(status == "pass" for _, _, status in matched) / len(matched)
        if matched
        else None
    )
    if rate is not None and rate < p.policy.min_pass_rate:
        blocks.append(
            f"Pass rate {rate:.1%} below {p.policy.min_pass_rate:.1%} [scores.json]"
        )
    times = {o.id: o.ms for o in run.observations if not o.error}
    # Count a request once even if multiple rules apply.
    ids = set((a, b) for a, b, _ in matched)
    latency = [
        median(times[pair[i]] for pair in ids) if ids else None for i in range(2)
    ]
    if (
        p.policy.max_median_ms is not None
        and latency[1] is not None
        and latency[1] > p.policy.max_median_ms
    ):
        blocks.append(
            f"Candidate median exceeds {p.policy.max_median_ms} ms [manifest.json]"
        )
    verdict = "HOLD" if blocks else "INSUFFICIENT EVIDENCE" if gaps else "PASS"
    return dict(
        decision=verdict,
        run=run.run,
        targets=run.targets,
        policy=p.policy.model_dump(),
        blocked=blocks,
        gaps=gaps,
        summary=summary,
        paired_checks=len(matched),
        candidate_rate=rate,
        median_ms=latency,
        scope=s.checksum,
    )


def experiment(p, s, run, results):
    """Prefer a controlled reminder, otherwise retest a discordant seed and variant."""
    for i, item in enumerate(results["changes"], 1):
        b = item["candidate"]
        if (
            item["outcome"] != "new_failure"
            or b["method"] != "catalog"
            or b["turn"] < 2
        ):
            continue
        case = next(c for c in s.cases if c.id == b["case"])
        turns = case.turns[: b["turn"]]
        if turns[-1].limit is not None:
            continue
        limit = b["expected"]["max"]
        text = turns[-1].prompt + f" Keep the budget at most {limit} {p.currency}."
        if len(text) > 2000:
            continue
        turns[-1] = turns[-1].model_copy(update=dict(prompt=text, limit=limit))
        variant = case.model_copy(
            update=dict(id="reminder", category="reminder", turns=turns, origin=case.id)
        )
        data = dict(
            version=1,
            experiment=uid(),
            project=p.fingerprint,
            cases=[variant.model_dump()],
            generation=dict(
                source=f"P{i}",
                parent=run.run,
                question="Does an explicit limit reminder change the result?",
                rule=b["rule"],
                turn=b["turn"],
            ),
        )
        return Suite(**data, checksum=digest(data))

    cases = {c.id: c for c in s.cases}
    stable = {
        (
            c["candidate"]["case"],
            c["candidate"]["turn"],
            c["candidate"]["repeat"],
            c["candidate"]["rule"],
        )
        for c in results["changes"]
        if c["outcome"] == "stable"
    }
    for i, item in enumerate(results["changes"], 1):
        if item["outcome"] != "new_failure":
            continue
        b = item["candidate"]
        variant = cases[b["case"]]
        key = (variant.origin, b["turn"], b["repeat"], b["rule"])
        if key not in stable:
            continue
        data = dict(
            version=1,
            experiment=uid(),
            project=p.fingerprint,
            cases=[cases[variant.origin].model_dump(), variant.model_dump()],
            generation=dict(
                source=f"P{i}",
                parent=run.run,
                question="Does the seed and variation difference recur?",
                rule=b["rule"],
                turn=b["turn"],
                contrast=True,
            ),
        )
        return Suite(**data, checksum=digest(data))


def follow_project(p, run):
    left = p.max_calls - len(run.observations)
    budget = Decimal(str(p.max_cost)) - sum(
        Decimal(str(o.cost)) for o in run.observations
    )
    if left <= 0 or budget < 0:
        return None
    return p.model_copy(update=dict(max_calls=left, max_cost=float(budget), retries=0))


def follow(p, s, run, results, folder, transport=None):
    if run.state != "completed":
        return "Primary run incomplete"
    q = follow_project(p, run)
    suite_path = folder / "suite.json"
    manifest = folder / "manifest.json"
    probe = (
        read(Suite, suite_path)
        if suite_path.exists()
        else experiment(p, s, run, results)
    )
    if not probe:
        return "No inherited budget failure or discordant seed and variation to retest"
    if probe.generation["parent"] != run.run:
        raise ValueError("Different follow-up parent")
    count = sum(len(c.turns) for c in probe.cases) * p.repeats
    if (
        q is None
        or count * 2 > q.max_calls
        or count * sum(Decimal(str(t.cost_per_call)) for t in p.targets)
        > Decimal(str(q.max_cost))
    ):
        return "Remaining budget cannot cover both follow-up versions"
    save(suite_path, probe.model_dump())
    previous = recover(manifest)
    extra = execute(
        q,
        probe,
        transport,
        resume=previous,
        checkpoint=lambda r: checkpoint(manifest, r),
    )
    scored = score(q, probe, extra)
    save(folder / "scores.json", scored)
    return describe_probe(probe, scored)


def describe_probe(probe, scored):
    g = probe.generation
    if g.get("contrast"):
        outcomes = [
            x["outcome"]
            for x in scored["changes"]
            if x["candidate"]["turn"] == g["turn"]
            and x["candidate"]["rule"] == g["rule"]
        ]
        n = len(outcomes) // 2
        return f"Retest of {g['source']} produced seed outcomes {outcomes[:n]} and variation outcomes {outcomes[n:]} [followup/scores.json]. One diagnostic round completed. Original score unchanged."
    states = [
        x["candidate"]["status"]
        for x in scored["changes"]
        if x["candidate"]["turn"] == g["turn"] and x["candidate"]["rule"] == g["rule"]
    ]
    return f"Reminder retest of {g['source']} produced candidate grades {', '.join(states)} [followup/scores.json]. One diagnostic round completed. Original score unchanged."


def brief(decision, investigation, stop):
    rows = [
        f"# {decision['decision']} · {' vs '.join(decision['targets'])}",
        f"Run {decision['run']} · {decision['paired_checks']} verified paired checks",
        "## Release evidence",
        *decision["blocked"],
        *decision["gaps"],
    ]
    for k, item in decision["summary"].items():
        rows.append(
            f"{k} · {item['scored']}/{item['planned']} scored, {item['new']} new failures, {item['fixed']} fixes, {item['persistent']} persistent [scores.json]"
        )
    a, b = decision["median_ms"]
    if a is not None:
        rows.append(f"Matched median latency {a:.2f} to {b:.2f} ms [manifest.json].")
    rows.extend(
        [
            "## MCP investigation",
            *investigation["facts"],
            *investigation["gaps"],
            "## Stopping condition",
            stop,
            "## Interpretation",
        ]
    )
    if decision["decision"] == "HOLD":
        rows.append(
            "A changed requirement check or threshold blocks release. Compare the affected requests under one controlled change before attributing a cause."
        )
    elif decision["decision"] == "PASS":
        rows.append(
            "Configured gates passed for this suite only. Check untested requirements before expanding scope."
        )
    else:
        rows.append(
            "Restore missing evidence or define trusted checks before making a release decision."
        )
    return "\n\n".join(rows) + "\n"
