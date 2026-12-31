"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_frame_rate
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Bildrate vs. Logik: feste 30 Schritte/s bei jeder Bildrate, weiche Interpolation, Aufholgrenze, Einstellungen.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Bildrate vs. Logik: feste 30 Schritte/s bei jeder Bildrate, weiche Interpolation, Aufholgrenze, Einstellungen.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import _harness as H
from _harness import check, info

H.offscreen()
import os
import sys

from PySide6.QtCore import QElapsedTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv[:1])
import vpet_app as V
from pet_settings import PetSettings



class Clock:
    t = 50.0

    def perf_counter(self):
        return self.t

    def __getattr__(self, n):
        import time
        return getattr(time, n)


clock = Clock()
V.time = clock


class Fake:
    update_game_state = V.VPetWindow.update_game_state
    _render_frame = V.VPetWindow._render_frame


def make(speed=2.0):
    f = Fake()
    f._frame_last, f._sim_acc, f._sim_prev, f._in_sim_step = None, 0.0, None, False
    f._tick_ms, f._fps_frames, f._fps_value = [], 0, 0.0
    f._fps_clock = QElapsedTimer(); f._fps_clock.start()
    f.pet_x, f.pet_y, f.pet_width, f.pet_height = 0.0, 100.0, 200, 200
    f.current_state, f.show_debug = "STATE_WALKING", False
    f.steps, f.shown = 0, []

    def step():
        assert f._in_sim_step
        f.steps += 1
        f.pet_x += speed

    def display():
        assert not f._in_sim_step
        f.shown.append(f.pet_x)

    f._simulation_step, f._update_pet_display = step, display
    return f


for hz in (24, 30, 60, 144, 165):
    f = make()
    clock.t = 50.0
    frames = int(2 * hz)
    for _ in range(frames):
        f.update_game_state()
        clock.t += 1.0 / hz
    deltas = [b - a for a, b in zip(f.shown[5:], f.shown[6:])]
    even = max(deltas) - min(deltas) < 0.6 if hz >= 30 else True
    check(f"{hz:3d} Hz: {f.steps} Logik-Schritte in 2 s (soll ~60), Wege pro Bild {min(deltas):.2f}..{max(deltas):.2f}",
          59 <= f.steps <= 61 and even and abs(f.pet_x - 2.0 * f.steps) < 1e-9)

f = make()
clock.t = 50.0
f.update_game_state(); clock.t += 1.0; f.update_game_state()
check(f"Haenger 1 s: nur {f.steps - 1} Schritte nachgeholt (max {V.SIM_CATCH_UP})", f.steps - 1 == V.SIM_CATCH_UP)

f = make()
clock.t = 50.0
f.update_game_state(); clock.t += 0.05; f.update_game_state()
f.current_state = V.STATE_RAISED
clock.t += 0.01; f.update_game_state()
check("gehalten: echte Position, keine Interpolation", f.shown[-1] == f.pet_x)
f = make(speed=500)
clock.t = 50.0
for _ in range(4):
    f.update_game_state(); clock.t += 0.02
check("Sprung (Teleport): keine Interpolation", f.shown[-1] == f.pet_x)

check("FPS-Einstellung: 60 ok, 50 abgelehnt", PetSettings({"fps_limit": 60}).get("fps_limit") == 60
      and PetSettings({"fps_limit": 50}).get("fps_limit") == 30)
check("Standards: 30 FPS, VSync an", PetSettings().get("fps_limit") == 30 and PetSettings().get("vsync") is True)

import mod_loader
import ui_text
import screen_binding as SB
from PySide6.QtWidgets import QWidget
mods = mod_loader.load_mods(); ui_text.install(mods, "de")
import settings_dialog as D


class Pet(QWidget):
    def __init__(self):
        super().__init__()
        self.settings = PetSettings(); self.omni_service = None; self.mods = mods; self.show_debug = False
        self.calls = []

    def brain_provider(self):
        return "lmstudio"

    def monitor_screen(self):
        return SB.find_screen(self.settings.get("monitor"))

    def __getattr__(self, name):
        if name.startswith(("change_", "open_", "enable_", "reset_", "set_")):
            return lambda *a, **k: self.calls.append((name, a, k))
        raise AttributeError(name)


D.brain.requests.get = lambda *a, **k: (_ for _ in ()).throw(D.brain.requests.exceptions.ConnectionError("aus"))
pet = Pet()
d = D.SettingsDialog(pet); d.show(); app.processEvents()
info("Auswahl:", [d._fps_combo.itemText(i) for i in range(d._fps_combo.count())], "|", d._vsync_check.text())
d._fps_combo.setCurrentIndex(d._fps_combo.findData(144))
d._vsync_check.setChecked(False)
check("Dialog ruft change_frame_rate", ("change_frame_rate", (), {"fps": 144}) in pet.calls
      and ("change_frame_rate", (), {"vsync": False}) in pet.calls)
d.close()
H.finish()
