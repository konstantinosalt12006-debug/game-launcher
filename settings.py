"""Per-PC settings. Everything is optional: edit config.json (copy config.example.json) to customise."""
import json
import os
import re
import winreg
from pathlib import Path

HERE = Path(__file__).parent
CONFIG_FILE = HERE / "config.json"

DEFAULTS = {
    "games_dir": "Games",          # folder of game shortcuts; relative paths are relative to this repo
    "steam_libraries": [],         # extra Steam library folders (normally found automatically)
    "extra_games": [],             # games outside Steam/Epic: [{"name": "...", "exe": "C:\\...\\game.exe"}]
    "names": {"tlauncher": "Minecraft"},  # shortcut file name (lower case) -> nicer display name
    "art_ids": {},                 # display name -> Steam app id, for cover art of non-Steam games
    "no_search": [],               # display names that must NOT get art from a Steam name search
}


def load():
    try:
        user = json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        user = {}
    except ValueError as exc:
        raise SystemExit(f"config.json is not valid JSON: {exc}") from exc
    if not isinstance(user, dict):
        raise SystemExit("config.json must contain a JSON object")
    merged = {**DEFAULTS, **{k: v for k, v in user.items() if k in DEFAULTS}}
    merged["names"] = {**DEFAULTS["names"], **{k.lower(): v for k, v in merged["names"].items()}}
    return merged


CONFIG = load()
GAMES_DIR = (HERE / CONFIG["games_dir"]).resolve()


def steam_root():
    for hive, key in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                      (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
        try:
            with winreg.OpenKey(hive, key) as k:
                for value in ("SteamPath", "InstallPath"):
                    try:
                        path = winreg.QueryValueEx(k, value)[0]
                        if os.path.isdir(path):
                            return os.path.normpath(path)
                    except OSError:
                        continue
        except OSError:
            continue
    default = r"C:\Program Files (x86)\Steam"
    return default if os.path.isdir(default) else None


def steam_libraries():
    """Steam's own install plus every library listed in libraryfolders.vdf, plus config extras."""
    libs = []
    root = steam_root()
    if root:
        libs.append(root)
        vdf = Path(root) / "steamapps" / "libraryfolders.vdf"
        if vdf.exists():
            text = vdf.read_text(encoding="utf-8", errors="replace")
            libs += [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', text)]
    libs += CONFIG["steam_libraries"]
    seen, out = set(), []
    for lib in libs:
        key = os.path.normcase(os.path.normpath(lib))
        if key not in seen and os.path.isdir(lib):
            seen.add(key)
            out.append(lib)
    return out


EPIC_MANIFESTS = os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"),
                              "Epic", "EpicGamesLauncher", "Data", "Manifests", "*.item")
