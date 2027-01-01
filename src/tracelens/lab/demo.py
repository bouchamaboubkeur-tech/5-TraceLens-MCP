"""Two intentionally different synthetic applications for local smoke tests."""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_HEAD(self):
        self.send_response(204)
        self.end_headers()

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/unavailable":
            self.send_error(503)
            return
        candidate = self.path.startswith("/candidate")
        if self.path.endswith("/chat"):
            text = data["messages"][-1]["content"].lower()
            label = "access" if "password" in text or "login" in text else "billing"
            if candidate and label == "billing":
                label = "access"
            response = {"choices": [{"message": {"content": label}}]}
        else:
            prompts = [x["content"] for x in data["history"] if x["role"] == "user"]
            limit = int(re.findall(r"\$(\d+)", " ".join(prompts))[-1])
            if limit >= 700:
                item = "D"
            elif candidate:
                item = "B" if len(prompts) == 1 else "D"
            elif len(prompts) > 1:
                item = "C"
            else:
                item = "E" if limit >= 500 else "A"
            response = {
                "answer": {"products": [item]},
                "usage": {"total_tokens": len(prompts) * 10},
            }
        value = json.dumps(response).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(value)))
        self.end_headers()
        self.wfile.write(value)


def serve():
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        print(
            "Synthetic applications on 127.0.0.1:8765. Press Ctrl+C to stop.",
            flush=True,
        )
        server.serve_forever()
