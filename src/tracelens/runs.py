"""Read-only measurements server. No access to expected states."""

import json
from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP

server = FastMCP("runs", log_level="WARNING")
DATA = Path(__file__).resolve().parents[2] / "examples"
RUNS = {v: json.loads((DATA / f"{v}.json").read_bytes()) for v in ("v2", "v3", "v4")}
Mode = Literal["replay", "isolated", "burst"]
Version = Literal["v2", "v3", "v4"]


@server.tool()
def list_runs() -> dict[str, object]:
    """Discover Synapse reports, supported modes and fixture identity."""
    return {
        v: dict(
            model=r["model"],
            fixture=r["fixture"],
            source=r["source"],
            modes=list(r["modes"]),
            scorer=None,
        )
        for v, r in RUNS.items()
    }


def indexed(run, mode):
    return {
        (i["case"], i["turn"], i["kind"])
        for i in RUNS[run]["issues"]
        if i["mode"] == mode
    }


@server.tool()
def compare_runs(base: Version, candidate: Version, mode: Mode) -> dict[str, object]:
    """Compare coverage, statuses, graph F1 and timing [count, median, p95]."""
    a, b = [RUNS[v]["modes"][mode] for v in (base, candidate)]
    warnings = []
    if RUNS[base]["fixture"] != RUNS[candidate]["fixture"]:
        warnings.append("fixture mismatch")
    if (
        a["planned"] != b["planned"]
        or a["status_cases"] != b["status_cases"]
        or not b["status_cases"]
    ):
        warnings.append("incompatible denominators")
    delta = (
        None
        if warnings
        else round(
            100
            * (b["status_ok"] / b["status_cases"] - a["status_ok"] / a["status_cases"]),
            2,
        )
    )
    return dict(base=a, candidate=b, status_delta_pp=delta, warnings=warnings)


@server.tool()
def list_changes(base: Version, candidate: Version, mode: Mode) -> dict[str, object]:
    """Find new and resolved issues by case, turn and type."""
    a, b = indexed(base, mode), indexed(candidate, mode)
    return {
        "added": sorted(b - a),
        "resolved": sorted(a - b),
        "persistent": sorted(a & b),
    }


@server.tool()
def inspect_turn(run: Version, case: str, turn: int) -> dict[str, object]:
    """Read observed issue details and timing. Absent observations remain unknown."""
    r = RUNS[run]
    row = next((x for x in r["turns"] if (x["case"], x["n"]) == (case, turn)), None)
    issues = [x for x in r["issues"] if (x["case"], x["turn"]) == (case, turn)]
    if not row and not issues:
        raise ValueError("Unknown turn")
    return dict(timing=row, issues=issues)


@server.tool()
def slowest_turn(run: Version, mode: Mode) -> dict[str, object]:
    """Locate the largest visible latency for timing investigation."""
    rows = [
        t
        for t in RUNS[run]["turns"]
        if t["mode"] == mode and t["visible_ms"] is not None
    ]
    return max(rows, key=lambda t: t["visible_ms"])


if __name__ == "__main__":
    server.run(transport="stdio")
