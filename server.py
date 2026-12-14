"""Local-only server for the launcher window: serves the UI, the catalog, and launches games by id."""
import hmac
import json
import os
import subprocess
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).parent
UI, ART = HERE / "ui", HERE / "art"
STATS = HERE / "stats.json"
LOG = HERE / "launcher.log"
TYPES = {".html": "text/html", ".css": "text/css", ".js": "application/javascript", ".png": "image/png",
         ".jpg": "image/jpeg", ".svg": "image/svg+xml", ".ico": "image/x-icon"}
IDLE_EXIT_SECONDS = 45


def log(msg):
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")


def load_stats():
    try:
        return json.loads(STATS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def record_launch(game_id):
    stats = load_stats()
    prev = stats.get(game_id, {})
    updated = {**stats, game_id: {"last": time.time(), "plays": prev.get("plays", 0) + 1}}
    STATS.write_text(json.dumps(updated, indent=1), encoding="utf-8")
    return updated[game_id]


class State:
    def __init__(self, catalog, token):
        self.catalog = catalog
        self.token = token
        self.last_ping = time.time()


def make_handler(state):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def _send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith(("text", "application")) else ""))
            self.send_header("Cache-Control", "no-store" if ctype == "application/json" else "max-age=3600")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _authorized(self):
            return hmac.compare_digest(self.headers.get("X-Token", ""), state.token)

        def _static(self, base, rel):
            target = (base / rel).resolve()
            if base.resolve() not in target.parents or not target.is_file():
                return self._send(404, {"ok": False})
            self._send(200, target.read_bytes(), TYPES.get(target.suffix.lower(), "application/octet-stream"))

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/":
                return self._static(UI, "index.html")
            if path.startswith("/ui/"):
                return self._static(UI, path[4:])
            if path.startswith("/art/"):
                return self._static(ART, path[5:])
            if path == "/api/games":
                if not self._authorized():
                    return self._send(401, {"ok": False})
                return self._send(200, {**state.catalog, "stats": load_stats()})
            self._send(404, {"ok": False})

        def do_POST(self):
            if not self._authorized():  # custom header = no cross-site page can trigger this
                return self._send(401, {"ok": False})
            path = self.path.split("?")[0]
            state.last_ping = time.time()
            if path == "/api/ping":
                return self._send(200, {"ok": True})
            if path == "/api/open-folder":
                subprocess.Popen(["explorer", state.catalog["folder"]])
                return self._send(200, {"ok": True})
            if path.startswith("/api/launch/"):
                gid = path[len("/api/launch/"):]
                game = next((g for g in state.catalog["games"] if g["id"] == gid), None)
                if not game:
                    return self._send(404, {"ok": False, "error": "unknown game"})
                try:
                    launch(game["launch"])
                except OSError as exc:
                    log(f"launch failed {gid}: {exc!r}")
                    return self._send(500, {"ok": False, "error": str(exc)})
                log(f"launched {gid}")
                return self._send(200, {"ok": True, "stat": record_launch(gid)})
            self._send(404, {"ok": False})

    return Handler


def launch(target):
    """Opens the shortcut itself (keeps its arguments/working dir) or an exe from its own folder."""
    p = Path(target)
    if p.suffix.lower() == ".exe":
        subprocess.Popen([str(p)], cwd=str(p.parent))
    else:
        os.startfile(str(p))


def serve(catalog, token):
    """Starts the server; returns (port, closed_event). The event fires once the window stops pinging."""
    state = State(catalog, token)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
    closed = threading.Event()

    def idle_watch():
        while time.time() - state.last_ping <= IDLE_EXIT_SECONDS:
            time.sleep(10)
        log("window closed - exiting")
        server.shutdown()
        closed.set()

    threading.Thread(target=server.serve_forever, daemon=True).start()
    threading.Thread(target=idle_watch, daemon=True).start()
    return server.server_address[1], closed
