"""Creates a "Games" shortcut on the Desktop that opens the launcher (no console window).
Never overwrites an existing shortcut.  Run:  python make_shortcut.py
"""
import os
import sys
from pathlib import Path

from shortcuts import _ps, _quote

HERE = Path(__file__).parent.resolve()


def desktop():
    path = _ps("[Environment]::GetFolderPath('Desktop')")
    return Path(path) if path else Path(os.path.expanduser("~")) / "Desktop"


def main():
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    if not pythonw.exists():
        raise SystemExit(f"pythonw.exe not found next to {sys.executable}")
    dest = desktop() / "Games.lnk"
    if dest.exists():
        raise SystemExit(f"{dest} already exists - not touching it")
    _ps(f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({_quote(dest)})\n"
        f"$s.TargetPath={_quote(pythonw)}\n"
        f"$s.Arguments={_quote(chr(34) + str(HERE / 'launcher.pyw') + chr(34))}\n"
        f"$s.WorkingDirectory={_quote(HERE)}\n"
        "$s.Save()")
    print(f"created {dest}" if dest.exists() else "could not create the shortcut")


if __name__ == "__main__":
    main()
