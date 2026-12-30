"""Expected state server. No access to observed results."""

import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

server = FastMCP("specs", log_level="WARNING")
SPEC = json.loads(
    (Path(__file__).resolve().parents[2] / "examples/specs.json").read_bytes()
)


@server.resource("spec://metrics/replay")
def metrics() -> str:
    return json.dumps(
        dict(
            fixture=SPEC["fixture"],
            status="Exact active claim multiset including category and status",
            timing="milliseconds [count, median, nearest-rank p95]",
            scope="Synapse Phase 10",
        )
    )


@server.tool()
def expected_state(case: str, turn: int) -> dict[str, object]:
    """Reconstruct expected active claims through a one-based turn."""
    data = SPEC["cases"][case]
    if not 1 <= turn <= len(data["expected"]):
        raise ValueError("Invalid turn")
    claims = {}
    subject = "nova" if case == "nova" else "atlas"
    for n, entry in enumerate(data["expected"][:turn], 1):
        if entry is None:
            continue
        obj, category = entry.lower().split(":")
        budget = obj.isdecimal()
        key = (
            [subject, "budget", int(obj), "EUR"]
            if budget
            else [subject, "USES", obj, ""]
        )
        claims["budget" if budget else obj] = dict(
            claim=[key, category, "pending" if category == "suggestion" else "active"],
            source_turn=n,
        )
    return dict(expected=list(claims.values()), message=data["messages"][turn - 1])


@server.tool()
def find_cases(behavior: str) -> dict[str, object]:
    """Find cases testing a category such as constraint, decision or hypothesis."""
    return {
        "cases": [
            name
            for name, c in SPEC["cases"].items()
            if any(e and e.endswith(":" + behavior) for e in c["expected"])
        ]
    }


if __name__ == "__main__":
    server.run(transport="stdio")
