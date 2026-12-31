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
    sub = cli.add_subparsers(dest="action", required=True)
    sub.add_parser("serve")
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


if __name__ == "__main__":
    try:
        main()
    except (ValidationError, jsonschema.SchemaError) as exc:
        if isinstance(exc, ValidationError):
            for issue in exc.errors(include_input=False, include_context=False):
                print(issue["loc"], issue["type"])
        raise SystemExit(
            "Invalid input. Check the configuration and run files."
        ) from None
    except (httpx.HTTPError, OSError) as exc:
        raise SystemExit(
            f"Connection or file error ({type(exc).__name__}). Check endpoints and output paths."
        ) from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
