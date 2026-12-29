import json, os, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = os.getenv("APP_VERSION", "dev")
START = time.time()
COUNT = {"requests": 0, "errors": 0}
HTML = Path(__file__).parent.joinpath("index.html").read_text()

LOVE_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>For Ashwini 💕</title>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Dancing+Script:wght@700&family=Poppins&display=swap');
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body { font-family: 'Poppins', sans-serif; background: #0f0015; color: #f9d5e5; min-height: 100vh; display: flex; align-items: center; justify-content: center; overflow-x: hidden; }
    .hearts { position: fixed; top: 0; left: 0; width: 100%; height: 100%; pointer-events: none; z-index: 0; }
    .heart { position: absolute; font-size: 1.5rem; animation: float linear infinite; opacity: 0.6; }
    @keyframes float { 0% { transform: translateY(100vh) rotate(0deg); opacity: 0.8; } 100% { transform: translateY(-10vh) rotate(360deg); opacity: 0; } }
    .card { position: relative; z-index: 1; background: rgba(255,255,255,0.05); border: 1px solid rgba(255,100,150,0.3); border-radius: 24px; padding: 48px 40px; max-width: 640px; width: 90%; text-align: center; backdrop-filter: blur(10px); box-shadow: 0 0 60px rgba(255,50,100,0.2); }
    h1 { font-family: 'Dancing Script', cursive; font-size: 3rem; color: #ff6b9d; margin-bottom: 8px; text-shadow: 0 0 20px rgba(255,107,157,0.5); }
    .sub { color: #c084fc; font-size: 14px; margin-bottom: 36px; letter-spacing: 2px; text-transform: uppercase; }
    .shayari { background: rgba(255,255,255,0.04); border-left: 3px solid #ff6b9d; border-radius: 0 12px 12px 0; padding: 20px 24px; margin-bottom: 20px; text-align: left; }
    .shayari p { font-size: 15px; line-height: 1.9; color: #fce7f3; font-style: italic; }
    .shayari .author { font-size: 12px; color: #f472b6; margin-top: 10px; text-align: right; }
    .big-heart { font-size: 4rem; margin: 32px 0 16px; animation: pulse 1.2s ease-in-out infinite; display: block; }
    @keyframes pulse { 0%, 100% { transform: scale(1); } 50% { transform: scale(1.2); } }
    .name { font-family: 'Dancing Script', cursive; font-size: 2rem; color: #f9a8d4; }
  </style>
</head>
<body>
  <div class="hearts" id="hearts"></div>
  <div class="card">
    <h1>Ashwini 💕</h1>
    <p class="sub">A little something, just for you</p>

    <div class="shayari">
      <p>Tere bina zindagi se koi shikwa toh nahi,<br>
         Tere bina zindagi bhi lekin zindagi toh nahi.<br>
         Har subah teri yaad se hoti hai shuruaat meri,<br>
         Har raat tere sapno mein guzarti hai meri.</p>
      <div class="author">— Bhagwat 💌</div>
    </div>

    <div class="shayari">
      <p>Aankhon mein teri ajab si ajab si adaayein hain,<br>
         Dil ko chain nahi jab tak tujhse mulaqaat nahi.<br>
         Tu hai toh sab kuch hai, tu nahi toh kuch bhi nahi,<br>
         Meri duniya mein bas teri hi baat hai.</p>
      <div class="author">— Sirf tere liye 🌹</div>
    </div>

    <div class="shayari">
      <p>Chaand sitaare toh sab dekhte hain aasman mein,<br>
         Par mujhe toh bas tera chehra dikhta hai har jagah.<br>
         Pyaar kiya hai tujhse dil ki gehraaiyon se,<br>
         Ashwini, tu hi hai meri sabse khoobsurat wajah.</p>
      <div class="author">— Bhagwat ❤️</div>
    </div>

    <div class="shayari">
      <p>Kuch lafz nahi mere paas tujhe batane ko,<br>
         Par dil mein teri mohabbat ka dariya hai.<br>
         Har pal, har ghadi, har saans mein tu hai,<br>
         Ashwini, tu meri zindagi ka sabse pyaara hissa hai.</p>
      <div class="author">— Hamesha tera 💍</div>
    </div>

    <span class="big-heart">💗</span>
    <div class="name">Bhagwat loves you so much, Ashwini</div>
  </div>

  <script>
    const h = document.getElementById('hearts');
    for (let i = 0; i < 20; i++) {
      const e = document.createElement('div');
      e.className = 'heart';
      e.textContent = ['💕','💖','💗','💓','🌹','✨'][Math.floor(Math.random()*6)];
      e.style.left = Math.random() * 100 + 'vw';
      e.style.animationDuration = (Math.random() * 6 + 4) + 's';
      e.style.animationDelay = (Math.random() * 5) + 's';
      e.style.fontSize = (Math.random() * 1.5 + 1) + 'rem';
      h.appendChild(e);
    }
  </script>
</body>
</html>
"""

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
    if path == "/ashwini":
        return 200, "html", LOVE_HTML.encode()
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
