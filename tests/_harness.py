"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests._harness
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Gemeinsames fuer alle Tests: Projektpfad, Datenordner im Temp, Pruef-Ausgabe, Fake-Teile fuer VPetWindow.

  New in v0.10.0:
    - fake_clock(): Test-Uhr statt echtem Warten. Die 3D-Tests laufen so schnell, wie das Rendern es
      zulaesst (auf CI ohne Grafikkarte viel schneller, lokal auch).
    - FINJA_TEST_DRAW_EVERY=n: 3D-Tests zeichnen nur jedes n-te kleine Bild (CI mit Software-OpenGL).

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


TICK_PX = 64       # Bilder bis zu dieser Breite dienen nur zum Weiterlaufen (siehe finja3d)


def finja3d(registry, max_texture=256):
    """Echte Finja3D aus den Mods (versteckter OpenGL-Kontext, kein Fenster).

    Mit FINJA_TEST_DRAW_EVERY=n zeichnet sie nur jedes n-te Bild wirklich, dazwischen kommt das letzte Bild
    zurueck. Pose, Federn und Animationen laufen trotzdem jedes Bild; ohne Grafikkarte (Mesa in Software) ist das
    Zeichnen der teuerste Teil. Uebersprungen werden nur kleine Bilder (bis TICK_PX), die ein Test zum Weiterlaufen
    braucht. Groessere schaut sich ein Test wirklich an, darum werden sie immer gezeichnet.
    """
    import vpet_app
    character = registry.character("finja")
    fin = vpet_app.Finja3D(character.model_path, max_texture=max_texture, animations=registry.animations(),
                           lid_closed=character.lid_closed)
    every = max(1, int(os.environ.get("FINJA_TEST_DRAW_EVERY", "1")))
    if every > 1:
        draw, calls, last = fin.renderer.render, [0], [None]

        def render(width, height, *args, **kwargs):
            if width > TICK_PX:
                return draw(width, height, *args, **kwargs)
            if last[0] is None or calls[0] % every == 0:
                last[0] = draw(width, height, *args, **kwargs)
            calls[0] += 1
            return last[0]

        fin.renderer.render = render
    return fin


class FakeClock:
    """Ersatz fuer das time-Modul der App: die Zeit springt nur weiter, wenn der Test es sagt.

    Szenen, Landungen und Krabbel-Pausen rechnen mit time.monotonic(). Mit dieser Uhr muss der Test nicht
    echt warten: realtime() stellt sie pro Takt um 1/hz weiter. Alles andere reicht sie ans echte time durch.
    """

    def __init__(self, start=1000.0):
        self.t = start

    def monotonic(self):
        return self.t

    perf_counter = monotonic

    def sleep(self, seconds):
        self.t += max(0.0, seconds)

    def __getattr__(self, name):
        return getattr(time, name)


class FakeElapsedTimer:
    """Ersatz fuer QElapsedTimer auf der Test-Uhr (nur was die App benutzt)."""

    def __init__(self, fake):
        self._clock, self._t0 = fake, None

    def start(self):
        self._t0 = self._clock.t

    def restart(self):
        ms = self.elapsed()
        self.start()
        return ms

    def elapsed(self):
        return 0 if self._t0 is None else int((self._clock.t - self._t0) * 1000)

    def isValid(self):
        return self._t0 is not None

    def invalidate(self):
        self._t0 = None


clock = None


def fake_clock(*modules):
    """Test-Uhr in die Module setzen (deren time und QElapsedTimer). realtime() wartet danach nicht mehr echt."""
    global clock
    clock = FakeClock()
    for module in modules:
        module.time = clock
        if hasattr(module, "QElapsedTimer"):
            module.QElapsedTimer = lambda: FakeElapsedTimer(clock)
    return clock


def realtime(ticks, step, hz=30):
    """step(i) im 30-Hz-Takt aufrufen. Mit fake_clock() springt die Uhr weiter, sonst wird echt gewartet."""
    t0 = time.monotonic()
    for i in range(ticks):
        if step(i) is False:
            return i
        if clock is not None:
            clock.sleep(1 / hz)
        else:
            time.sleep(max(0.0, t0 + (i + 1) / hz - time.monotonic()))
    return ticks
