"""CLI for generating, executing and scoring frozen application tests."""

import argparse
import json
from pathlib import Path

import httpx
import jsonschema
from pydantic import ValidationError

from .contract import Manifest, Project, Suite
from .planning import extract, plan
from .runner import execute, probe, quote
from .scoring import score
from .synapse import synapse


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2, allow_nan=False)
        file.write("\n")


def display(result):
    print(
        json.dumps(
            {k: v for k, v in result.items() if k not in ("changes", "coverage")},
            indent=2,
        )
    )
    for item in result["changes"]:
        if item["outcome"] == "stable":
            continue
        g = item["candidate"]
        print(g["case"], g["turn"], g["rule"], item["outcome"], g["evidence"])
        print("  ", item["base"]["reason"], "->", g["reason"])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--version", action="version", version="TraceLens 0.18.0")
    sub = cli.add_subparsers(dest="action", required=True)
    demo = sub.add_parser(
        "demo", help="Run both sample apps locally and verify the report without keys"
    )
    view = sub.add_parser("view", help="Open verified reports in an offline dashboard")
    view.add_argument(
        "folders",
        nargs="*",
        type=Path,
        help="Run folders (defaults to the most recently sealed run in reports)",
    )
    view.add_argument(
        "--out",
        type=Path,
        help="Write a standalone HTML file without opening the browser",
    )
    demo.add_argument(
        "--view", action="store_true", help="Open the verified demo in the dashboard"
    )
    demo.add_argument(
        "--missing", action="store_true", help="Simulate an unavailable candidate"
    )
    init = sub.add_parser(
        "init", help="Create a starter JSON project without calling either target"
    )
    init.add_argument(
        "--base", default="http://127.0.0.1:8765/base/chat", help="Baseline POST URL"
    )
    init.add_argument(
        "--candidate",
        default="http://127.0.0.1:8765/candidate/chat",
        help="Candidate POST URL",
    )
    init.add_argument(
        "--connector",
        choices=["chat", "message"],
        default="chat",
        help="Chat completions or question/answer JSON",
    )
    init.add_argument("--model", help="Optional model ID sent to both endpoints")
    init.add_argument(
        "--token-env", help="Name of an environment variable holding a bearer token"
    )
    init.add_argument(
        "--prompt", help="First test input (defaults to duplicate charge routing)"
    )
    init.add_argument(
        "--expected", default="billing", help="Exact expected text for this input"
    )
    init.add_argument("--out", type=Path, default=Path("tracelens.json"))
    record = sub.add_parser(
        "template", help="Create an offline recording template for a frozen suite"
    )
    record.add_argument("config", type=Path)
    record.add_argument("suite", type=Path)
    record.add_argument("--out", type=Path, required=True)
    sub.add_parser("serve", help="Host synthetic apps on port 8765")
    auto = sub.add_parser(
        "evaluate",
        help="Plan, compare both versions and write a verified release brief",
    )
    auto.add_argument("config", type=Path)
    auto.add_argument("--suite", type=Path)
    auto.add_argument("--generate", type=int)
    auto.add_argument("--rules-only", action="store_true")
    auto.add_argument("--judge", action="store_true")
    auto.add_argument("--follow-up", action="store_true")
    auto.add_argument("--dry-run", action="store_true")
    from .investigate import DEFAULT

    auto.add_argument("--question", default=DEFAULT)
    ask = sub.add_parser("ask", help="Investigate a saved run using MCP")
    ask.add_argument("folder", type=Path)
    ask.add_argument("question")
    ask.add_argument("--config", type=Path)
    ask.add_argument("--rules-only", action="store_true")
    replay = sub.add_parser("replay", help="Verify a saved decision offline")
    replay.add_argument("folder", type=Path)
    resume = sub.add_parser("resume")
    resume.add_argument("config", type=Path)
    resume.add_argument("folder", type=Path)
    draft = sub.add_parser("draft")
    draft.add_argument("document", type=Path)
    draft.add_argument("--out", type=Path, required=True)
    old = sub.add_parser("synapse")
    old.add_argument("base")
    old.add_argument("candidate")
    for name in ("plan", "check", "run", "score"):
        cmd = sub.add_parser(name)
        cmd.add_argument("config", type=Path)
        if name == "plan":
            cmd.add_argument("--generate", type=int, default=0)
            cmd.add_argument("--out", type=Path, required=True)
        if name in ("run", "score"):
            cmd.add_argument("suite", type=Path)
            cmd.add_argument("--judge", action="store_true")
        if name == "score":
            cmd.add_argument("recording", type=Path)
            cmd.add_argument("--out", type=Path)
        if name == "run":
            cmd.add_argument("--dry-run", action="store_true")
    args = cli.parse_args()
    if args.action == "view":
        from .viewer import show

        return show(args.folders, args.out)
    if args.action == "demo":
        from .onboarding import demo

        folder = demo(args.missing)
        if args.view:
            from .viewer import show

            show([folder])
        return
    if args.action == "init":
        from .onboarding import starter

        values = vars(args).copy()
        del values["action"], values["out"]
        write(args.out, starter(**values))
        print(
            f"Created {args.out}. Review targets, rules and cases before sending any requests."
        )
        print(f'tracelens evaluate "{args.out}" --rules-only --dry-run')
        return
    if args.action in {"evaluate", "ask", "replay", "resume"}:
        from . import workflow

        values = vars(args).copy()
        action = values.pop("action")
        if action == "ask":
            report = workflow.ask(**values)
            print(report["planner"], report["goals"])
            print(*report["facts"], *report["gaps"], sep="\n")
        elif action == "replay":
            try:
                result = workflow.replay(**values)
            except (ValueError, KeyError, OSError, TypeError):
                raise SystemExit(
                    "INSUFFICIENT EVIDENCE — failed run integrity check"
                ) from None
            print(json.dumps(result, indent=2))
        else:
            folder = workflow.evaluate(**values)
            if folder:
                print((folder / "brief.md").read_text(encoding="utf8"))
                print(f"Report saved to {folder / 'brief.md'}")
                print(f'tracelens replay "{folder}"')
        return
    if args.action == "draft":
        return write(args.out, extract(args.document.read_text(encoding="utf-8-sig")))
    if args.action == "serve":
        from .demo import serve

        return serve()
    if args.action == "synapse":
        return display(synapse(args.base, args.candidate))
    project = Project.model_validate_json(args.config.read_bytes())
    if args.action == "check":
        return print(probe(project))
    if args.action == "plan":
        suite = plan(project, args.generate)
        write(args.out, suite.model_dump())
        print(json.dumps(suite.generation, indent=2), quote(project, suite))
        return
    suite = Suite.model_validate_json(args.suite.read_bytes())
    if args.action == "template":
        from .onboarding import template

        write(args.out, template(project, suite).model_dump())
        print("Replace each unrecorded error with an answer and its duration in ms.")
        return
    if args.action == "run":
        print(quote(project, suite))
        if args.dry_run:
            return

        def save(manifest):
            folder = Path("reports") / manifest.run
            write(folder / "manifest.json", manifest.model_dump())
            write(folder / "suite.json", suite.model_dump())
            print(folder)

        run = execute(project, suite, save=save)
        output = Path("reports") / run.run / "scores.json"
    else:
        run = Manifest.model_validate_json(args.recording.read_bytes())
        output = args.out
    result = score(project, suite, run, judge=args.judge)
    if output:
        write(output, result)
    display(result)
    if run.state == "interrupted":
        raise SystemExit("Execution interrupted. Inspect partial results.")


def entry():
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit(
            "Cancelled. Resume only from a saved execution checkpoint."
        ) from None
    except (ValidationError, jsonschema.SchemaError) as exc:
        if isinstance(exc, ValidationError):
            for issue in exc.errors(include_input=False, include_context=False):
                print(issue["loc"], issue["type"])
                if issue["loc"] and issue["loc"][0] == "targets":
                    print(
                        "Check the URL, local flag, field names and token_env. Use HTTPS outside loopback."
                    )
        raise SystemExit(
            "Invalid input. Check the configuration and run files."
        ) from None
    except FileExistsError:
        raise SystemExit("Output already exists. Choose a new --out path.") from None
    except FileNotFoundError:
        raise SystemExit(
            "File not found. Check the path or start with tracelens init."
        ) from None
    except (httpx.HTTPError, OSError) as exc:
        raise SystemExit(
            f"Connection or file error ({type(exc).__name__}). Check endpoints and output paths."
        ) from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    entry()
