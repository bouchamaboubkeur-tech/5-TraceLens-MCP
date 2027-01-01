import json
import sys

import pytest

from tracelens.lab.__main__ import entry
from tracelens.lab.contract import Project
from tracelens.lab.onboarding import starter


@pytest.mark.parametrize("kind", ["chat", "message"])
def test_scaffold(kind, monkeypatch):
    monkeypatch.setenv("MY_TOKEN", "private-value")
    data = starter(
        "http://localhost:9000/a",
        "https://example.invalid/b",
        kind,
        None,
        "MY_TOKEN",
        "Ask",
        "yes",
    )
    p = Project.model_validate(data)
    assert p.targets[0].local and not p.targets[1].local
    assert "private-value" not in json.dumps(data)
    assert p.targets[1].request == ("messages" if kind == "chat" else "question")


@pytest.mark.parametrize(
    "url",
    [
        "http://example.invalid",
        "https://user:pass@example.invalid",
        "https://example.invalid/?secret=1",
    ],
)
def test_invalid_target(url):
    with pytest.raises(ValueError):
        starter(url, "https://example.invalid/b", "chat", None, None, None, "yes")


def test_safe_init(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["tracelens", "init"])
    entry()
    path = tmp_path / "tracelens.json"
    before = path.read_bytes()
    with pytest.raises(SystemExit, match="already exists"):
        entry()
    assert path.read_bytes() == before
    with pytest.raises(ValueError, match="credentials"):
        starter(
            "https://example.invalid/a",
            "https://example.invalid/b",
            "chat",
            None,
            "gsk_" + "example",
            None,
            "yes",
        )
