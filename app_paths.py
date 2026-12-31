"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  app_paths
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Wo der VPet liest und schreibt.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Wo der VPet liest und schreibt.

Programm (APP_DIR): Code, Mods, Cache-Sprites -- wird nur gelesen. In der fertigen exe (PyInstaller) ist das der
Ordner mit den gebundelten Dateien, beim Arbeiten aus dem Quellordner der Ordner dieser Datei.

Laufzeit (RUNTIME_DIR): mitgelieferte Programme fuer Stimme und Zuhoeren (runtime/tts, runtime/stt) direkt neben
der exe.

Modelle (models_dir()): die grossen KI-Modelle (models/tts, models/stt). Standard: models/ neben der exe (itch-Zip,
Steam, Quellordner). Das Setup laesst einen eigenen Ordner waehlen (z. B. eine andere Platte) und schreibt ihn in
models_location.txt neben der exe; der Deinstaller loescht dort nur die Modell-Dateien, die er selbst installiert hat.

Daten (DATA_DIR): was der VPet selbst anlegt (Einstellungen, Spielstand, Bildschirm-Datenbank, Logs, Bild-Caches).
  - fertige exe: %LOCALAPPDATA%\\J. Apps\\Finja Desktop Companions (der Deinstaller fragt, ob er das mit loescht)
  - Quellordner: wie bisher der Programmordner (Entwicklung auf mehreren PCs ueber dasselbe Laufwerk)
  - FINJA_VPET_DATA_DIR setzt einen eigenen Ordner (z. B. fuer Tests)

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from __future__ import annotations

import logging
import os
import sys

from exceptions import ConfigurationLoadError, report_error

FROZEN = bool(getattr(sys, "frozen", False))
APP_DIR = os.path.dirname(os.path.abspath(__file__))
# Neben der exe (onedir-Build); aus dem Quellordner gibt es keinen gebundelten Laufzeit-Ordner.
RUNTIME_DIR = os.path.dirname(os.path.abspath(sys.executable)) if FROZEN else APP_DIR
PUBLISHER_DIR = "J. Apps"
DATA_FOLDER = "Finja Desktop Companions"
MODELS_LOCATION_FILE = "models_location.txt"   # schreibt das Setup (installer/finja_vpet.iss)


def _data_dir():
    override = os.environ.get("FINJA_VPET_DATA_DIR", "").strip()
    if override:
        return os.path.abspath(override)
    if not FROZEN:
        return APP_DIR
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(base, PUBLISHER_DIR, DATA_FOLDER)


DATA_DIR = _data_dir()


def data_path(*parts):
    """Pfad im Datenordner (der Ordner wird beim Schreiben angelegt, siehe ensure_data_dir)."""
    return os.path.join(DATA_DIR, *parts)


def runtime_path(*parts):
    """Pfad im mitgelieferten Laufzeit-Ordner (Stimme, Zuhoeren)."""
    return os.path.join(RUNTIME_DIR, *parts)


def models_dir(runtime_dir=None):
    """Ordner der KI-Modelle: der im Setup gewaehlte (models_location.txt neben der exe), sonst models/ daneben."""
    base = runtime_dir or RUNTIME_DIR
    default = os.path.join(base, "models")
    location = os.path.join(base, MODELS_LOCATION_FILE)
    try:
        with open(location, encoding="utf-8-sig") as handle:   # das Setup schreibt UTF-8 mit BOM
            chosen = handle.readline().strip()
    except FileNotFoundError:
        return default            # kein Setup-Eintrag (Zip, Steam, Quellordner): Modelle neben der exe
    except (OSError, UnicodeDecodeError) as cause:
        report_error(ConfigurationLoadError("Modell-Speicherort nicht lesbar; nutze den Programmordner.",
                                            module="paths.models", cause=cause), level=logging.WARNING)
        return default
    if not chosen or not os.path.isabs(chosen):
        return default            # leer oder relativ: nie relativ zum Arbeitsordner aufloesen
    return os.path.normpath(chosen)


def models_path(*parts):
    """Pfad im Modell-Ordner (z. B. models_path("tts"))."""
    return os.path.join(models_dir(), *parts)


def ensure_data_dir():
    """Datenordner anlegen. OSError geht an den Aufrufer (Start meldet ihn als VPET-800)."""
    os.makedirs(DATA_DIR, exist_ok=True)
    return DATA_DIR
