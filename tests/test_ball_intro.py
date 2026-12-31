"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_ball_intro
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Start-Intro (J. Apps Capsule): Zeitplan als Rechnung und der Ablauf in der App-Logik mit echter Finja3D (Fake-Fenster, Fake-Uhr, kein Pet-Fenster).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Start-Intro (J. Apps Capsule): Zeitplan als Rechnung und der Ablauf in der App-Logik mit echter Finja3D
(Fake-Fenster, Fake-Uhr, kein Pet-Fenster). Beide Seiten: Ball kommt von links und von rechts.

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

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication
app = QApplication([])

import ball_intro as B
import mod_loader
import ui_text
import vpet_app as V

reg = mod_loader.load_mods()
ui_text.install(reg, "de")
ui_text.set_pet_name("Finja")

# -- 1) Zeitplan ohne Qt --
tl = B.BallIntro(-1, 1100, 550, 300, 40)
times = [tl.t_fly, tl.t_bounce, tl.t_wobble, tl.t_open, tl.t_emerge, tl.t_done]
check("Phasen zeitlich geordnet", all(a < b for a, b in zip(times, times[1:])), times)
order = []
for i in range(int(tl.duration * 100) + 20):
    phase = tl.at(i / 100).phase
    if not order or order[-1] != phase:
        order.append(phase)
check("Phasen in Reihenfolge", tuple(order) == B.PHASES, order)
end = tl.at(tl.duration + 1)
check("am Ende: Ball weg, Finja ganz da, Deckel offen", end.ball == 0.0 and end.finja == 1.0 and end.lid == B.LID_DEG
      and not end.visible_ball)
check("Ball kommt von links ausserhalb", tl.at(tl.t_fly).x < 0)
check("Ball kommt von rechts ausserhalb", B.BallIntro(1, 1100, 550, 300, 40).at(tl.t_fly).x > 1100)
check("Ball landet in der Mitte", tl.at(tl.t_open).x == 550)
check("Ruftext ist eine Text-id", ui_text.has(B.CALL_TEXT), B.CALL_TEXT)
check("Ruftext ohne Pokemon-Anspielung", "choose" not in ui_text.tr(B.CALL_TEXT).lower())


# -- 2) Ablauf in der App-Logik --
class Clock:
    t = 100.0

    def monotonic(self):
        return self.t

    def __getattr__(self, name):
        import time
        return getattr(time, name)


clock = Clock()
V.time = clock


class Stats:
    now_work = None


class Stage:
    def mapToGlobal(self, p):
        return QPoint(p.x() + 1000, p.y() + 500)


class Bubble:
    def __init__(self):
        self.said = []

    def say(self, text, x, y, duration_ms=0):
        self.said.append(text)


Window = H.window_class("_play_scene", "_advance_scene", "_end_scene", "_start_ball_intro", "_advance_intro",
                        "_intro_ball", "_end_intro", "_intro_to_idle", "_overlay_anchor", "_paint_intro_flash")
W, HEIGHT, PW = 1100, 420, 300
finja = H.finja3d(reg, max_texture=256)
finja.set_props(reg.props())

for side in (-1, 1):
    f = Window()
    f.brain_timer, f.action_timer = H.Timer(), H.Timer()
    f.stats, f.logic = Stats(), H.Logic()
    f.current_state = V.STATE_START_ANIM
    f.current_walk_phase, f.is_walking_to_climb, f._peek_pending = None, False, False
    f._scene, f._intro, f._gait = None, None, "walk"
    f._set_animation = lambda key: None
    f.bubble, f.stage_widget, f.visible = Bubble(), Stage(), False
    f.isVisible = lambda: f.visible
    f.BUEHNEN_BREITE, f.pet_width, f.pet_height = W, PW, PW
    f.ground_y = HEIGHT - PW
    f.pet_x, f.pet_y = (W - PW) / 2, f.ground_y
    f.finja3d = finja
    finja.set_spawn(1.0)
    finja.set_free_props([])
    V.random.choice = lambda seq: side
    name = "links" if side < 0 else "rechts"

    check(f"[{name}] Intro startet (Debug-Taste)", f._start_ball_intro(force=True))
    check(f"[{name}] Zustand Ball-Intro", f.current_state == V.STATE_BALL_INTRO)
    for _ in range(3):                      # Fenster noch unsichtbar: nichts laeuft
        f._advance_intro()
        clock.t += 1 / 30
    check(f"[{name}] wartet aufs Fenster", f._intro["start"] is None and not f.bubble.said)
    f.visible = True
    seen, ball_seen, max_flash = [], False, 0.0
    for i in range(int(12 * 30)):
        if f._intro is not None:
            f._advance_intro()
            frame = f._intro["frame"] if f._intro else None
            if frame is not None:
                if not seen or seen[-1] != frame.phase:
                    seen.append(frame.phase)
                max_flash = max(max_flash, frame.flash)
        if f._scene is not None and f.current_state == f._scene["state"]:
            f._advance_scene()
        ball_seen |= bool(finja.free_props)
        finja.frame(1 / 30, "idle", 1, (PW, PW))
        clock.t += 1 / 30
        if f._intro is None and f._scene is None and f.current_state == V.STATE_IDLE_SAFE_LOOP:
            break
    info(f"[{name}] Phasen: {seen}, nach {i / 30:.1f} s fertig")
    check(f"[{name}] alle Phasen gespielt", [p for p in B.PHASES if p != "done"] == [p for p in seen if p != "done"],
          seen)
    check(f"[{name}] Ball war zu sehen, Lichtblitz kam", ball_seen and max_flash > 0.5, (ball_seen, max_flash))
    check(f"[{name}] Sprechblase einmal: 'Finja, dein Auftritt!'", f.bubble.said == ["Finja, dein Auftritt!"],
          f.bubble.said)
    check(f"[{name}] danach normal: Idle, Brain an, Finja ganz, kein Ball", f._intro is None
          and f.current_state == V.STATE_IDLE_SAFE_LOOP and f.brain_timer.on and finja.spawn_scale == 1.0
          and not finja.free_props, (f.current_state, f.brain_timer.on, finja.spawn_scale, finja.free_props))

finja.close()
H.finish()
