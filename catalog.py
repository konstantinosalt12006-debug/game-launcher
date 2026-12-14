"""Scans the games folder and builds catalog.json with names, launch targets, store and cover art."""
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

from settings import CONFIG, EPIC_MANIFESTS, GAMES_DIR, steam_root
from shortcuts import read_lnk, read_url

HERE = Path(__file__).parent
ART = HERE / "art"
CATALOG = HERE / "catalog.json"
_STEAM = steam_root()
STEAM_CACHE = Path(_STEAM, "appcache", "librarycache") if _STEAM else None
CDN = ["https://shared.cloudflare.steamstatic.com/store_item_assets/steam/apps/{id}/{f}",
       "https://cdn.cloudflare.steamstatic.com/steam/apps/{id}/{f}"]

# Nicer names and Steam art for games launched outside Steam - set them in config.json
NAMES = CONFIG["names"]
ART_IDS = {name: int(appid) for name, appid in CONFIG["art_ids"].items()}
# Steam search would return the wrong game for these (delisted / not on Steam): use their own icon
NO_SEARCH = set(CONFIG["no_search"])
SKIP_EXT = {".ico", ".ini", ".db"}


def clean_name(stem):
    base = re.sub(r"\s*-\s*(Shortcut|Συντόμευση)$", "", stem).replace("®", "").replace("™", "").strip()
    return NAMES.get(base.lower(), base)


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def store_of(target):
    if target.startswith("steam://"):
        return "Steam"
    if target.startswith("com.epicgames"):
        return "Epic"
    return "Riot" if "Riot Client" in target else "PC"


def installed_epic_apps():
    import glob
    apps = set()
    for f in glob.glob(EPIC_MANIFESTS):
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if os.path.isdir(d.get("InstallLocation", "")):
            apps.add(d.get("AppName", "").lower())
    return apps


EPIC_INSTALLED = installed_epic_apps()


def entry_for(path):
    """Returns (entry, None) for a launchable item or (None, reason) to hide it."""
    ext = path.suffix.lower()
    if ext in SKIP_EXT or path.name.startswith("."):
        return None, None
    if ext == ".url":
        info = read_url(path)
        target, icon = info["url"], info["icon"]
        epic = re.match(r"com\.epicgames\.launcher://apps/[^?]*%3A([^?%]+)", target, re.I)
        if epic and epic.group(1).lower() not in EPIC_INSTALLED:
            return None, "not installed any more (Epic) - reinstall it in Epic to play"
    elif ext == ".lnk":
        info = read_lnk(path)
        if not info["exists"]:
            return None, f"shortcut points to a missing file ({info['target']})"
        target, icon = info["target"] + (" " + info["args"] if info["args"] else ""), info["icon"]
    elif ext == ".exe":
        return None, "loose copy of a game .exe (it can't run from here; use its shortcut)"
    else:
        return None, "not a game shortcut"
    name = clean_name(path.stem)
    m = re.match(r"steam://rungameid/(\d+)", target)
    steam = int(m.group(1)) if m else ART_IDS.get(name)
    return {"name": name, "launch": str(path), "store": store_of(target), "steam": steam,
            "icon": icon, "source": path.name}, None


def download(url, dest):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 game-launcher"})
        with urllib.request.urlopen(req, timeout=15) as r:
            if r.status == 200 and int(r.headers.get("Content-Length", "1")) > 0:
                dest.write_bytes(r.read())
                return True
    except OSError:
        pass
    return False


def steam_asset(appid, filename, dest):
    """Copies a Steam library image from the local Steam cache, or downloads it."""
    if dest.exists():
        return True
    folder = STEAM_CACHE / str(appid) if STEAM_CACHE else None
    local = next(iter(sorted(folder.rglob(filename))), None) if folder and folder.exists() else None
    if local:
        dest.write_bytes(local.read_bytes())
        return True
    return any(download(u.format(id=appid, f=filename), dest) for u in CDN)


def search_steam(name):
    """Finds a Steam app id by name, used only for art of new unknown games."""
    q = urllib.parse.quote(name)
    try:
        req = urllib.request.Request(f"https://store.steampowered.com/api/storesearch/?term={q}&cc=us&l=en",
                                     headers={"User-Agent": "Mozilla/5.0 game-launcher"})
        with urllib.request.urlopen(req, timeout=10) as r:
            items = json.load(r).get("items") or []
        return items[0]["id"] if items else None
    except (OSError, ValueError, KeyError):
        return None


def icon_png(icon_path, dest):
    """Largest frame of a .ico (Riot games) or the icon of an .exe, as PNG."""
    if dest.exists():
        return True
    from PIL import Image
    src = (icon_path or "").split(",")[0].strip().strip('"')
    if src.lower().endswith(".ico") and Path(src).exists():
        try:
            with Image.open(src) as im:
                sizes = sorted(im.info.get("sizes", [im.size]), key=lambda s: s[0])
                im.size = sizes[-1]
                im.convert("RGBA").save(dest)
            return sharpen_small(dest)
        except OSError:
            return False
    if src.lower().endswith(".exe") and Path(src).exists():
        from shortcuts import exe_icon_png
        return exe_icon_png(src, dest) and sharpen_small(dest)
    return False


def sharpen_small(path):
    """Upscales tiny icons with hard pixel edges so they stay crisp when shown large."""
    from PIL import Image
    with Image.open(path) as im:
        if im.width >= 128:
            return True
        big = im.convert("RGBA").resize((256, 256), Image.Resampling.NEAREST)
    big.save(path)
    return True


def accent(image_path):
    """Average color of the art, brightened a bit, for hover glow."""
    from PIL import Image
    try:
        with Image.open(image_path) as im:
            r, g, b = im.convert("RGB").resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))
    except OSError:
        return "#6b7cff"
    m = max(r, g, b, 1)
    k = min(255 / m, 1.8)
    return "#%02x%02x%02x" % tuple(min(255, int(c * k)) for c in (r, g, b))


def add_art(e):
    sid, key = slug(e["name"]), e["steam"]
    if key is None and e["store"] == "PC" and e["name"] != "Minecraft" and e["name"] not in NO_SEARCH:
        key = search_steam(e["name"])
    art = {"cover": None, "hero": None, "logo": None, "icon": None}
    if key:
        cover = ART / f"{sid}-cover.jpg"
        if steam_asset(key, "library_600x900.jpg", cover) or steam_asset(key, "header.jpg", cover):
            art["cover"] = cover.name
        hero = ART / f"{sid}-hero.jpg"
        if steam_asset(key, "library_hero.jpg", hero):
            art["hero"] = hero.name
        logo = ART / f"{sid}-logo.png"
        if steam_asset(key, "logo.png", logo):
            art["logo"] = logo.name
    if not art["cover"]:
        icon = ART / f"{sid}-icon.png"
        if icon_png(e["icon"], icon):
            art["icon"] = icon.name
    main = art["cover"] or art["icon"]
    return {**e, "id": sid, "art": art, "accent": accent(ART / main) if main else "#6b7cff"}


def build():
    ART.mkdir(exist_ok=True)
    GAMES_DIR.mkdir(parents=True, exist_ok=True)
    games, hidden, seen = [], [], set()
    for path in sorted(GAMES_DIR.iterdir(), key=lambda p: p.name.lower()):
        if path.is_dir():
            continue
        entry, reason = entry_for(path)
        if reason:
            hidden.append({"file": path.name, "why": reason})
        if not entry:
            continue
        if entry["name"].lower() in seen:
            hidden.append({"file": path.name, "why": f"duplicate of {entry['name']}"})
            continue
        seen.add(entry["name"].lower())
        games.append(add_art(entry))
    catalog = {"folder": str(GAMES_DIR), "games": games, "hidden": hidden}
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, indent=1), encoding="utf-8")
    return catalog


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    c = build()
    for g in c["games"]:
        print(f"{g['store']:5} {g['name']:28} cover={g['art']['cover']} hero={g['art']['hero']} logo={g['art']['logo']} icon={g['art']['icon']} {g['accent']}")
    for h in c["hidden"]:
        print(f"HIDDEN {h['file']}: {h['why']}")
