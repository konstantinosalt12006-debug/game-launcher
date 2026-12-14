# Game Launcher

A small, good-looking launcher for **all your PC games in one window**: Steam, Epic, Riot, TLauncher/Minecraft
and games installed anywhere else. Cover art is pulled automatically, there is search, store filters,
"recently played" sorting and keyboard navigation.

Windows only. Runs 100% locally: a tiny Python server on `127.0.0.1` plus a Chrome/Edge app window.

## How it works

- Your games live as **shortcuts** (`.lnk` / `.url`) in the `Games` folder of this repo.
- Each time you open the launcher it re-reads that folder, so adding or removing a shortcut there is all it takes.
- `find_games.py` fills the folder for you: it finds installed Steam games (all libraries), Epic games,
  and any extra games you list in `config.json`.
- Nothing is ever deleted, moved or overwritten - the scripts only **create** shortcuts.

## Setup (5 minutes)

Requirements: Windows 10/11, [Python 3.10+](https://www.python.org/downloads/) (tick "Add to PATH"),
Google Chrome or Microsoft Edge.

```powershell
git clone <this repo url>
cd game-launcher
pip install -r requirements.txt

python find_games.py           # dry run: shows which games it found
python find_games.py --apply   # creates the shortcuts in .\Games
python make_shortcut.py        # puts a "Games" icon on your Desktop
```

Then double-click **Games** on the Desktop.

You can also just drag any existing game shortcut into the `Games` folder.

## Customising (`config.json`)

Copy `config.example.json` to `config.json` and edit it. Every key is optional:

| key | what it does |
|---|---|
| `games_dir` | folder with the game shortcuts (default `Games`, relative to this repo) |
| `steam_libraries` | extra Steam library folders (normally found automatically from Steam's settings) |
| `extra_games` | games outside Steam/Epic: `{"name": "Display name", "exe": "full path to the game's .exe"}` |
| `names` | shortcut file name (lower case, without extension) → nicer name shown in the launcher |
| `art_ids` | display name → Steam app id, to get proper cover art for a game not launched through Steam |
| `no_search` | display names that should NOT get art from a Steam name search (use their own icon instead) |

The app id is the number in a Steam store URL, e.g. `store.steampowered.com/app/1091500/` → `1091500`.

## Files

| file | purpose |
|---|---|
| `launcher.pyw` | entry point: rescans the folder, starts the local server, opens the window |
| `catalog.py` | turns the shortcuts into `catalog.json` + downloads/caches art into `art/` |
| `find_games.py` | finds installed games and creates missing shortcuts |
| `server.py` | local-only HTTP server (random port, random token per session) |
| `shortcuts.py` | reads `.lnk` / `.url` files and exe icons through PowerShell |
| `settings.py` | loads `config.json`, finds Steam libraries and Epic manifests |
| `make_shortcut.py` | creates the Desktop shortcut |
| `ui/` | the launcher window (plain HTML/CSS/JS) |

Generated per PC and git-ignored: `Games/`, `art/`, `config.json`, `catalog.json`, `stats.json`, `launcher.log`.

---

## Instructions for an AI assistant setting this up

You are helping the owner of this PC set up the launcher. Work step by step and **never delete, move or
overwrite the user's files** - only create shortcuts and `config.json`.

1. Check `python --version` (3.10+) and run `pip install -r requirements.txt`.
2. Run `python find_games.py` and show the user the list. If it looks right, run `python find_games.py --apply`.
3. Find games that are not in Steam/Epic. Look at Desktop and Start-menu shortcuts, other launchers
   (Riot Client, Battle.net, EA app, Ubisoft Connect, Rockstar, TLauncher, itch, GOG) and folders the user
   names. For a game folder, follow the nested sub-folders down to the real game `.exe` (not the
   uninstaller, crash reporter, setup/redist or anti-cheat exe). Add each one to `extra_games` in `config.json`,
   then run `python find_games.py --apply` again. For launcher-based games, copying the launcher's
   existing shortcut into `Games` is the most reliable option.
4. Run `python catalog.py`. It prints every game with its art and lists files it hid and why
   (missing target, uninstalled Epic game, loose `.exe` copy). Fix wrong names with `names`, wrong or missing
   cover art with `art_ids` / `no_search`, then run it again.
5. Run `python make_shortcut.py`, then open the launcher once with `pythonw launcher.pyw` and ask the user to check it.

Security notes: the server binds to `127.0.0.1` only, every API call needs the per-session random token, and
it can only launch entries that are in `catalog.json` (no arbitrary paths). It exits on its own about 45 seconds
after the window is closed.
