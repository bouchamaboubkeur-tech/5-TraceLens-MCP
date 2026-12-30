"""Independent contract fixture with a clean one-turn comparison."""

import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

server = FastMCP("clean-room", log_level="WARNING")


@server.tool()
def list_runs() -> dict[str, object]:
    fixture = json.loads(
        (Path(__file__).resolve().parents[1] / "examples/specs.json").read_bytes()
    )["fixture"]
    return {v: {"fixture": fixture} for v in ("v2", "v3")}


@server.tool()
def compare_runs(base: str, candidate: str, mode: str) -> dict[str, object]:
    metrics = dict(
        planned=1,
        completed=1,
        status_ok=1,
        status_cases=1,
        entity_f1=1,
        relationship_f1=None,
        visible_ms=[1, 10, 10],
    )
    return dict(base=metrics, candidate=metrics, status_delta_pp=0, warnings=[])


@server.tool()
def list_changes(base: str, candidate: str, mode: str) -> dict[str, object]:
    return dict(added=[], resolved=[], persistent=[])


@server.tool()
def unapproved() -> dict[str, object]:
    return {}


if __name__ == "__main__":
    server.run()
