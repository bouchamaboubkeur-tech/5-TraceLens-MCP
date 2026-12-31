import json
import subprocess
import sys
from pathlib import Path

from tracelens.agent import Task
from tracelens.verify import compare

ROOT = Path(__file__).resolve().parents[1]


def test_demo_evidence():
    data = json.loads((ROOT / "portfolio/session.json").read_bytes())
    fixture = json.loads((ROOT / "examples/specs.json").read_bytes())["fixture"]
    assert set(data["protocols"]) == {"runs", "specs"}
    assert len(set(data["tools"])) == 7
    sessions = data["sessions"]
    for item in sessions.values():
        trace, report = item["trace"], item["report"]
        assert len(trace) == report["calls"] <= report["attempts"] <= 8
        assert all(row["tool"] in data["tools"] for row in trace)
        decision, facts = compare(Task(**report["task"]), trace, fixture)
        assert decision == report["decision"] == "hold"
        assert facts == report["facts"]
        assert list(facts.values()) == report["findings"]

    claims = sessions["claims"]["report"]
    assert claims["model_steps"][-1]["choice"] == "new+next"
    assert "repeated:v3:nova:6" in claims["facts"]
    timing = sessions["timing"]
    assert timing["report"]["model_steps"][-1]["choice"] == "timing"
    assert all(row["tool"] == "runs__slowest_turn" for row in timing["trace"][-2:])
    outage = sessions["outage"]["report"]
    assert outage["task"] == claims["task"]
    assert outage["partial"] and "specs__expected_state" in outage["errors"]
    assert not any(key.startswith(("claim:", "repeated:")) for key in outage["facts"])


def test_replay_without_installed_packages(tmp_path):
    output = subprocess.check_output(
        [sys.executable, "-I", "-S", "-X", "utf8", ROOT / "scripts/demo.py"],
        cwd=tmp_path,
        encoding="utf8",
    )
    assert "recorded replay" in output
    assert output.count("HOLD |") == 3
    assert "Missing or failed: specs__expected_state" in output
