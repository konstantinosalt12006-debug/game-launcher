"""Reads Windows .url / .lnk shortcuts and extracts exe icons (via PowerShell, no extra packages)."""
import base64
import configparser
import json
import subprocess
from pathlib import Path

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def read_url(path):
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.read(path, encoding="utf-8-sig")
    sec = cp["InternetShortcut"] if cp.has_section("InternetShortcut") else {}
    return {"url": sec.get("URL", "").strip(), "icon": sec.get("IconFile", "").strip()}


def _quote(s):
    return "'" + str(s).replace("'", "''") + "'"


def _ps(script, timeout=30):
    """Runs a PowerShell script passed as -EncodedCommand (UTF-16), so Greek paths survive intact."""
    full = "[Console]::OutputEncoding=[Text.Encoding]::UTF8\n" + script
    enc = base64.b64encode(full.encode("utf-16-le")).decode("ascii")
    out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                         capture_output=True, timeout=timeout, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
    return out.stdout.decode("utf-8", "replace").strip()


def read_lnk(path):
    script = (f"$l=(New-Object -ComObject WScript.Shell).CreateShortcut({_quote(path)})\n"
              "@{target=$l.TargetPath; args=$l.Arguments; icon=$l.IconLocation; "
              "exists=(Test-Path -LiteralPath $l.TargetPath)} | ConvertTo-Json -Compress")
    try:
        info = json.loads(_ps(script) or "{}")
    except (ValueError, subprocess.SubprocessError):
        info = {}
    icon = info.get("icon") or ""
    if icon.startswith(","):  # ",0" means "use the target's own icon"
        icon = info.get("target", "")
    return {"target": info.get("target", ""), "args": info.get("args", ""),
            "icon": icon, "exists": bool(info.get("exists"))}


def exe_icon_png(exe, dest):
    script = ("Add-Type -AssemblyName System.Drawing\n"
              f"$i=[System.Drawing.Icon]::ExtractAssociatedIcon({_quote(exe)})\n"
              f"if ($i) {{ $i.ToBitmap().Save({_quote(dest)}, [System.Drawing.Imaging.ImageFormat]::Png); 'ok' }}")
    try:
        return _ps(script) == "ok" and Path(dest).exists()
    except subprocess.SubprocessError:
        return False
