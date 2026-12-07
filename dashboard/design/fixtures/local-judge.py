"""Deterministic OpenAI-compatible judge for the local synthetic rehearsal."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer


class LocalJudge(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        self.rfile.read(int(self.headers["Content-Length"]))
        verdict = {
            "action": "PAUSE",
            "confidence": 0.90,
            "pattern": "infinite_loop",
            "reason": "The same orders API lookup kept failing and retrying.",
        }
        result = json.dumps({
            "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(verdict)}}],
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(result)))
        self.end_headers()
        self.wfile.write(result)


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 18111), LocalJudge).serve_forever()
