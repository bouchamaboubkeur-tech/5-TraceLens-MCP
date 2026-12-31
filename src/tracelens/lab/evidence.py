"""Project one validated run into separate, read-only MCP views."""

import json
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from ..host import connect

TOOLS = {
    "runs": {"compare_cases", "list_regressions", "get_observation"},
    "specs": {"get_requirement", "get_case"},
}


def views(project, suite, run, scores):
    rows = {}
    observations = {}
    cases = {c.id: c for c in suite.cases}
    rules = {r.id: r for r in project.rules}
    times = {o.id: o.ms for o in run.observations if not o.error}
    summaries = {
        key: dict(planned=0, scored=0, new=0, fixed=0, persistent=0) for key in rules
    }
    specs = {}
    for index, change in enumerate(scores["changes"], 1):
        key = f"P{index}"
        a, b = change["base"], change["candidate"]
        case = cases[b["case"]]
        summary = summaries[b["rule"]]
        summary["planned"] += 1
        status = change["outcome"]
        if status in {"stable", "fixed", "persistent", "new_failure"}:
            summary["scored"] += 1
        if status in {"fixed", "persistent", "new_failure"}:
            summary["new" if status == "new_failure" else status] += 1
        rows[key] = dict(
            case=case.id,
            origin=case.origin,
            turn=b["turn"],
            repeat=b["repeat"],
            rule=b["rule"],
            severity=b["severity"],
            outcome=status,
            base_ms=times.get(a["evidence"]),
            candidate_ms=times.get(b["evidence"]),
        )
        # No raw response text in tool descriptions, model context or MCP output.
        observations[key] = {
            role: {k: g[k] for k in ("target", "evidence", "status", "method")}
            for role, g in (("base", a), ("candidate", b))
        }
        rule = rules[b["rule"]]
        for role, g in (("base", a), ("candidate", b)):
            value = g["observed"]
            result = observations[key][role]
            if rule.kind == "catalog" and isinstance(value, dict):
                result["prices"] = {
                    k: v for k, v in value.items() if k in project.catalog
                }
                result["limit"] = g["expected"]
            elif rule.kind == "numeric" and type(value) in (float, int):
                result["number"] = value
                result["reference"] = g["expected"]
            elif rule.kind in {"exact", "member"} and isinstance(value, str):
                # Render recognized labels only, never arbitrary returned prose.
                labels = [r.expected for r in rules.values() if r.kind == "exact"]
                if rule.kind == "member":
                    labels.extend(rule.expected)
                if value in labels and value.isidentifier() and len(value) <= 40:
                    result["label"] = value
        specs[key] = dict(
            case=case.id,
            turn=b["turn"],
            rule=b["rule"],
            origin=case.origin,
            inherited=case.turns[b["turn"] - 1].limit is None
            and any(t.limit is not None for t in case.turns[: b["turn"] - 1]),
            category=case.category,
        )
    overview = dict(
        summary=summaries,
        metrics=scores["metrics"],
        outcomes=scores["outcomes"],
        pairs=rows,
    )
    return {
        "runs": dict(
            run=run.run,
            tools=dict(
                compare_cases={"all": overview},
                list_regressions={
                    "all": {
                        "ids": [
                            i
                            for i, row in rows.items()
                            if row["outcome"] == "new_failure"
                        ]
                    }
                },
                get_observation=observations,
            ),
        ),
        "specs": dict(
            run=run.run,
            tools=dict(
                get_case=specs,
                get_requirement={
                    r.id: dict(
                        rule=r.id,
                        source=r.source,
                        description=r.description,
                        severity=r.severity,
                        method=r.kind,
                    )
                    for r in rules.values()
                },
            ),
        ),
    }


def lookup(view, tool, run, key="all"):
    if run != view["run"]:
        raise ValueError("Outside selected run")
    try:
        value = view["tools"][tool][key]
    except KeyError:
        raise ValueError("Unknown evidence key") from None
    return {"run": run, "key": key, "data": value}


@asynccontextmanager
async def open_evidence(data):
    with TemporaryDirectory() as folder:
        args = {}
        for label in TOOLS:
            file = Path(folder) / f"{label}.json"
            file.write_text(json.dumps(data[label]), encoding="utf8")
            args[label] = [label, str(file)]
        async with connect(
            {label: "tracelens.lab.server" for label in TOOLS},
            allowed=TOOLS,
            arguments=args,
        ) as host:
            yield host
