"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  autostart
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Autostart mit Windows -- pro Benutzer und pro PC (Run-Schluessel unter HKCU, keine Adminrechte).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Autostart mit Windows -- pro Benutzer und pro PC (Run-Schluessel unter HKCU, keine Adminrechte).

Der VPet liegt auf einem Netzlaufwerk, das direkt nach der Anmeldung oft noch nicht
verbunden ist. Darum zeigt der Run-Eintrag auf einen kleinen Starter, der LOKAL neben
dem Python-Interpreter liegt: er wartet bis zu zwei Minuten auf den VPet-Ordner,
wechselt hinein und startet vpet_app.py ohne Konsolenfenster (pythonw).

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import os
import sys

import app_paths
from exceptions import ConfigurationSaveError, DependencyUnavailableError

try:
    import winreg
except ImportError:  # pragma: no cover - nur unter Windows verfuegbar
    winreg = None

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "Finja Desktop Companions"
LAUNCHER_NAME = "finja_vpet_autostart.pyw"
APP_DIR = os.path.dirname(os.path.abspath(__file__))
WAIT_FOR_DRIVE_S = 120

_LAUNCHER = '''"""Startet Finjas VPet nach der Windows-Anmeldung (erzeugt vom VPet, Einstellung "Mit Windows starten")."""
import os
import runpy
import sys
import time

APP_DIR = {app_dir!r}
deadline = time.monotonic() + {wait}
while not os.path.isfile(os.path.join(APP_DIR, "vpet_app.py")) and time.monotonic() < deadline:
    time.sleep(2)
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)
sys.argv = [os.path.join(APP_DIR, "vpet_app.py")]
runpy.run_path(sys.argv[0], run_name="__main__")
'''


def _require_windows():
    if winreg is None:
        raise DependencyUnavailableError("Autostart gibt es nur unter Windows.", module="autostart")


def _pythonw():
    folder = os.path.dirname(sys.executable)
    candidate = os.path.join(folder, "pythonw.exe")
    return candidate if os.path.isfile(candidate) else sys.executable


def _launcher_path():
    return os.path.join(os.path.dirname(sys.executable), LAUNCHER_NAME)


def is_enabled():
    """True, wenn fuer diesen Benutzer auf diesem PC ein Autostart-Eintrag existiert."""
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, VALUE_NAME)
    except FileNotFoundError:
        return False
    except OSError as cause:
        raise ConfigurationSaveError("Autostart-Eintrag konnte nicht gelesen werden.",
                                     module="autostart", cause=cause) from cause
    return True


def enable():
    """Traegt den Start in den Run-Schluessel unter HKCU ein: die fertige exe direkt, aus dem Quellordner ueber den
    lokalen Starter."""
    _require_windows()
    try:
        if app_paths.FROZEN:
            command = f'"{sys.executable}"'
        else:
            launcher = _launcher_path()
            with open(launcher, "w", encoding="utf-8") as handle:
                handle.write(_LAUNCHER.format(app_dir=APP_DIR, wait=WAIT_FOR_DRIVE_S))
            command = f'"{_pythonw()}" "{launcher}"'
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, command)
    except OSError as cause:
        raise ConfigurationSaveError("Autostart konnte nicht eingerichtet werden.",
                                     module="autostart", cause=cause) from cause


def disable():
    """Entfernt den Run-Eintrag und den lokalen Starter (fehlt etwas, ist das in Ordnung)."""
    _require_windows()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, VALUE_NAME)
    except FileNotFoundError:
        pass
    except OSError as cause:
        raise ConfigurationSaveError("Autostart konnte nicht entfernt werden.",
                                     module="autostart", cause=cause) from cause
    try:
        os.remove(_launcher_path())
    except FileNotFoundError:
        pass
    except OSError as cause:
        raise ConfigurationSaveError("Autostart-Starter konnte nicht geloescht werden.",
                                     module="autostart", cause=cause) from cause
