"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests._harness
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.9.0
  Description: Gemeinsames fuer alle Tests: Projektpfad, Datenordner im Temp, Pruef-Ausgabe, Fake-Teile fuer VPetWindow.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Gemeinsames fuer alle Tests: Projektpfad, Datenordner im Temp, Pruef-Ausgabe, Fake-Teile fuer VPetWindow.

Jeder Test importiert das hier als Erstes (vor allen App-Modulen). Dann gilt:
- Arbeitsordner und sys.path zeigen aufs Projekt.
- Der Datenordner (Einstellungen, Spielstand, Logs) liegt in einem frischen Temp-Ordner. Aus dem Quellordner
  wuerde die App sonst in den Projektordner schreiben.
- check() zaehlt Fehler, finish() beendet mit Exit-Code 1, wenn etwas fehlschlug.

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
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
if not os.environ.get("FINJA_VPET_DATA_DIR"):
    os.environ["FINJA_VPET_DATA_DIR"] = tempfile.mkdtemp(prefix="finja_vpet_test_")

_failed = []


def offscreen():
    """Qt ohne Bildschirm (fuer Fenster-Tests). Nicht fuer 3D: der offscreen-Treiber hat kein OpenGL."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"


def check(name, cond, detail=""):
    """Eine Pruefung ausgeben und merken. detail wird nur bei Fehlern gezeigt."""
    ok = bool(cond)
    print(("OK   " if ok else "FAIL ") + name + ("" if ok or not detail else f"  -> {detail}"))
    if not ok:
        _failed.append(name)
    return ok


def info(*parts):
    print("     " + " ".join(str(p) for p in parts))


def finish():
    if _failed:
        print(f"FEHLER: {len(_failed)} Pruefung(en) fehlgeschlagen")
        sys.exit(1)
    print("ALLES OK")


class Timer:
    """Ersatz fuer QTimer: merkt sich nur, ob er laeuft."""

    def __init__(self):
        self.on = False

    def start(self, *args):
        self.on = True

    def stop(self):
        self.on = False

    def isActive(self):
        return self.on


class Logic:
    """Ersatz fuer PetLogic, wo nur die sichere Idle-Schleife gebraucht wird."""
    mood = None

    def get_safe_loop(self):
        return "idle"

    def get_animation_for_action(self, *args):
        return None


def window_class(*method_names):
    """Klasse mit den genannten VPetWindow-Methoden, aber ohne Fenster. Attribute setzt der Test selbst."""
    import vpet_app

    class FakeWindow:
        pass

    for name in method_names:
        setattr(FakeWindow, name, getattr(vpet_app.VPetWindow, name))
    return FakeWindow


def finja3d(registry, max_texture=256):
    """Echte Finja3D aus den Mods (versteckter OpenGL-Kontext, kein Fenster)."""
    import vpet_app
    character = registry.character("finja")
    return vpet_app.Finja3D(character.model_path, max_texture=max_texture, animations=registry.animations())


def realtime(ticks, step, hz=30):
    """step(i) in Echtzeit-Takt aufrufen. Szenen und Landungen rechnen mit time.monotonic()."""
    t0 = time.monotonic()
    for i in range(ticks):
        if step(i) is False:
            return i
        time.sleep(max(0.0, t0 + (i + 1) / hz - time.monotonic()))
    return ticks
