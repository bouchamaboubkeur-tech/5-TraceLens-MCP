"""Replay and viewer must accept the same saved evidence, without network access."""

import json
from pathlib import Path

import httpx
import pytest

from tracelens.lab import viewer, workflow
from tracelens.lab.onboarding import starter
from tracelens.lab.storage import save


@pytest.mark.parametrize(
    ("answer", "expected"),
    [("billing", "PASS"), ("access", "HOLD"), (None, "INSUFFICIENT EVIDENCE")],
)
def test_local_dashboard(tmp_path, monkeypatch, answer, expected):
    monkeypatch.chdir(tmp_path)
    config = Path("config.json")
    attack = '</script><img src="https://invalid.example" onerror="alert(1)">'
    data = starter(
        "https://private.example/old",
        "https://private.example/new",
        "message",
        None,
        None,
        attack,
        "billing",
    )
    save(config, data)

    def respond(req):
        if req.url.path == "/new" and not answer:
            return httpx.Response(503)
        return httpx.Response(
            200, json={"answer": answer if req.url.path == "/new" else "billing"}
        )

    folder = workflow.evaluate(
        config, rules_only=True, transport=httpx.MockTransport(respond)
    )

    def unexpected(*args, **kwargs):
        pytest.fail("Viewer tried to execute a live operation")

    monkeypatch.setattr(httpx.Client, "send", unexpected)
    monkeypatch.setattr(httpx.AsyncClient, "send", unexpected)
    monkeypatch.setattr(workflow, "execute", unexpected)
    monkeypatch.setattr(workflow, "diagnose", unexpected)
    monkeypatch.setattr(viewer.webbrowser, "open", unexpected)
    report = viewer.snapshot(folder)
    assert report["decision"] == workflow.replay(folder)
    assert report["decision"]["decision"] == expected
    assert report["pairs"][0]["candidate"]["answer"] == answer
    out = Path("dashboard.html")
    viewer.show([], out)
    html = out.read_text(encoding="utf8")
    assert attack not in html and "private.example" not in html
    assert "default-src 'none'" in html
    payload = json.loads(html.split('id="data">', 1)[1].split("</script>", 1)[0])
    assert (
        payload == json.loads(json.dumps([report]))
        and payload[0]["pairs"][0]["prompt"] == attack
    )
    with pytest.raises(FileExistsError):
        viewer.show([folder], out)
    (folder / "brief.md").write_text("Altered", encoding="utf8")
    with pytest.raises(ValueError, match="Cannot verify"):
        viewer.show([folder], Path("bad.html"))
    assert not Path("bad.html").exists()


def test_no_reports(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError, match="demo --view"):
        viewer.show([])


def test_browser_launch(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(viewer, "snapshot", lambda folder: {"name": "fixture"})
    opened = []
    monkeypatch.setattr(viewer.webbrowser, "open", opened.append)
    viewer.show([tmp_path])
    (path,) = Path("reports/views").glob("*.html")
    assert opened == [path.resolve().as_uri()]
