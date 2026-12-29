import json, os, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = os.getenv("APP_VERSION", "dev")
START = time.time()
COUNT = {"requests": 0, "errors": 0}
HTML = Path(__file__).parent.joinpath("index.html").read_text()

CONTENT_TYPE = {"html": "text/html", "json": "application/json"}

def route(path):
    if path == "/":
        return 200, "html", HTML.replace("{version}", VERSION).encode()
    if path == "/health":
        return 200, "json", json.dumps({"status": "ok"}).encode()
    if path == "/version":
        return 200, "json", json.dumps({"version": VERSION}).encode()
    if path == "/metrics":
        return 200, "json", json.dumps(dict(COUNT, uptime_seconds=int(time.time() - START))).encode()
    if path == "/error":
        return 500, "json", json.dumps({"error": "test error for the alarm"}).encode()
    return 404, "json", json.dumps({"error": "not found"}).encode()

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        COUNT["requests"] += 1
        status, kind, data = route(self.path)
        if status >= 500:
            COUNT["errors"] += 1
        self.send_response(status)
        self.send_header("Content-Type", CONTENT_TYPE[kind])
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        level = "ERROR" if status >= 500 else "INFO"
        print(json.dumps({"level": level, "path": self.path, "status": status, "version": VERSION}), flush=True)

    def log_message(self, *args):
        pass

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
