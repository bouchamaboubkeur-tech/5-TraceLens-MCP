"""Render the per-question matrix from archived model decisions."""

from pathlib import Path

from .fresh import FRESH
from .phase75_audit import read


def format_result(row):
    state = "Exact" if row["exact"] else "Extra" if row["ok"] else "Miss"
    action = row["executed"][0]
    return f"{state} · {action}"


def render(root):
    models = ("qwen", "groq")
    data = {name: read(root, name)[0] for name in models}
    lines = [
        "# Phase 7.5 · Every question and action",
        "",
        "**Exact** means complete with no additional diagnostic category. **Extra** means complete with at least one unrequested category. **Miss** means a required finding or check was missing. A row shows the final action executed by each host after any routing override.",
        "",
        "The original labels added, resolved and persistent correspond to new, fixed and shared. The new planner allows two explicit goals. The original host could also run implicit follow-up checks. See the [Qwen records](qwen/rows.jsonl) and [Groq records](groq/rows.jsonl) for exact evidence keys and original proposals.",
        "",
        "[Comparison and interpretation](../PHASE75.md)",
    ]
    for case in FRESH:
        if case.id.endswith("-1"):
            lines.extend(
                [
                    "",
                    "## " + case.family.replace("_", " ").title(),
                    "",
                    "| Question | Expected | Qwen before | Qwen after | Groq before | Groq after |",
                    "|---|---|---|---|---|---|",
                ]
            )
        cells = [case.question, case.required]
        cells.extend(
            format_result(data[name][case.id, arm])
            for name in models
            for arm in ("before", "after")
        )
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    root = Path("evaluation/phase75_results")
    (root / "QUESTIONS.md").write_text(render(root), encoding="utf8")
