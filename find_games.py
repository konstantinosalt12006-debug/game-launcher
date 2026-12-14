"""Finds installed games (Steam, Epic, known game folders) and adds a shortcut for each one that is
missing from the games folder. Only ever CREATES files - never overwrites, moves or deletes anything.

Run:  python find_games.py          (dry run: prints what it would add)
      python find_games.py --apply  (creates the shortcuts)
"""
import glob
import json
import os
import re
import sys
from pathlib import Path

from settings import CONFIG, EPIC_MANIFESTS, GAMES_DIR, steam_libraries
from shortcuts import _ps, _quote, read_lnk, read_url

NOT_GAMES = re.compile(r"redistributable|dedicated server|\bsdk\b|soundtrack|proton|linux runtime|steamvr", re.I)

# Games outside any launcher come from config.json -> "extra_games": [{"name": ..., "exe": ...}]
FOLDER_GAMES = [(g["name"], g["exe"]) for g in CONFIG["extra_games"]
                if isinstance(g, dict) and g.get("name") and g.get("exe")]


def clean(name):
    return re.sub(r"\s+", " ", re.sub(r'[™®©<>:"/\\|?*]', "", name)).strip()


def existing_targets():
    """Everything the folder already launches (steam ids, epic apps, exe paths, names)."""
    seen = set()
    for p in GAMES_DIR.iterdir():
        seen.add(p.stem.lower())
        if p.suffix.lower() == ".url":
            seen.add(read_url(p)["url"].lower())
        elif p.suffix.lower() == ".lnk":
            seen.add(read_lnk(p)["target"].lower())
    return seen


def steam_games():
    out, ids = [], set()
    for lib in steam_libraries():
        for m in glob.glob(os.path.join(lib, "steamapps", "appmanifest_*.acf")):
            text = Path(m).read_text(encoding="utf-8", errors="replace")
            field = lambda k: (re.search(rf'"{k}"\s+"([^"]*)"', text) or [None, ""])[1]
            appid, name = field("appid"), field("name")
            installed = os.path.isdir(os.path.join(lib, "steamapps", "common", field("installdir")))
            if appid in ids or appid == "228980" or NOT_GAMES.search(name) or not installed:
                continue
            ids.add(appid)
            out.append({"kind": "url", "name": clean(name), "url": f"steam://rungameid/{appid}", "icon": ""})
    return out


def epic_games():
    out = []
    for f in glob.glob(EPIC_MANIFESTS):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        if "games" not in (d.get("AppCategories") or []) or not os.path.isdir(d.get("InstallLocation", "")):
            continue
        url = (f"com.epicgames.launcher://apps/{d['CatalogNamespace']}%3A{d['CatalogItemId']}%3A{d['AppName']}"
               "?action=launch&silent=true")
        icon = os.path.join(d["InstallLocation"], d.get("LaunchExecutable", ""))
        out.append({"kind": "url", "name": clean(d["DisplayName"]), "url": url, "icon": icon})
    return out


def folder_games():
    return [{"kind": "lnk", "name": n, "target": exe} for n, exe in FOLDER_GAMES if os.path.isfile(exe)]


def create(game):
    dest = GAMES_DIR / (game["name"] + (".url" if game["kind"] == "url" else ".lnk"))
    if dest.exists():  # never overwrite
        return False
    if game["kind"] == "url":
        icon = f"IconFile={game['icon']}\nIconIndex=0\n" if game["icon"] else ""
        dest.write_text(f"[InternetShortcut]\nURL={game['url']}\n{icon}", encoding="utf-8")
        return True
    t = game["target"]
    _ps(f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({_quote(dest)})\n"
        f"$s.TargetPath={_quote(t)}\n$s.WorkingDirectory={_quote(os.path.dirname(t))}\n$s.Save()")
    return dest.exists()


def main(apply):
    sys.stdout.reconfigure(encoding="utf-8")
    GAMES_DIR.mkdir(parents=True, exist_ok=True)
    seen = existing_targets()
    found = steam_games() + epic_games() + folder_games()
    added = []
    for g in found:
        key = (g.get("url") or g.get("target")).lower()
        if key in seen or g["name"].lower() in seen:
            continue
        seen.update({key, g["name"].lower()})
        if not apply:
            print(f"would add  {g['name']:34} {key[:80]}")
        elif create(g):
            added.append(g["name"])
            print(f"added      {g['name']}")
    print(f"added: {len(added)}" if apply else "(dry run - nothing created; use --apply)")


if __name__ == "__main__":
    main("--apply" in sys.argv)
