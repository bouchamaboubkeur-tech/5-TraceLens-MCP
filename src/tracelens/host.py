"""Independent stdio clients with schema discovery and scoped dispatch."""

import json
import sys
import time
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

import jsonschema
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ALLOWED = {
    "runs": {
        "list_runs",
        "compare_runs",
        "list_changes",
        "inspect_turn",
        "slowest_turn",
    },
    "specs": {"expected_state", "find_cases"},
}


class Host:
    def __init__(self):
        self.catalog = {}
        self.trace = []
        self.protocols = {}

    async def call(self, name, **args):
        session, tool = self.catalog[name]
        jsonschema.validate(args, tool.inputSchema)
        start = time.monotonic()
        result = await session.call_tool(tool.name, args)
        if result.isError:
            raise ValueError(str(result.content))
        value = result.structuredContent
        if not isinstance(value, dict):
            raise ValueError("Missing structured response")
        if tool.outputSchema:
            jsonschema.validate(value, tool.outputSchema)
        self.trace.append(
            dict(
                id=f"E{len(self.trace) + 1}",
                tool=name,
                args=args,
                value=value,
                ms=round(1000 * (time.monotonic() - start), 1),
            )
        )
        return value


@asynccontextmanager
async def connect(modules=None, *, allowed=None, arguments=None):
    tools = ALLOWED if allowed is None else allowed
    host = Host()
    async with AsyncExitStack() as stack:
        for label in tools:
            module = (modules or {}).get(label, "tracelens." + label)
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", module, *(arguments or {}).get(label, [])],
                cwd=str(Path(__file__).resolve().parents[1]),
            )
            streams = await stack.enter_async_context(stdio_client(params))
            session = await stack.enter_async_context(ClientSession(*streams))
            info = await session.initialize()
            host.protocols[label] = info.protocolVersion
            if not info.capabilities.tools:
                raise RuntimeError("Missing tool capability")
            cursor = None
            while True:
                page = await session.list_tools(cursor=cursor)
                for tool in page.tools:
                    if tool.name in tools[label]:
                        host.catalog[label + "__" + tool.name] = (session, tool)
                cursor = page.nextCursor
                if not cursor:
                    break
            if label == "specs" and allowed is None:
                if not info.capabilities.resources:
                    raise RuntimeError("Missing metrics resource")
                resource = await session.read_resource("spec://metrics/replay")
                host.metrics = json.loads(resource.contents[0].text)
        yield host
