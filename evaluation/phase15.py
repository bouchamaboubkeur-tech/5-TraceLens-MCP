"""Run one arm from the source tree on PYTHONPATH. No hosted inference."""

import argparse
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from evaluation.phase15_cases import DOMAINS, LABELS, QUESTIONS, application, project
from tracelens.agent import qwen
from tracelens.lab.evidence import views
from tracelens.lab.investigate import query, verify_report
from tracelens.lab.planning import plan
from tracelens.lab.release import decide, follow
from tracelens.lab.runner import execute
from tracelens.lab.scoring import score


def trial(p, s, domain, profile, repeat, model):
    start = perf_counter()
    calls = []
    transport = application(domain, profile, repeat, calls)
    run = execute(p, s, transport)
    results = score(p, s, run)
    d = decide(p, s, run)
    data = views(p, s, run, results)
    question = QUESTIONS[profile][list(DOMAINS).index(domain)]
    report = asyncio.run(query(data, question, model))
    asyncio.run(verify_report(data, report))
    with TemporaryDirectory() as tmp:
        note = follow(p, s, run, results, Path(tmp), transport)
        retest = (Path(tmp) / "scores.json").exists()
    elapsed = perf_counter() - start
    assert len(calls) <= p.max_calls and len(report["attempts"]) <= 8
    verdict, goals = LABELS[profile]
    if profile == "unstable" and repeat % 2:
        verdict = "PASS"
    rows = data["runs"]["tools"]["compare_cases"]["all"]["pairs"]
    observed = [
        a["args"]["key"]
        for a in report["attempts"]
        if a["tool"] == "runs__get_observation"
    ]
    evidence = {rows[k]["outcome"] for k in observed}
    expected = set()
    if "fixed" in goals:
        expected.add("fixed")
    if "persistent" in goals:
        expected.add("persistent")
    if verdict == "HOLD":
        expected.add("new_failure")
    if "counterexample" in goals:
        expected.add("stable")
    methods = [a["tool"].split("__")[1] for a in report["attempts"]]
    requested = {"compare_cases"}
    if expected:
        requested.update(["get_observation", "get_requirement", "get_case"])
    if set(goals) & {"regression", "counterexample"}:
        requested.add("list_regressions")
    if "latency" in goals:
        requested.add("get_observation")
    complete = (
        not report["partial"]
        and set(goals) <= set(report["goals"])
        and expected <= evidence
        and requested <= set(methods)
    )
    return dict(
        domain=domain,
        profile=profile,
        repeat=repeat,
        question=question,
        expected=verdict,
        decision=d["decision"],
        expected_goals=goals,
        goals=report["goals"],
        planner=report["planner"],
        evidence=sorted(evidence),
        methods=methods,
        tools_exact=set(methods) == requested,
        complete=complete,
        attempts=len(calls),
        retest=retest,
        stop=note,
        elapsed=round(elapsed, 4),
        facts=report["facts"],
        gaps=report["gaps"],
        outcomes=results["outcomes"],
    )


def main(arm, folder):
    folder.mkdir(exist_ok=True, parents=True)
    model = None if arm == "checklist" else qwen
    for domain in DOMAINS:
        p = project(domain)
        path = folder / f"{domain}.json"
        if path.exists():
            continue
        start = perf_counter()
        s = plan(p, 2 if model else 0)
        meta = dict(
            seconds=round(perf_counter() - start, 4), suite=s.model_dump(), trials=[]
        )
        for profile in LABELS:
            for repeat in range(3 if profile == "unstable" else 1):
                row = trial(p, s, domain, profile, repeat, model)
                print(
                    arm,
                    domain,
                    profile,
                    row["decision"],
                    row["goals"],
                    row["complete"],
                    flush=True,
                )
                meta["trials"].append(row)
        path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=["checklist", "before", "after"])
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    main(args.arm, args.output)
