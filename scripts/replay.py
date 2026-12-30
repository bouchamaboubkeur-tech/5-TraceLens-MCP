"""Print saved observations without network access or model inference."""

import json
import sys
from pathlib import Path

folder = Path(sys.argv[1])
decision = json.loads((folder / "decision.json").read_bytes())
rows = [json.loads(line) for line in (folder / "trace.jsonl").read_bytes().splitlines()]
if len(rows) != decision["calls"]:
    raise ValueError("Incomplete trace")
for i, row in enumerate(rows, 1):
    if row["id"] != f"E{i}":
        raise ValueError("Invalid trace order")
    print(row["id"], row["tool"], row["args"])
    print(json.dumps(row["value"], indent=2))
print((folder / "brief.md").read_text(encoding="utf8"))
