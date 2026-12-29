import json, os, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = os.getenv("APP_VERSION", "dev")
START = time.time()
COUNT = {"requests": 0, "errors": 0}

def route(path):
    if path == "/":
        return 200, {"message": "Hello from the CI/CD pipeline - bhagwatborole", "version": VERSION}
    if path == "/health":
        return 200, {"status": "ok"}
    if path == "/version":
        return 200, {"version": VERSION}
    if path == "/metrics":
        return 200, dict(COUNT, uptime_seconds=int(time.time() - START))
    if path == "/error":
        return 500, {"error": "test error for the alarm"}
    return 404, {"error": "not found"}

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        COUNT["requests"] += 1
        status, body = route(self.path)
        if status >= 500:
            COUNT["errors"] += 1
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        level = "ERROR" if status >= 500 else "INFO"
        print(json.dumps({"level": level, "path": self.path, "status": status, "version": VERSION}), flush=True)

    def log_message(self, *args):
        pass

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
