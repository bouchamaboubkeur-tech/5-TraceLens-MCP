"""Replay a recorded investigation with the standard library, or run local MCP + Qwen."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORDING = ROOT / "portfolio" / "session.json"
QUESTIONS = {
    "claims": "Check two successive turns for the same newly introduced error.",
    "timing": "Compare the slowest requests and their inference durations.",
}


async def collect():
    sys.path.insert(0, str(ROOT / "src"))
    from tracelens.agent import Task, investigate, qwen
    from tracelens.host import connect

    sessions = {}
    async with connect() as host:
        tools = sorted(host.catalog)
        protocols = host.protocols.copy()
        for name in ("claims", "timing", "outage"):
            # Simulate capability loss after discovery, without changing either server.
            if name == "outage":
                host.catalog.pop("specs__expected_state")
            task = Task(
                base="v2",
                candidate="v3",
                question=QUESTIONS.get(name, QUESTIONS["claims"]),
            )
            report = await investigate(host, task, qwen)
            sessions[name] = {"report": report.model_dump(), "trace": list(host.trace)}
    return {"protocols": protocols, "tools": tools, "sessions": sessions}


def display(data, source):
    print(f"TraceLens MCP  |  {source}  |  Synapse v2 -> v3")
    for server, protocol in data["protocols"].items():
        names = [
            tool.split("__")[1]
            for tool in data["tools"]
            if tool.startswith(server + "__")
        ]
        print(f"  {server:5}  stdio  {protocol}  {', '.join(names)}")
    for name, item in data["sessions"].items():
        report = item["report"]
        print("\n" + ("-" * 72))
        if name == "outage":
            print("Simulated outage: Specs expected_state removed after discovery")
        print(report["task"]["question"])
        for i, row in enumerate(item["trace"]):
            if i == 3 and report["model_steps"]:
                step = report["model_steps"][-1]
                print("  Qwen3 8B plan ->", step.get("choice", "unavailable"))
            arguments = ", ".join(f"{k}={v}" for k, v in row["args"].items())
            print(f"  {row['id']}  {row['tool'].replace('__', '.')}({arguments})")
        for finding in report["findings"]:
            print("  " + finding)
        print(report["decision"].upper(), "|", report["attempts"], "attempts")
        if report["errors"]:
            print("  Missing or failed:", ", ".join(report["errors"]))
        print(report["next_step"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Run local Qwen3 8B and start both MCP servers",
    )
    parser.add_argument(
        "--save", type=Path, help="Save live results to a new JSON file"
    )
    args = parser.parse_args()
    if args.save and not args.live:
        parser.error("--save requires --live")
    data = asyncio.run(collect()) if args.live else json.loads(RECORDING.read_bytes())
    if args.save:
        with args.save.open("x", encoding="utf8") as file:
            json.dump(data, file, indent=2, ensure_ascii=False)
            file.write("\n")
    display(data, "live" if args.live else "recorded replay")
