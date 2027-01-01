"""Create validated starter projects and run isolated examples."""

import json
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit

from ..resources import DATA
from ..verify import safe
from .contract import Manifest, Observation, Project, digest
from .demo import Handler


def starter(base, candidate, connector, model, token_env, prompt, expected):
    targets = []
    for name, url in (("base", base), ("candidate", candidate)):
        t = dict(
            id=name,
            url=url,
            local=urlsplit(url).hostname in ("localhost", "127.0.0.1", "::1"),
        )
        if connector == "message":
            t.update(request="question", input_mode="message", response="answer")
        if model:
            t["model"] = model
        if token_env:
            t["token_env"] = token_env
        targets.append(t)
    project = dict(
        purpose="Route support requests to the correct team. Return a single label."
        if prompt is None
        else "Check the response against the supplied reference.",
        targets=targets,
        rules=[
            dict(
                id="reference",
                kind="exact",
                expected=expected,
                source="Owner supplied reference",
                description=f"Return exactly {expected}.",
                severity="critical",
            )
        ],
        cases=[
            dict(
                id="example",
                category="ordinary",
                turns=[
                    dict(
                        prompt=prompt
                        if prompt is not None
                        else "I was charged twice for one order.",
                        rules=["reference"],
                    )
                ],
            )
        ],
    )
    if safe(json.dumps(project)) != json.dumps(project):
        raise ValueError(
            "Remove embedded credentials. Use --token-env with a variable name only."
        )
    Project.model_validate(project)
    return project


def template(project, suite):
    suite.validate_for(project)
    return Manifest(
        experiment=suite.experiment,
        suite=suite.checksum,
        targets=tuple(t.id for t in project.targets),
        target_digest=digest([t.model_dump() for t in project.targets]),
        state="replayed",
        observations=[
            Observation(
                target=t.id,
                case=c.id,
                repeat=r,
                turn=n,
                attempt=1,
                ms=0,
                error="unrecorded",
            )
            for c in suite.cases
            for r in range(1, project.repeats + 1)
            for n in range(1, len(c.turns) + 1)
            for t in project.targets
        ],
    )


def demo(missing=False):
    from .workflow import evaluate, replay

    data = json.loads((DATA / "lab" / "shopping.json").read_bytes())
    with (
        ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server,
        TemporaryDirectory() as temp,
    ):
        for t in data["targets"]:
            route = "unavailable" if missing and t["id"] == "candidate" else t["id"]
            t["url"] = f"http://127.0.0.1:{server.server_port}/{route}"
        config = Path(temp) / "project.json"
        config.write_text(json.dumps(data), encoding="utf8")
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            folder = evaluate(config, rules_only=True)
        finally:
            server.shutdown()
            thread.join()
    decision = replay(folder)
    print((folder / "brief.md").read_text(encoding="utf8"))
    print("Offline replay verified", decision["decision"])
    print(f'tracelens ask "{folder}" "Show coverage and latency" --rules-only')
    print(f'tracelens replay "{folder}"')
    print(f'tracelens view "{folder}"')
    print("Next, create your own project with tracelens init --help")
    return folder
