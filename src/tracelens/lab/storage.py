"""Atomic local snapshots. No endpoints are taken from a saved run to resume it."""

import json

from .contract import digest, uid


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{uid()}.tmp")
    temp.write_text(
        json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf8",
    )
    temp.replace(path)


def load(path):
    return json.loads(path.read_bytes())


def read(cls, path):
    return cls.model_validate_json(path.read_bytes())


def checkpoint(path, run):
    data = run.model_dump()
    save(path.parent / "checkpoint.json", {"manifest": data, "digest": digest(data)})
    if run.state != "running":
        save(path, data)


def recover(path):
    from .contract import Manifest

    file = path.parent / "checkpoint.json"
    if not file.exists():
        return None
    data = load(file)
    if digest(data["manifest"]) != data["digest"]:
        raise ValueError("Invalid checkpoint")
    return Manifest.model_validate(data["manifest"])


def evidence_files(folder):
    files = [
        "project.json",
        "suite.json",
        "manifest.json",
        "scores.json",
        "investigation.json",
        "decision.json",
        "options.json",
        "brief.md",
    ]
    files.extend(
        "followup/" + name
        for name in ("suite.json", "manifest.json", "scores.json")
        if (folder / "followup" / name).exists()
    )
    return files


def seal(folder):
    files = evidence_files(folder)
    save(
        folder / "index.json",
        {name: digest((folder / name).read_text(encoding="utf8")) for name in files},
    )


def verify_files(folder):
    index = load(folder / "index.json")
    if set(index) != set(evidence_files(folder)):
        raise ValueError("Incomplete evidence index")
    for name, value in index.items():
        path = (folder / name).resolve()
        if (
            not path.is_relative_to(folder.resolve())
            or digest(path.read_text(encoding="utf8")) != value
        ):
            raise ValueError("Saved evidence changed")
