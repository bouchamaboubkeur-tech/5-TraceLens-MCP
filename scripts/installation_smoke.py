"""Exercise the installed console script outside the checkout with no model or key."""

import json
import os
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread


class Translator(BaseHTTPRequestHandler):
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert data == {"question": "French for hello?"}
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(
            json.dumps(
                {"answer": "bonjour" if self.path == "/old" else "salut"}
            ).encode()
        )


def exercise(root):
    def cli(*args):
        p = subprocess.run(
            ["tracelens", *args],
            cwd=root,
            env={**os.environ, "PYTHONPATH": "", "PYTHONUTF8": "1"},
            capture_output=True,
            encoding="utf8",
            timeout=90,
        )
        if p.returncode:
            raise RuntimeError(p.stdout + p.stderr)
        return p.stdout

    good = cli("demo")
    missing = cli("demo", "--missing")
    assert "HOLD" in good and "INSUFFICIENT EVIDENCE" in missing
    cli("view", good.splitlines()[0], missing.splitlines()[0], "--out", "snapshot.html")
    assert "TraceLens" in (root / "snapshot.html").read_text(encoding="utf8")
    if os.environ.get("CHECK_VIEWER") == "1":
        subprocess.run(
            [
                "node",
                Path(__file__).with_name("viewer_smoke.cjs"),
                root / "snapshot.html",
            ],
            check=True,
            timeout=90,
        )
    assert "new_failure" in cli("synapse", "v2", "v3")
    with ThreadingHTTPServer(("127.0.0.1", 0), Translator) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}"
            cli(
                "init",
                "--connector",
                "message",
                "--base",
                url + "/old",
                "--candidate",
                url + "/new",
                "--prompt",
                "French for hello?",
                "--expected",
                "bonjour",
            )
            config = "tracelens.json"
            cli("plan", config, "--out", "suite.json")
            cli("template", config, "suite.json", "--out", "recording.json")
            recording = root / "recording.json"
            manifest = json.loads(recording.read_bytes())
            for row in manifest["observations"]:
                row.update(error=None, answer="bonjour", ms=22)
            recording.write_text(json.dumps(manifest), encoding="utf8")
            assert "stable" in cli("score", config, "suite.json", "recording.json")
            assert (
                json.loads(cli("evaluate", config, "--rules-only", "--dry-run"))[
                    "planned_calls"
                ]
                == 2
            )
            result = cli("evaluate", config, "--rules-only")
            assert "HOLD" in result
            run = result.splitlines()[0]
        finally:
            server.shutdown()
            thread.join()
    assert "new_failure" in cli("ask", run, "Which regression?", "--rules-only")
    assert json.loads(cli("replay", run))["decision"] == "HOLD"
    print(
        "Installed demo, abstention, Synapse, custom HTTP, template, MCP and offline replay passed."
    )


if __name__ == "__main__":
    with TemporaryDirectory(prefix="TraceLens install ") as folder:
        exercise(Path(folder))
