"""Two FastMCP server roles. Each receives only its own run projection at startup."""

import json
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .evidence import lookup


def serve(role, path):
    view = json.loads(Path(path).read_bytes())
    server = FastMCP(role, log_level="WARNING")
    if role == "runs":

        @server.tool()
        def compare_cases(run: str) -> dict[str, object]:
            """Return paired outcomes, timing and requirement coverage for this run."""
            return lookup(view, "compare_cases", run)

        @server.tool()
        def list_regressions(run: str) -> dict[str, object]:
            """Identify cases passing only on the baseline."""
            return lookup(view, "list_regressions", run)

        @server.tool()
        def get_observation(run: str, key: str) -> dict[str, object]:
            """Read paired observation IDs and statuses without raw application text."""
            return lookup(view, "get_observation", run, key)
    elif role == "specs":

        @server.tool()
        def get_requirement(run: str, key: str) -> dict[str, object]:
            """Retrieve the referenced developer requirement and grading method."""
            return lookup(view, "get_requirement", run, key)

        @server.tool()
        def get_case(run: str, key: str) -> dict[str, object]:
            """Identify the scoped conversation, turn and inherited state."""
            return lookup(view, "get_case", run, key)
    else:
        raise ValueError("Unknown role")
    server.run(transport="stdio")


if __name__ == "__main__":
    serve(*sys.argv[1:])
