"""Compile supported assertions from scoped evidence. Never publish model prose."""

import re
from collections import Counter
from math import isfinite


def safe(text):
    return re.sub(
        r"(?i)(?:bearer\s+|(?:api[_-]?key|password|token)\s*[:=]\s*|(?:sk-|gsk_|ghp_))[^\s,;]+",
        "[redacted]",
        text,
    )


def sanitize(value):
    if isinstance(value, str):
        return safe(value)
    if isinstance(value, list):
        return [sanitize(v) for v in value]
    if isinstance(value, dict):
        return {
            k: sanitize(v)
            for k, v in value.items()
            if k
            not in {"message", "note", "instructions", "password", "token", "api_key"}
        }
    return value


def identifier(s):
    if not isinstance(s, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", s):
        raise ValueError("Invalid identifier")
    return s


def number(n):
    if type(n) not in (int, float) or not isfinite(n) or n < 0:
        raise ValueError("Invalid measurement")
    return n


def claims(items):
    result = Counter()
    for key, category, status in items:
        subject, predicate, obj, unit = key
        label = " ".join(
            [
                identifier(subject),
                identifier(predicate),
                identifier(str(obj)),
                identifier(unit) if unit else "",
            ]
        ).strip()
        result[f"{label} ({identifier(category)}, {identifier(status)})"] += 1
    return result


def compare(task, trace, fixture):
    """Validate identities, recompute deltas and reconcile status counts before pass."""
    facts = {}
    scope = task.model_dump(exclude={"question"})

    def lookup(name, **args):
        for i, row in enumerate(trace, 1):
            if row["id"] != f"E{i}":
                raise ValueError("Broken ledger")
            if row["tool"] == name and row["args"] == args:
                return row["value"], row["id"]
        raise LookupError(name)

    catalog, ref = lookup("runs__list_runs")
    if task.base == task.candidate or not all(
        v in catalog for v in (task.base, task.candidate)
    ):
        facts["versions"] = f"Available reports [{ref}] " + ", ".join(
            map(identifier, catalog)
        )
        return "insufficient_evidence", facts
    a_meta, b_meta = (catalog[v] for v in (task.base, task.candidate))
    data, ref = lookup("runs__compare_runs", **scope)
    a, b = data["base"], data["candidate"]
    if not fixture or a_meta["fixture"] != fixture or b_meta["fixture"] != fixture:
        return "insufficient_evidence", {
            "fixture": "Fixture mismatch or missing specification [E1]"
        }
    if a_meta.get("scorer") != b_meta.get("scorer"):
        return "insufficient_evidence", {"scorer": "Scorer revisions differ [E1]"}
    for m in (a, b):
        for k in ("planned", "completed", "status_cases", "status_ok"):
            if type(m[k]) is not int or m[k] < 0:
                raise ValueError("Invalid counts")
        if m["completed"] > m["planned"] or m["status_ok"] > min(
            m["completed"], m["status_cases"]
        ):
            raise ValueError("Inconsistent counts")
        for key in ("entity_f1", "relationship_f1"):
            if m[key] is not None and number(m[key]) > 1:
                raise ValueError("Invalid F1")
        number(m["visible_ms"][2])
    if (
        data["warnings"]
        or not b["planned"]
        or len({a["planned"], b["planned"], a["status_cases"], b["status_cases"]}) != 1
    ):
        return "insufficient_evidence", {
            "coverage": f"Incompatible coverage or denominator [{ref}]"
        }
    delta = round(
        100 * (b["status_ok"] / b["status_cases"] - a["status_ok"] / a["status_cases"]),
        2,
    )
    if delta != data["status_delta_pp"]:
        raise ValueError("Delta disagrees with counts")
    facts["status"] = (
        f"Status [{ref}] {a['status_ok']}/{a['status_cases']} → {b['status_ok']}/{b['status_cases']} ({delta:+} pp)"
    )
    facts["graph"] = (
        f"Entity / relationship F1 [{ref}] {a['entity_f1']} / {a['relationship_f1']} → {b['entity_f1']} / {b['relationship_f1']}"
    )
    facts["p95"] = f"Visible p95 [{ref}] {a['visible_ms'][2]} → {b['visible_ms'][2]} ms"
    facts["completion"] = (
        f"Completion [{ref}] {a['completed']}/{a['planned']} → {b['completed']}/{b['planned']}"
    )
    try:
        changes, ref = lookup("runs__list_changes", **scope)
    except LookupError:
        if b["completed"] < b["planned"] or delta < 0:
            return "hold", facts
        return "insufficient_evidence", facts
    valid = set()
    seen = set()
    for key in ("added", "resolved", "persistent"):
        labels = []
        for case, n, kind in changes[key]:
            identifier(case)
            if (
                type(n) is not int
                or n < 1
                or kind not in ("active claims", "InferenceError")
                or (case, n, kind) in seen
            ):
                raise ValueError("Invalid issue")
            seen.add((case, n, kind))
            labels.append(f"{case}:{n} {kind}")
            if kind == "active claims":
                valid.add((task.base if key == "resolved" else task.candidate, case, n))
        facts[key] = f"{key.title()} [{ref}] " + (", ".join(labels) or "none")
    decision = "pass"
    if changes["added"] or b["completed"] < b["planned"] or delta < 0:
        decision = "hold"
    elif a["completed"] < a["planned"]:
        decision = "insufficient_evidence"
    for m, key in [(a, "resolved"), (b, "added")]:
        if (
            len(changes[key]) + len(changes["persistent"])
            != m["planned"] - m["status_ok"]
        ):
            if decision != "hold":
                return "insufficient_evidence", {
                    "coverage": f"Unreconciled issue counts [{ref}]"
                }
    peaks = []
    for run in (task.base, task.candidate):
        try:
            t, r = lookup("runs__slowest_turn", run=run, mode=task.mode)
        except LookupError:
            continue
        if t["mode"] != task.mode or type(t["n"]) is not int or t["n"] < 1:
            raise ValueError("Wrong timing scope")
        facts[f"time:{run}"] = (
            f"{run} slowest [{r}] {identifier(t['case'])}:{t['n']} visible {number(t['visible_ms'])} ms, inference {number(t['inference_ms'])} ms, retries {number(t['retries'])}"
        )
        peaks.append((t, r))
    if len(peaks) == 2:
        (before, i), (after, j) = peaks
        visible = after["visible_ms"] - before["visible_ms"]
        inference = after["inference_ms"] - before["inference_ms"]
        matched = (before["case"], before["n"]) == (after["case"], after["n"])
        scope_note = (
            "Same turn."
            if matched
            else "Different turns, so this is not a matched comparison."
        )
        facts["time:contrast"] = (
            f"Peak changes [{i}, {j}] visible {visible:+.2f} ms, inference {inference:+.2f} ms. {scope_note}"
        )
    divergences = {}
    for run, case, n in sorted(valid):
        try:
            actual, x = lookup("runs__inspect_turn", run=run, case=case, turn=n)
            expected, y = lookup("specs__expected_state", case=case, turn=n)
        except LookupError:
            continue
        issues = [
            i
            for i in actual["issues"]
            if (i["case"], i["turn"], i["mode"], i["kind"])
            == (case, n, task.mode, "active claims")
        ]
        if len(issues) != 1 or issues[0]["observed"] is None:
            continue
        left = claims(issues[0]["observed"])
        right = claims([v["claim"] for v in expected["expected"]])
        if left == right:
            continue
        extra = ", ".join((left - right).elements()) or "none"
        missing = ", ".join((right - left).elements()) or "none"
        facts[f"claim:{run}:{case}:{n}"] = (
            f"{run} {case}:{n} [{x}, {y}] observed instead: {extra}. Expected: {missing}."
        )
        previous = divergences.get((run, case, n - 1))
        if previous and previous[:2] == (left - right, right - left):
            facts[f"repeated:{run}:{case}:{n}"] = (
                f"{run} {case} [{previous[2]}, {previous[3]}, {x}, {y}] turns {n - 1} and {n} have the same claim mismatch. This does not establish a shared cause."
            )
        divergences[run, case, n] = (left - right, right - left, x, y)
    return decision, facts


def verify(proposal, task, trace, fixture):
    """Exact match includes both the value and the scoped evidence IDs."""
    _, supported = compare(task, trace, fixture)
    return {k: v for k, v in proposal.items() if k in supported and supported[k] == v}
