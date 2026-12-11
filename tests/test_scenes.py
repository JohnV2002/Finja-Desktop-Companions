"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_scenes
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.9.0
  Description: Szenen mit echter Finja3D (Fake-Fenster, Echtzeit): Start, Idle-Geste, Streicheln, Schlaf, Beenden.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.
    - Laeuft auf der Test-Uhr (fake_clock) statt in Echtzeit.

----------------------------------------------------------------------

Szenen mit echter Finja3D (Fake-Fenster, Echtzeit): Start, Idle-Geste, Streicheln, Schlaf, Beenden.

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

import random

from PySide6.QtCore import QPointF, QRect
from PySide6.QtWidgets import QApplication
app = QApplication([])

import mod_loader
import vpet_app as V

H.fake_clock(V)

reg = mod_loader.load_mods()


class Stats:
    now_work = None


class Label:
    def geometry(self):
        return QRect(800, 680, 400, 400)


Window = H.window_class("_play_scene", "_advance_scene", "_end_scene", "_pet_reaction", "_sync_sleep_3d",
                        "_try_idle_animation", "_react_3d")
f = Window()
f.brain_timer, f.action_timer = H.Timer(), H.Timer()
f.stats, f.pet_label, f.logic = Stats(), Label(), H.Logic()
f.current_state = V.STATE_IDLE_SAFE_LOOP
f.current_walk_phase, f.is_walking_to_climb, f._peek_pending, f._scene = None, False, False, None
f._mood_3d = lambda: "normal"
f._set_animation = lambda key: None
f.finja3d = H.finja3d(reg)
fin = f.finja3d


def step(_i):
    if f._scene is not None and f.current_state == f._scene["state"]:
        f._advance_scene()
    allowed = V.ANIMATION_STATES.get(fin.action, (V.STATE_ANIM_3D,))
    if fin.action is not None and f.current_state not in allowed:
        fin.stop()
    f._sync_sleep_3d()
    fin.frame(1 / 30, V.STATE_3D_MODES.get(f.current_state, "idle"), 1, (200, 200))


def until_idle(seconds):
    """Laufen lassen, bis Szene und Animation vorbei sind. Liefert die Sekunden oder None."""
    done = H.realtime(int(seconds * 30), lambda i: (step(i), not (f._scene is None and fin.action is None
                                                                  and f.current_state == V.STATE_IDLE_SAFE_LOOP))[1])
    return done / 30 if done < int(seconds * 30) else None


check("Start-Szene startet", f._play_scene(V.STARTUP_ANIMATION, V.STARTUP_WAVE_S))
check("Brain waehrend der Szene aus", not f.brain_timer.on)
t = until_idle(10)
check("Start-Szene endet in Idle, Brain wieder an", t is not None and f.brain_timer.on, t)

V.IDLE_ANIM_CHANCE = 1.0
random.seed(4)
check("Idle-Geste startet", f._try_idle_animation())
info("Idle-Geste:", f._scene["id"])
f._scene["finish_at"] = V.time.monotonic() + 1.0
check("Idle-Geste endet", until_idle(8) is not None)

f._pet_reaction(QPointF(1000, 700))
check("Kopf streicheln -> pet_head", f._scene is not None and f._scene["id"] == "pet_head")
H.realtime(30, step)
f._pet_reaction(QPointF(1000, 720))
check("nochmal streicheln bleibt pet_head", f._scene is not None and f._scene["id"] == "pet_head")
check("Streicheln endet", until_idle(8) is not None)
f._pet_reaction(QPointF(1000, 950))
check("Koerper streicheln -> pet_body", f._scene is not None and f._scene["id"] == "pet_body")
check("pet_body endet", until_idle(8) is not None)

f.current_state = V.STATE_SLEEP_START
H.realtime(40, step)
check("Einschlafen spielt sleep", fin.action == "sleep")
f.current_state = V.STATE_SLEEP_LOOP
H.realtime(60, step)
check("Schlafschleife bleibt sleep", fin.action == "sleep")
f.current_state = V.STATE_SLEEP_END
H.realtime(5, step)
check("Aufwachen laeuft aus", fin.finishing)
H.realtime(90, step)
check("nach dem Aufstehen keine Animation mehr", fin.action is None, fin.action)
f.current_state = V.STATE_IDLE_SAFE_LOOP

quit_called = []
check("Beenden-Szene startet", f._play_scene(V.SHUTDOWN_ANIMATION, V.SHUTDOWN_WAVE_S, state=V.STATE_SHUTDOWN_ANIM,
                                             on_end=lambda: quit_called.append(1)))
H.realtime(150, lambda i: (step(i), not quit_called)[1])
check("Beenden ruft quit", bool(quit_called))
fin.close()
H.finish()
