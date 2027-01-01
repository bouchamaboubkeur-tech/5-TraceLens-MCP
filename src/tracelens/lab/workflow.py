"""Autonomous execution and offline decision verification."""

import asyncio
import json
from pathlib import Path

from ..agent import qwen
from .contract import Manifest, Project, Suite, digest, uid
from .evidence import views
from .investigate import BUDGET, DEFAULT, query, verify_report
from .planning import plan
from .release import brief, decide, describe_probe, follow
from .runner import execute, quote
from .scoring import score
from .storage import checkpoint, load, read, recover, save, seal, verify_files


def diagnose(p, s, r, scores, question, model):
    data = views(p, s, r, scores)
    try:
        return asyncio.run(query(data, question, model))
    except (OSError, TimeoutError, ExceptionGroup):
        return dict(
            run=r.run,
            partial=True,
            gaps=["MCP session unavailable"],
            trace=[],
            facts=[],
            attempts=[],
            goals=[],
            planner="unavailable",
        )


def evaluate(
    config,
    *,
    suite=None,
    generate=None,
    folder=None,
    question=DEFAULT,
    rules_only=False,
    follow_up=False,
    judge=False,
    dry_run=False,
    transport=None,
    model=qwen,
    root=Path("reports"),
):
    p = read(Project, config)
    old = None
    if folder:
        if dry_run:
            raise ValueError("Resume cannot be combined with dry-run")
        if (folder / "index.json").exists():
            previous = read(Manifest, folder / "manifest.json")
            if previous.state == "completed":
                raise ValueError("Completed run. Use replay.")
            verify_files(folder)
        saved = read(Project, folder / "project.json")
        excluded = {"max_calls", "max_cost"}
        if p.model_dump(exclude=excluded) != saved.model_dump(exclude=excluded):
            raise ValueError("Resume requires original project and targets")
        if p.max_calls < saved.max_calls or p.max_cost < saved.max_cost:
            raise ValueError("Cannot reduce existing budget")
        options = load(folder / "options.json")
        s = read(Suite, folder / "suite.json")
        old = recover(folder / "manifest.json")
        if old is None or old.run != folder.name:
            raise ValueError("No matching checkpoint")
        if (folder / "index.json").exists():
            (folder / "index.json").replace(folder / "prior-index.json")
    else:
        if suite and generate:
            raise ValueError("Choose a frozen suite or generation")
        if rules_only and (generate or judge):
            raise ValueError("Rules-only excludes generation and rubric judging")
        count = generate if generate is not None else (0 if rules_only else 2)
        s = read(Suite, suite) if suite else plan(p, count)
        s.validate_for(p)
        if dry_run:
            print(
                json.dumps(
                    {"generation": s.generation, **quote(p, s), "follow_up": follow_up},
                    indent=2,
                )
            )
            return
        from ..verify import safe

        options = dict(
            question=safe(question),
            rules_only=rules_only,
            follow_up=follow_up,
            judge=judge,
        )
        folder = root / uid()
        folder.mkdir(parents=True)
        save(folder / "suite.json", s.model_dump())
        save(folder / "options.json", options)
    print(folder, flush=True)
    save(folder / "project.json", p.model_dump())

    def persist(r):
        r.run = folder.name
        checkpoint(folder / "manifest.json", r)

    r = execute(p, s, transport, resume=old, checkpoint=persist)
    scores = score(p, s, r, judge=options["judge"])
    save(folder / "scores.json", scores)
    decision = decide(p, s, r)
    report = diagnose(
        p,
        s,
        r,
        score(p, s, r) if options["judge"] else scores,
        options["question"],
        None if options["rules_only"] else model,
    )
    save(folder / "investigation.json", report)
    if options["follow_up"]:
        stop = follow(p, s, r, scores, folder / "followup", transport)
    elif r.state != "completed":
        stop = "Execution interrupted or budget exhausted. Resume with the original project."
    else:
        stop = "Frozen suite completed. No additional application calls enabled."
    decision["stop"] = stop
    save(folder / "decision.json", decision)
    (folder / "brief.md").write_text(brief(decision, report, stop), encoding="utf8")
    seal(folder)
    return folder


def inputs(folder, config=None):
    if (folder / "index.json").exists():
        verify_files(folder)
    p = read(Project, config or folder / "project.json")
    s = read(Suite, folder / "suite.json")
    r = read(Manifest, folder / "manifest.json")
    result = score(p, s, r)
    return p, s, r, result


def ask(folder, question, config=None, rules_only=False):
    p, s, r, scores = inputs(folder, config)
    result = diagnose(p, s, r, scores, question, None if rules_only else qwen)
    path = Path("reports") / "questions" / f"{uid()}.json"
    save(path, result)
    print(path)
    return result


def replay(folder):
    return verified_snapshot(folder)[0]


def verified_snapshot(folder):
    """No transport, subprocess, credentials or model required."""
    verify_files(folder)
    p, s, r, scores = inputs(folder)
    decision = decide(p, s, r)
    saved = load(folder / "decision.json")
    decision["stop"] = saved["stop"]
    if digest(decision) != digest(saved):
        raise ValueError("Decision differs from recomputed evidence")
    inv = load(folder / "investigation.json")
    data = views(p, s, r, scores)
    if inv["run"] != r.run or len(inv["attempts"]) > BUDGET:
        raise ValueError("Investigation mismatch")
    asyncio.run(verify_report(data, inv))
    if brief(decision, inv, decision["stop"]) != (folder / "brief.md").read_text(
        encoding="utf8"
    ):
        raise ValueError("Brief does not match verified evidence")
    if (folder / "followup" / "manifest.json").exists():
        probe = read(Suite, folder / "followup" / "suite.json")
        extra = read(Manifest, folder / "followup" / "manifest.json")
        if (
            probe.generation["parent"] != r.run
            or describe_probe(probe, score(p, probe, extra)) != decision["stop"]
        ):
            raise ValueError("Follow-up differs from evidence")
    return decision, p, s, r, scores, inv
