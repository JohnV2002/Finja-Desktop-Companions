"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  make_release
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Release-Ordner bauen: kopiert NUR eine feste Liste von Programmdateien nach dist/<Name>-<Version>/.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Release-Ordner bauen: kopiert NUR eine feste Liste von Programmdateien nach dist/<Name>-<Version>/.

Private Teile (private/, voice/.env), Nutzerdaten, Werkzeuge und grosse Quellen kommen nie hinein -- egal, was
sonst im Ordner liegt. Danach prueft das Skript die Kopie auf private Pfade, Schluessel und LAN-Adressen und
schreibt build_info.json mit dem Build-Hash (app_info.build_hash).

    python make_release.py            # baut dist/Finja-Desktop-Companions-<Version>/
    python make_release.py --check    # baut nichts, prueft nur die Dateiliste

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import logging
import os
import re
import shutil
import sys

import app_info
from exceptions import ApplicationStartupError, report_error

APP_DIR = app_info.APP_DIR
INCLUDE = (                      # relativ zum Programmordner; Ordner mit ** = alles darin
    "*.py",
    "render3d/*.py",
    "render3d/README.md",
    "voice/*.py",
    "voice/.env.example",
    "mods/**",
    "cache/*.png",
    "cache/cache_manifest.json",
    "cache/generated/**",
    "assets/body walking left using arms .png",
    "assets/finja_vpet.ico",     # Icon fuer Fenster, exe und Setup
    "NOTICE.md",                 # Drittanbieter-Lizenzen (kommt auch neben die exe)
    "licenses/*.txt",
    "analytics_contract.json",
    "requirements.txt",
)
EXCLUDE = (                      # gewinnt immer gegen INCLUDE
    "private/**", "voice/.env", "main.py", "make_release.py", "build_exe.py", "build_cache.py",
    "__init__.py",               # macht den Ordner zum Paket -> PyInstaller saehe den Elternordner zuerst
    "**/__pycache__/**", "cache/shop_icons/**", "finja_*.json", "finja_screen.db*",
    "*_diary.jsonl", "omni_debug.log", "tts_debug/**",
)
# Was in einer Release-Kopie nie stehen darf (nur Muster, keine echten Werte).
LEAKS = {
    "Windows-Benutzerpfad": re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s\"']+", re.I),
    "Netzwerkpfad": re.compile(r"\\\\[A-Za-z0-9_-]+\\[A-Za-z0-9_$-]+"),
    "LAN-Adresse": re.compile(r"\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b"),
    "privater Schluessel": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "API-Schluessel": re.compile(r"\b(?:sk-or-v1-[0-9a-f]{20,}|sk-[A-Za-z0-9]{32,}|AIza[0-9A-Za-z_-]{30,})"),
}
PRIVATE_DIR = os.path.join(APP_DIR, "private")


def private_module_names():
    """Modulnamen im private/-Ordner (gitignoriert, nur auf PCs, die ihn haben).

    Die Namen werden hier gelesen, statt im Code zu stehen: So nennt keine oeffentliche Datei die privaten Teile.
    """
    names = set()
    for _root, dirs, files in os.walk(PRIVATE_DIR):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        names.update(os.path.splitext(n)[0] for n in files if n.endswith(".py") and n != "__init__.py")
    return sorted(names)


if private_module_names():
    LEAKS["privates Plugin"] = re.compile(r"\b(?:%s)\b" % "|".join(map(re.escape, private_module_names())))
TEXT_SUFFIXES = (".py", ".json", ".md", ".txt", ".example")
logger = logging.getLogger("release")


def _rel(path):
    return os.path.relpath(path, APP_DIR).replace("\\", "/")


def _matches(rel, patterns):
    for pattern in patterns:
        if pattern.endswith("/**"):
            if rel.startswith(pattern[:-3] + "/") or fnmatch.fnmatch(rel, pattern):
                return True
        elif fnmatch.fnmatch(rel, pattern) and (rel.count("/") == pattern.count("/") or "**" in pattern):
            return True
    return False


def release_files():
    """Sortierte Liste der Dateien (relativ), die ins Release kommen."""
    found = []
    for root, dirs, names in os.walk(APP_DIR):
        dirs[:] = sorted(d for d in dirs if d not in (".git", "dist", "vpet_ref", "__pycache__"))
        for name in names:
            rel = _rel(os.path.join(root, name))
            if _matches(rel, INCLUDE) and not _matches(rel, EXCLUDE):
                found.append(rel)
    return sorted(found)


def find_leaks(base, files):
    """[(Datei, Art)] fuer alles, was nach privaten Daten aussieht."""
    problems = []
    for rel in files:
        if not rel.endswith(TEXT_SUFFIXES):
            continue
        with open(os.path.join(base, rel), encoding="utf-8", errors="replace") as handle:
            text = handle.read()
        for kind, pattern in LEAKS.items():
            if rel == "make_release.py":
                continue
            if pattern.search(text):
                problems.append((rel, kind))
    return problems


def build(out_dir):
    files = release_files()
    if os.path.exists(out_dir):
        shutil.rmtree(out_dir)
    for rel in files:
        target = os.path.join(out_dir, rel)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(os.path.join(APP_DIR, rel), target)
    with open(os.path.join(out_dir, "build_info.json"), "w", encoding="utf-8") as handle:
        json.dump({"version": app_info.VERSION, "hash": app_info.build_hash()}, handle)
    return files


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description="Release-Ordner aus einer festen Dateiliste bauen und auf Lecks pruefen.")
    parser.add_argument("--check", action="store_true", help="nur Dateiliste und Lecks pruefen")
    args = parser.parse_args(argv)
    files = release_files()
    leaks = find_leaks(APP_DIR, files)
    for rel, kind in leaks:
        logger.info("LECK  %s: %s", rel, kind)
    logger.info("%d Dateien, %d Funde. Version %s, Build %s", len(files), len(leaks), app_info.VERSION,
                app_info.build_hash())
    if leaks:
        report_error(ApplicationStartupError("Release abgebrochen: private Daten in der Dateiliste.",
                                             module="release", findings=len(leaks)))
        return 1
    if args.check:
        return 0
    name = f"{app_info.APP_NAME.replace(' ', '-')}-{app_info.VERSION}"
    out_dir = os.path.join(APP_DIR, "dist", name)
    try:
        build(out_dir)
    except OSError as cause:
        report_error(ApplicationStartupError("Release-Ordner konnte nicht geschrieben werden.", module="release",
                                             cause=cause))
        return 1
    logger.info("Fertig: dist/%s", name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
