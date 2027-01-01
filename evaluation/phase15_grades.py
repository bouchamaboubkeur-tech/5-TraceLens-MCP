"""Apply deterministic grading to the same manually labeled, saved responses."""

import json
from pathlib import Path
from types import SimpleNamespace

from tracelens.lab.contract import Rule
from tracelens.lab.scoring import evaluate


def grades():
    rows = json.loads(Path(__file__).with_suffix(".json").read_bytes())
    p = SimpleNamespace(catalog={"A": 500, "B": 501})
    for domain, kind, reference, field, answer, label in rows:
        rule = Rule(
            id="check",
            kind=kind,
            expected=reference,
            field=field,
            source=domain,
            description="Development reference",
        )
        observed = evaluate(rule, answer, 500, p)[0]
        yield {"domain": domain, "kind": kind, "label": label, "observed": observed}


if __name__ == "__main__":
    print(json.dumps(list(grades()), indent=2))
