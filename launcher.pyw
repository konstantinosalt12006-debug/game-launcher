"""Entry point (double-click / Desktop shortcut): rescans the games folder, then opens the launcher window."""
import secrets
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import catalog  # noqa: E402
from server import log, serve  # noqa: E402

BROWSERS = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]


def open_window(url):
    for exe in BROWSERS:
        if Path(exe).exists():
            subprocess.Popen([exe, f"--app={url}", "--window-size=1280,860", "--new-window"])
            return
    import webbrowser
    webbrowser.open(url)


def main():
    try:
        cat = catalog.build()
    except Exception as exc:  # fall back to the last scan if rescanning fails
        log(f"rescan failed: {exc!r}")
        import json
        cat = json.loads(catalog.CATALOG.read_text(encoding="utf-8"))
    token = secrets.token_urlsafe(16)
    port, closed = serve(cat, token)
    open_window(f"http://127.0.0.1:{port}/#t={token}")
    log(f"window opened on port {port} with {len(cat['games'])} games")
    closed.wait()


if __name__ == "__main__":
    main()
