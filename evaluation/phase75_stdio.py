"""Offline transport cross-check. Replay frozen actions through two MCP processes."""

import argparse
import asyncio
import json
import sys
from contextlib import AsyncExitStack
from pathlib import Path
from unittest.mock import patch

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.fastmcp import FastMCP

from tracelens.host import ALLOWED, Host

from .fresh import FRESH, Inventory
from .phase75_audit import check, read, replay


def serve(role, index):
    source = Inventory(index)
    server = FastMCP("inventory-" + role, log_level="WARNING")
    if role == "runs":

        @server.tool()
        def list_runs() -> dict[str, object]:
            return source.resolve("list_runs", {})

        @server.tool()
        def compare_runs(base: str, candidate: str, mode: str) -> dict[str, object]:
            return source.resolve("compare_runs", locals())

        @server.tool()
        def list_changes(base: str, candidate: str, mode: str) -> dict[str, object]:
            return source.resolve("list_changes", locals())

        @server.tool()
        def slowest_turn(run: str, mode: str) -> dict[str, object]:
            return source.resolve("slowest_turn", locals())

        @server.tool()
        def inspect_turn(run: str, case: str, turn: int) -> dict[str, object]:
            return source.resolve("inspect_turn", locals())
    else:

        @server.resource("spec://metrics/replay")
        def metrics() -> str:
            return json.dumps(source.metrics)

        @server.tool()
        def expected_state(case: str, turn: int) -> dict[str, object]:
            return source.resolve("expected_state", locals())

    server.run(transport="stdio")


class FixtureHost(Host):
    """Inject exactly the recorded one-shot outage at the client boundary."""

    async def call(self, name, **args):
        if name == self.outage:
            self.outage = None
            raise TimeoutError
        return await super().call(name, **args)


async def attach(stack, host, role, index):
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "evaluation.phase75_stdio", "--serve", role, "--index", str(index)],
        cwd=str(Path(__file__).resolve().parents[1]),
        env={"PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")},
    )
    streams = await stack.enter_async_context(stdio_client(params))
    session = await stack.enter_async_context(ClientSession(*streams))
    await session.initialize()
    for tool in (await session.list_tools()).tools:
        if tool.name in ALLOWED[role]:
            host.catalog[role + "__" + tool.name] = (session, tool)
    if role == "specs":
        resource = await session.read_resource("spec://metrics/replay")
        host.metrics = json.loads(resource.contents[0].text)


async def exercise(root, models):
    data = {name: read(root, name)[0] for name in models}
    count = 0
    for index in sorted({c.snapshot for c in FRESH}):
        async with AsyncExitStack() as stack:
            host = FixtureHost()
            for role in ("runs", "specs"):
                await attach(stack, host, role, index)
            for case in FRESH:
                if case.snapshot != index:
                    continue
                for rows in data.values():
                    for arm in ("before", "after"):
                        host.outage = {
                            1: "runs__compare_runs",
                            3: "runs__list_changes",
                        }.get(index)
                        with patch("evaluation.phase75.Inventory", return_value=host):
                            await replay(case, arm, rows[case.id, arm])
                        check(host.outage is None, "Expected fault was never exercised")
                        count += 1
        print("Snapshot", index, "verified,", count, "trials so far", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("evaluation/phase75_results"))
    parser.add_argument("--model", choices=["qwen", "groq"])
    parser.add_argument("--serve", choices=["runs", "specs"])
    parser.add_argument("--index", type=int, choices=range(6))
    args = parser.parse_args()
    if args.serve:
        serve(args.serve, args.index)
    else:
        asyncio.run(
            exercise(args.root, [args.model] if args.model else ["qwen", "groq"])
        )
