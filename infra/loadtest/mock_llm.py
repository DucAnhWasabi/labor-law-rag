"""Chat Completions endpoint that waits as long as Groq did and cites the first clause.

The waits are the real ones in llm_latencies.json, drawn at random. It has no rate limit:
the load test measures our side, not Groq's quota. Standard library only.
"""

import json
import random
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LATENCIES = json.loads(Path(__file__).with_name("llm_latencies.json").read_text("utf-8"))["ms"]
random.seed(1)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        self._send({"ok": True})

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = body["messages"][-1]["content"]
        clause = re.search(r'<khoan id="([^"]+)" trich_dan="([^"]+)"', prompt)
        answer = {
            "answer": f"Câu trả lời mô phỏng, căn cứ {clause[2]}." if clause else "",
            "citations": [clause[1]] if clause else [],
            "refused": clause is None,
        }
        time.sleep(random.choice(LATENCIES) / 1000)
        self._send(
            {
                "model": body["model"],
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": json.dumps(answer, ensure_ascii=False)},
                    }
                ],
                "usage": {"prompt_tokens": 2000, "completion_tokens": 400},
            }
        )

    def log_message(self, *args: object) -> None:
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 256
    daemon_threads = True


if __name__ == "__main__":
    Server(("0.0.0.0", 8080), Handler).serve_forever()
