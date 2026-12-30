"""One-way import of public synthetic measurements, never application state."""

import hashlib
import json
import sys
from pathlib import Path

source = Path(sys.argv[1])
out = Path(__file__).resolve().parents[1] / "examples"
out.mkdir(exist_ok=True)
raw = (source / "fixtures.json").read_bytes()
digest = hashlib.sha256(raw).hexdigest()
fixtures = json.loads(raw)
assert set(fixtures) == {"atlas", "nova", "isolated", "burst"}


def save(name, value):
    (out / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf8")


save("specs.json", {"fixture": digest, "cases": fixtures})
for version in ("v2", "v3", "v4"):
    name = f"phase10-{version}.json"
    report = json.loads((source / name).read_bytes())
    if report["settings"]["fixture"] != digest:
        raise ValueError("Mismatched fixture")
    modes = {}
    for mode, s in report["summary"].items():
        c = s["counts"]
        modes[mode] = {
            k: c[k] for k in ("planned", "completed", "status_ok", "status_cases")
        }
        modes[mode].update(
            entity_f1=s["entities"]["f1"],
            relationship_f1=s["relationships"]["f1"],
            visible_ms=s["visible_ms"],
            inference_ms=s["inference_ms"],
        )
    turns = [
        {
            k: t[k]
            for k in ("case", "mode", "n", "visible_ms", "inference_ms", "retries")
        }
        for t in report["turns"]
    ]
    issues = []
    for case, n, kind, *detail in report["issues"]:
        if case not in fixtures or kind not in ("active claims", "InferenceError"):
            raise ValueError("Review unfamiliar issue before export")
        issues.append(
            dict(
                case=case,
                turn=n,
                kind=kind,
                mode="replay" if fixtures[case]["mode"] == "replay" else case,
                observed=detail[0] if detail else None,
            )
        )
    save(
        version + ".json",
        dict(
            source=name,
            fixture=digest,
            model=report["settings"]["model"],
            modes=modes,
            turns=turns,
            issues=issues,
        ),
    )
