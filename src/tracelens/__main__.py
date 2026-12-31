import argparse
import asyncio
import json
from datetime import datetime
from pathlib import Path

from .agent import Task, investigate, qwen
from .host import connect


async def main():
    parser = argparse.ArgumentParser(
        description="Investigate a Synapse regression over MCP"
    )
    parser.add_argument("base")
    parser.add_argument("candidate", nargs="?")
    parser.add_argument(
        "--mode", choices=["replay", "burst", "isolated"], default="replay"
    )
    parser.add_argument("--ask", help="Run local Qwen with this investigation question")
    args = parser.parse_args()
    task = Task(base=args.base, candidate=args.candidate, mode=args.mode)
    if args.ask:
        task.question = args.ask
    async with connect() as host:
        report = await investigate(host, task, qwen if args.ask else None, "semantic")
    folder = Path("reports") / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True)
    (folder / "decision.json").write_text(
        report.model_dump_json(indent=2), encoding="utf8"
    )
    (folder / "trace.jsonl").write_text(
        "".join(json.dumps(x) + "\n" for x in host.trace), encoding="utf8"
    )
    brief = "\n\n".join(
        [
            f"# {report.decision.upper()} | {task.mode} | {report.task.base} -> {report.task.candidate or '?'}",
            *(
                v
                for k, v in report.facts.items()
                if not k.startswith(("time:", "claim:"))
            ),
            report.next_step,
        ]
    )
    if report.errors:
        brief += "\n\nDiagnostics: " + ", ".join(report.errors)
    if report.analysis:
        brief += "\n\n## Evidence summary\n\n" + report.analysis
    (folder / "brief.md").write_text(brief, encoding="utf8")
    print(brief.replace("→", "->"), folder, sep="\n")


if __name__ == "__main__":
    asyncio.run(main())
