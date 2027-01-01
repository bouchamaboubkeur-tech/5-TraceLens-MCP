"""Recompute paired metrics from saved rows without inference or application calls."""

import json
import re
from collections import Counter
from pathlib import Path
from statistics import median

from evaluation.phase15_cases import DOMAINS, LABELS, project
from tracelens.lab.contract import Suite
from tracelens.lab.planning import normalized

ROOT = Path(__file__).parent / "phase15_results"


def load(path):
    return json.loads(path.read_bytes())


def audit(arm):
    folder = ROOT / arm
    rows = {}
    seconds = 0
    generated = covered = duplicates = varied = 0
    for domain in DOMAINS:
        block = load(folder / f"{domain}.json")
        seconds += block["seconds"]
        s = Suite.model_validate(block["suite"])
        s.validate_for(project(domain))
        prompts = [normalized(c.turns) for c in s.cases]
        duplicates += len(prompts) - len(set(prompts))
        generated += sum(c.origin is not None for c in s.cases)
        varied += len(
            {k for c in s.cases if c.origin for t in c.turns for k in t.rules}
        )
        covered += len({k for c in s.cases for t in c.turns for k in t.rules})
        for item in block["trials"]:
            key = (domain, item["profile"], item["repeat"])
            assert key not in rows and item["domain"] == domain
            decision, goals = LABELS[item["profile"]]
            if item["profile"] == "unstable" and item["repeat"] % 2:
                decision = "PASS"
            assert decision == item["expected"] and goals == item["expected_goals"]
            assert item["attempts"] <= 16 and len(item["methods"]) <= 8
            assert "unavailable" not in item["planner"]
            wanted = {"compare_cases"}
            outcomes = set()
            if "fixed" in goals:
                outcomes.add("fixed")
            if "persistent" in goals:
                outcomes.add("persistent")
            if decision == "HOLD":
                outcomes.add("new_failure")
            if "counterexample" in goals:
                outcomes.add("stable")
            if outcomes:
                wanted.update(["get_observation", "get_case", "get_requirement"])
            if set(goals) & {"regression", "counterexample"}:
                wanted.add("list_regressions")
            if "latency" in goals:
                wanted.add("get_observation")
            # A negative lookup is still required to establish absence.
            assert item["tools_exact"] == (set(item["methods"]) == wanted)
            complete = (
                not item["gaps"]
                and set(goals) <= set(item["goals"])
                and outcomes <= set(item["evidence"])
                and wanted <= set(item["methods"])
            )
            assert item["complete"] == complete
            for fact in item["facts"]:
                refs = re.findall(r"\bE(\d+)\b", fact)
                assert refs and all(0 < int(n) <= len(item["methods"]) for n in refs)
            rows[key] = item
    assert len(rows) == 27
    entries = list(rows.values())
    return dict(
        rows=rows,
        summary=dict(
            complete=sum(r["complete"] for r in entries),
            correct=sum(r["expected"] == r["decision"] for r in entries),
            goal_match=sum(
                set(r["expected_goals"]) == set(r["goals"]) for r in entries
            ),
            exact_tools=sum(r["tools_exact"] for r in entries),
            app_calls=sum(r["attempts"] for r in entries),
            mcp_calls=sum(len(r["methods"]) for r in entries),
            retests=sum(r["retest"] for r in entries),
            defects=sum(r["expected"] == r["decision"] == "HOLD" for r in entries),
            false_pass=sum(
                r["decision"] == "PASS" and r["expected"] == "HOLD" for r in entries
            ),
            false_alarm=sum(
                r["decision"] == "HOLD" and r["expected"] == "PASS" for r in entries
            ),
            generation_s=round(seconds, 2),
            median_s=median(r["elapsed"] for r in entries),
            total_s=round(seconds + sum(r["elapsed"] for r in entries), 2),
            covered=covered,
            varied=varied,
            duplicates=duplicates,
            generated=generated,
            scope_corrections=sum("scope correction" in r["planner"] for r in entries),
        ),
    )


def results():
    arms = {a: audit(a) for a in ("checklist", "before", "after")}
    before, after = arms["before"]["rows"], arms["after"]["rows"]
    assert all(v["rows"].keys() == before.keys() for v in arms.values())
    assert all(before[k]["question"] == after[k]["question"] for k in before)
    paired = Counter((before[k]["complete"], after[k]["complete"]) for k in before)
    summary = {a: group["summary"] for a, group in arms.items()}
    summary["paired"] = {str(k): n for k, n in paired.items()}
    for arm in ("before", "after"):
        grades = load(ROOT / arm / "grades.json")
        summary[arm]["grade_matches"] = sum(r["label"] == r["observed"] for r in grades)
        language = load(ROOT / arm / "language.json")
        summary[arm]["inclusive_language"] = sum(
            set(r["expected"]) <= set(r["goals"])
            for r in language
            if r["arm"] == "qwen"
        )
        summary[arm]["language"] = {
            m: sum(r["exact"] for r in language if r["arm"] == m)
            for m in ("rules", "qwen")
        }
    return summary


if __name__ == "__main__":
    summary = results()
    print(json.dumps(summary, indent=2))
    (ROOT / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf8"
    )
