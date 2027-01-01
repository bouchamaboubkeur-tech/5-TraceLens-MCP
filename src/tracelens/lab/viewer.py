"""Produce a local, network-free dashboard from verified application evaluations."""

import base64
import hashlib
import json
import os
import webbrowser
from pathlib import Path

from .contract import uid
from .release import brief
from .workflow import verified_snapshot

ASSETS = Path(__file__).with_name("dashboard")


def snapshot(folder):
    """Project only the run information required by the viewer, never target settings."""
    try:
        decision, project, suite, run, scores, investigation = verified_snapshot(folder)
    except (
        ValueError,
        KeyError,
        OSError,
        TypeError,
        IndexError,
        AttributeError,
    ) as exc:
        raise ValueError(
            f"Cannot verify {folder}. Use an intact evaluation folder containing index.json."
        ) from exc
    cases = {c.id: c for c in suite.cases}
    rules = {r.id: r.description for r in project.rules}
    observations = {o.id: o for o in run.observations}
    pairs = []
    for i, change in enumerate(scores["changes"], 1):
        grade = change["base"]
        case = cases[grade["case"]]
        pair = dict(
            id=f"P{i}",
            prompt=case.turns[grade["turn"] - 1].prompt,
            category=case.category,
            origin=case.origin,
            requirement=rules[grade["rule"]],
            outcome=change["outcome"],
        )
        for side in ("base", "candidate"):
            info = change[side]
            obs = observations.get(info["evidence"])
            pair[side] = dict(
                **info,
                answer=obs.answer if obs else None,
                error=obs.error if obs else None,
                ms=obs.ms if obs else None,
            )
        pairs.append(pair)
    return dict(
        decision=decision,
        pairs=pairs,
        investigation=investigation,
        brief=brief(decision, investigation, decision["stop"]),
        generated=suite.generation.get("accepted", 0),
        summary={
            k: scores[k]
            for k in (
                "planned_pairs",
                "scored_pairs",
                "outcomes",
                "base_passes",
                "candidate_passes",
            )
        },
    )


def render(runs):
    script = (ASSETS / "app.js").read_text(encoding="utf8")
    style = (ASSETS / "style.css").read_text(encoding="utf8")
    checksum = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    data = json.dumps(runs, allow_nan=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{checksum}'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TraceLens · Evaluation report</title><style>{style}</style></head>
<body><header></header><main></main><dialog aria-labelledby="modal-title"></dialog>
<noscript>Enable JavaScript locally to review this report.</noscript>
<script type="application/json" id="data">{data}</script><script>{script}</script></body></html>"""


def show(folders, out=None):
    if not folders:
        latest = max(
            Path("reports").glob("*/index.json"),
            key=lambda f: f.stat().st_mtime_ns,
            default=None,
        )
        if latest is None:
            raise ValueError("No saved evaluations. Try tracelens demo --view first.")
        folders = [latest.parent]
    html = render([snapshot(folder) for folder in folders])
    path = out or Path("reports") / "views" / f"{uid()}.html"
    if path.suffix.lower() != ".html":
        raise ValueError("Choose a .html output file.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(
        path,
        "x",
        encoding="utf8",
        newline="\n",
        opener=lambda name, flags: os.open(name, flags, 0o600),
    ) as file:
        file.write(html)
    print(f"Local report saved to {path.resolve()}")
    print("Contains prompts, answers and tool evidence. Review before sharing.")
    if out is None and not webbrowser.open(path.resolve().as_uri()):
        print("Open the saved HTML file in your browser.")
