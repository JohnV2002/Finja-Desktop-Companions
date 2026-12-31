"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  app_info
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Version und Build-Kennung der App (fuer "Ueber", Fehlerberichte und spaetere Update-Pruefungen).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Version und Build-Kennung der App (fuer "Ueber", Fehlerberichte und spaetere Update-Pruefungen).

VERSION folgt MAJOR.FEATURES.BUGS. build_hash() sind die ersten HASH_LEN Zeichen eines SHA-256 ueber den
Programmcode und die Mod-Daten (JSON), die ausgeliefert werden -- zwei Installationen mit demselben Hash haben
denselben Stand. Ein Release-Build kann den Hash fest in build_info.json schreiben (dann wird nichts gerechnet).
Private Teile (private/), Werkzeuge und Caches zaehlen nicht mit.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from __future__ import annotations

import hashlib
import json
import logging
import os

from exceptions import ConfigurationLoadError, report_error

APP_NAME = "Finja Desktop Companions"   # Anzeigename: Fenster, exe, Setup, Startmenue, Datenordner
VERSION = "0.10.0"
PUBLISHER = "J. Apps"
WEBSITE = "https://jappshome.de"
SUPPORT_URL = "https://buymeacoffee.com/J.Apps"
HASH_LEN = 6
APP_DIR = os.path.dirname(os.path.abspath(__file__))
BUILD_INFO = os.path.join(APP_DIR, "build_info.json")
CODE_DIRS = ("", "render3d", "voice")            # relativ zu APP_DIR, je nur *.py direkt darin
MODS_DIR = os.path.join(APP_DIR, "mods")

_hash = None


def build_hash():
    """Kurzer Build-Hash (HASH_LEN Zeichen, klein, hex). Einmal gerechnet, dann gemerkt."""
    global _hash
    if _hash is None:
        _hash = _fixed_hash() or _compute_hash()
    return _hash


def version_label():
    """"0.9.0 · 1a2b3c" -- so steht es in der Oberflaeche und in Fehlerberichten."""
    return f"{VERSION} · {build_hash()}"


def _fixed_hash():
    if not os.path.isfile(BUILD_INFO):
        return None
    try:
        with open(BUILD_INFO, encoding="utf-8") as handle:
            value = json.load(handle).get("hash", "")
    except (OSError, ValueError, AttributeError) as cause:
        report_error(ConfigurationLoadError("build_info.json ist nicht lesbar; der Hash wird neu gerechnet.",
                                            module="app.info", cause=cause), level=logging.WARNING)
        return None
    return value[:HASH_LEN] if isinstance(value, str) and value else None


def _files():
    for sub in CODE_DIRS:
        folder = os.path.join(APP_DIR, sub)
        for name in sorted(os.listdir(folder)):
            if name.endswith(".py"):
                yield os.path.join(sub, name)
    for root, dirs, names in os.walk(MODS_DIR):
        dirs.sort()
        for name in sorted(names):
            if name.endswith(".json"):
                yield os.path.relpath(os.path.join(root, name), APP_DIR)


def _compute_hash():
    digest = hashlib.sha256(VERSION.encode())
    for rel in _files():
        digest.update(rel.replace("\\", "/").encode())
        try:
            with open(os.path.join(APP_DIR, rel), "rb") as handle:
                digest.update(handle.read())
        except OSError as cause:
            report_error(ConfigurationLoadError("Datei fuer den Build-Hash nicht lesbar.", module="app.info",
                                                cause=cause, file=rel), level=logging.WARNING)
    return digest.hexdigest()[:HASH_LEN]
