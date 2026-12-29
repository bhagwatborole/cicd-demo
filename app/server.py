import json, os, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = os.getenv("APP_VERSION", "dev")
START = time.time()
COUNT = {"requests": 0, "errors": 0}

HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>CI/CD Demo</title>
  <style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #0f172a; color: #e2e8f0; min-height: 100vh; display: flex; align-items: center; justify-content: center; }}
    .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 16px; padding: 48px; max-width: 600px; width: 90%; text-align: center; box-shadow: 0 25px 50px rgba(0,0,0,0.5); }}
    .badge {{ display: inline-block; background: #22c55e20; color: #22c55e; border: 1px solid #22c55e40; border-radius: 999px; padding: 4px 14px; font-size: 13px; margin-bottom: 24px; }}
    h1 {{ font-size: 2rem; font-weight: 700; margin-bottom: 8px; }}
    .subtitle {{ color: #94a3b8; margin-bottom: 32px; font-size: 15px; }}
    .version {{ background: #0f172a; border-radius: 8px; padding: 12px 20px; font-family: monospace; font-size: 13px; color: #7dd3fc; margin-bottom: 32px; word-break: break-all; }}
    .endpoints {{ text-align: left; }}
    .endpoints h3 {{ font-size: 13px; text-transform: uppercase; letter-spacing: 1px; color: #64748b; margin-bottom: 12px; }}
    .endpoint {{ display: flex; align-items: center; gap: 12px; padding: 10px 0; border-bottom: 1px solid #1e293b; }}
    .endpoint:last-child {{ border-bottom: none; }}
    .method {{ background: #1d4ed820; color: #60a5fa; border: 1px solid #1d4ed840; border-radius: 4px; padding: 2px 8px; font-size: 12px; font-family: monospace; min-width: 40px; text-align: center; }}
    .path {{ font-family: monospace; font-size: 14px; color: #e2e8f0; }}
    .desc {{ font-size: 13px; color: #64748b; margin-left: auto; }}
    .stack {{ display: flex; gap: 8px; justify-content: center; flex-wrap: wrap; margin-top: 32px; }}
    .tag {{ background: #334155; color: #94a3b8; border-radius: 6px; padding: 4px 10px; font-size: 12px; }}
  </style>
</head>
<body>
  <div class="card">
    <div class="badge">&#x2714; Live</div>
    <h1>CI/CD Pipeline Demo</h1>
    <p class="subtitle">Deployed automatically via GitHub Actions &rarr; ECR &rarr; k3s on AWS EC2</p>
    <div class="version">version: {version}</div>
    <div class="endpoints">
      <h3>API Endpoints</h3>
      <div class="endpoint"><span class="method">GET</span><span class="path">/health</span><span class="desc">Health check</span></div>
      <div class="endpoint"><span class="method">GET</span><span class="path">/version</span><span class="desc">Deployed commit SHA</span></div>
      <div class="endpoint"><span class="method">GET</span><span class="path">/metrics</span><span class="desc">Request stats &amp; uptime</span></div>
      <div class="endpoint"><span class="method">GET</span><span class="path">/error</span><span class="desc">Trigger CloudWatch alarm</span></div>
    </div>
    <div class="stack">
      <span class="tag">Python</span><span class="tag">Docker</span><span class="tag">Terraform</span>
      <span class="tag">GitHub Actions</span><span class="tag">AWS ECR</span><span class="tag">k3s</span>
      <span class="tag">CloudWatch</span><span class="tag">OIDC</span>
    </div>
  </div>
</body>
</html>
"""

def route(path):
    if path == "/":
        return 200, "html", HTML.format(version=VERSION).encode()
    if path == "/health":
        return 200, "json", json.dumps({"status": "ok"}).encode()
    if path == "/version":
        return 200, "json", json.dumps({"version": VERSION}).encode()
    if path == "/metrics":
        return 200, "json", json.dumps(dict(COUNT, uptime_seconds=int(time.time() - START))).encode()
    if path == "/error":
        return 500, "json", json.dumps({"error": "test error for the alarm"}).encode()
    return 404, "json", json.dumps({"error": "not found"}).encode()

CONTENT_TYPE = {"html": "text/html", "json": "application/json"}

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
