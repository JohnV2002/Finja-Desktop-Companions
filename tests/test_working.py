"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_working
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Arbeiten mit Animation: Finja sitzt am Schreibtisch, tippt bis zum Feierabend und setzt sich nach dem Hochheben wieder hin.

  New in v0.10.0:
    - Debug-Taste fuer Arbeits-Animationen; Props und Haltungen prueft test_work_props.
    - Neu: "animation" bei Arbeiten und "stage" (Props auf dem Boden) bei Animationen.

----------------------------------------------------------------------

Arbeiten mit Animation: Finja sitzt am Schreibtisch, tippt bis zum Feierabend und setzt sich nach dem Hochheben wieder hin.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import os

import _harness as H
from _harness import check, info

from PySide6.QtCore import QPointF, QRect
from PySide6.QtWidgets import QApplication
app = QApplication([])

import mod_loader
import ui_text
import vpet_app as V

H.fake_clock(V)

reg = mod_loader.load_mods()
ui_text.install(reg, "de")
works = {w["id"]: w for w in reg.works()}
WORK_ANIM, BUG_ANIM = works["texten"]["animation"], works["bugs_fixen"]["animation"]
os.environ.setdefault("FINJA_TEST_DRAW_EVERY", "30")     # hier zaehlen Zustaende, nicht Pixel
fin = H.finja3d(reg)
fin.set_props(reg.props())


class Stats:
    now_work = None

    def can_work(self, work):
        return True, None

    def start_work(self, work):
        self.now_work = work

    def finish_work(self, completed):
        work, self.now_work = self.now_work, None
        return {"name": work["name"], "type": work["type"], "gained": 1.0, "minutes": 1.0, "completed": completed}


class Label:
    def geometry(self):
        return QRect(800, 680, 400, 400)


Window = H.window_class("_play_scene", "_advance_scene", "_end_scene", "_pet_reaction", "_scene_slot_free",
                        "start_work", "stop_work", "_sync_work_scene", "_debug_scene")
f = Window()
f.brain_timer, f.action_timer = H.Timer(), H.Timer()
f.stats, f.pet_label, f.logic, f.finja3d = Stats(), Label(), H.Logic(), fin
f.current_state = V.STATE_IDLE_SAFE_LOOP
f.current_walk_phase, f.is_walking_to_climb, f._peek_pending, f._scene = None, False, False, None
f.pet_y = f.ground_y = 500.0
f._set_animation = lambda key: None
f._say = f._react_3d = lambda *args, **kwargs: None


def step(_i):
    f._sync_work_scene()
    if f._scene is not None and f.current_state == f._scene["state"]:
        f._advance_scene()
    if fin.action is not None and f.current_state not in V.ANIMATION_STATES.get(fin.action, (V.STATE_ANIM_3D,)):
        fin.stop()
    fin.frame(1 / 30, "idle", 1, (64, 64))


def run(seconds):
    H.realtime(int(seconds * 30), step)


def working():
    return fin.action == WORK_ANIM and not fin.finishing and f.current_state == V.STATE_ANIM_3D


f.brain_timer.start(1)
f.start_work(works["texten"])
run(0.5)
check("Texten setzt sie an den Tisch", working(), fin.action)
run(20)
check("sie tippt weiter, bis die Arbeit endet", working())
check("Brain waehrend der Arbeit aus", not f.brain_timer.on)
check("Reaktionen warten", not f._scene_slot_free())
f._pet_reaction(QPointF(1000, 700))
run(0.5)
check("Streicheln unterbricht das Tippen nicht", working())

f.current_state = V.STATE_RAISED
run(1)
check("hochgehoben: Tisch weg", fin.action is None and not fin._held_props(), fin.action)
f.current_state, f.pet_y = V.STATE_IDLE_SAFE_LOOP, 300.0
run(0.5)
check("in der Luft setzt sie sich nicht hin", fin.action is None)
f.pet_y = f.ground_y
run(3)
check("nach dem Landen arbeitet sie weiter", working())

f.start_work({k: v for k, v in works["zocken"].items() if k != "animation"} | {"id": "ohne_animation"})
run(1)
check("Job ohne Animation: steht wieder", fin.action is None and f.current_state == V.STATE_IDLE_SAFE_LOOP, fin.action)
f.start_work(works["bugs_fixen"])
run(3)
check("Bugs fixen hat seine eigene Animation", fin.action == BUG_ANIM and not fin.finishing, fin.action)
f.start_work(works["texten"])
run(3)
check("zurueck zu Texten", working())
f.stop_work(completed=True)
run(1)
check("Feierabend: Ende-Phase laeuft", fin.finishing)
run(3)
check("danach steht sie, Brain wieder an",
      fin.action is None and f.current_state == V.STATE_IDLE_SAFE_LOOP and f.brain_timer.on and f._scene is None)
f.start_work(works["texten"])
run(0.3)
f.start_work(works["texten"])
info("gleich wieder abgesagt:", f.stats.now_work)
run(6)
check("Absagen beim Hinsetzen raeumt auch auf", fin.action is None and f.brain_timer.on, fin.action)

f.mods, f._debug_work, seen = reg, 0, []
wanted = list(dict.fromkeys(w["animation"] for w in works.values() if "animation" in w))
for _ in range(len(wanted) + 1):
    f._debug_scene(V.DEBUG_SCENES.index(V.DEBUG_WORK))
    seen.append(f._scene["id"])
check("Debug-Taste spielt alle Arbeits-Animationen reihum", seen == wanted + wanted[:1], seen)
f._debug_idle, seen, wanted = 0, [], list(V.DEBUG_IDLE_ANIMATIONS)
for _ in range(len(wanted) + 1):
    f._debug_scene(V.DEBUG_SCENES.index(V.DEBUG_IDLE))
    seen.append(f._scene["id"])
check("Debug-Taste spielt Hinsetzen, Hocken und Co. reihum", seen == wanted + wanted[:1], seen)
fin.close()
H.finish()
