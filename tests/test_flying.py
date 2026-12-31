"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_flying
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Physik mit echter Finja3D (Fake-Fenster, Echtzeit): Abflug von der Wand und Landung, Greifen im Flug, Decke entlang hangeln, Hervorlugen am Rand ...

  New in v0.10.0:
    - Laeuft auf der Test-Uhr (fake_clock) statt in Echtzeit.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Physik mit echter Finja3D (Fake-Fenster, Echtzeit): Abflug von der Wand und Landung, Greifen im Flug,
Decke entlang hangeln, Hervorlugen am Rand, Humpeln wenn krank, Hochheben und Werfen.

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

import collections
import random

from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication
app = QApplication([])

import mod_loader
import pet_logic as PL
import vpet_app as V

clock = H.fake_clock(V)

reg = mod_loader.load_mods()
finja = H.finja3d(reg)


class Stats:
    now_work = None


def apply(self, d):
    """Wie _apply_animation_decision, nur der Teil fuers Laufen."""
    self._peek_pending = False
    self.current_state, self.current_walk_phase = d.state, "B"
    self.current_walk_target_x = d.walk.center_x - self.pet_width // 2
    self.current_walk_direction = d.walk.direction


Window = H.window_class("_handle_physics", "_start_flying", "_land_flying", "_check_landing_done", "_start_ceiling",
                        "_advance_ceiling", "_drop_from_ceiling", "_maybe_peek", "_advance_walk_position",
                        "_start_peek", "_advance_peek", "_leave_peek", "_begin_raise", "_drag_raised",
                        "_release_raised", "_react_3d")
Window._apply_animation_decision = apply


def make():
    """Buehne 1920x1080, Finja 400 px, Raender 50 px im Bild."""
    f = Window()
    f.BUEHNEN_BREITE, f.BUEHNEN_HOEHE = 1920, 1080
    f.pet_width = f.pet_height = 400
    f.wall_left_x, f.wall_right_x = 50 - 200, 1920 - 50 - 200
    f.ceiling_y, f.ground_y = 50 - 200, 1080 - 400
    f.current_gravity, f.current_scale_factor, f._tick_factor = V.GRAVITY, V.SCALE_FACTOR, 1.0
    f.pet_vx = f.pet_vy = 0.0
    f.is_on_ground, f.current_walk_direction, f._landing_until = True, 1, None
    f.brain_timer = f.action_timer = H.Timer()
    f.stats = Stats()
    f.logic = PL.PetLogic.__new__(PL.PetLogic)
    f.logic.manifest = {"Move.Walk.Left.B_Nomal": 1, "Move.Walk.Right.Loop": 1}
    f.logic.mood = "Nomal"
    f.logic.get_safe_loop = lambda: "idle"
    f.logic.get_animation_for_action = lambda *a: None
    f.animations_data = {}
    f._set_animation = lambda key: None
    f._ceiling_clock, f._wall_to_ceiling, f._ceiling_left = V.QElapsedTimer(), False, 0.0
    f._peek_pending, f._peek_side, f._peek_until, f._peek_leave_at = False, 1, 0.0, None
    f.current_walk_target_x, f.current_walk_speed, f.current_walk_phase = None, V.WALK_SPEED_3D, None
    f.current_anim_key, f.mood, f._gait, f._gait_wait_until, f._raise_moved_at = "Move.Walk.Right.Loop", "Nomal", "walk", 0.0, 0.0
    f.settings = {"throw_speed": 40}
    f._raise_track, f._raise_timer = collections.deque(maxlen=12), H.Timer()
    f.bubbles = []
    f._bubble_event = f.bubbles.append
    finja.stop()
    finja.set_limp(0.0)
    f.finja3d = finja
    return f


def states_step(f):
    if f.current_state == V.STATE_CLIMBING_CEILING:
        f._advance_ceiling()
    elif f.current_state == V.STATE_PEEKING:
        f._advance_peek()
    elif f.current_state == V.STATE_WALKING:
        f._advance_walk_position()


def run(f, ticks, until=None, extra=None):
    """Physik + Animation im Echtzeit-Takt. Liefert die Folge der Zustaende und die gesehenen Animationen."""
    states, actions = [], set()

    def step(_i):
        f._handle_physics()
        f._check_landing_done()
        (extra or states_step)(f)
        allowed = V.ANIMATION_STATES.get(finja.action, ())
        if finja.action is not None and f.current_state not in allowed:
            finja.stop()
        finja.frame(1 / 30, V.STATE_3D_MODES.get(f.current_state, "idle"), f.current_walk_direction, (200, 200))
        if not states or states[-1] != f.current_state:
            states.append(f.current_state)
        actions.add(finja.action)
        return not (until and until(f))

    H.realtime(ticks, step)
    return states, actions


random.seed(1)
V.FLY_CHANCE = 1.0
f = make()
f.current_state, f.is_on_ground = V.STATE_CLIMBING_WALL, False
f.wall_left_x, f.wall_right_x, f.ground_y = -50, 1700, 800
f.pet_x, f.pet_y = 1650.0, 150.0
check("Abflug von der Wand", f._start_flying(-1))
states, actions = run(f, 400, until=lambda f: f.current_state == V.STATE_IDLE_SAFE_LOOP and finja.action is None)
info("Zustaende:", [s.replace("STATE_", "") for s in states])
check("Flug -> Landung -> Idle", states[:2] == [V.STATE_FLYING, V.STATE_LANDING] and states[-1] == V.STATE_IDLE_SAFE_LOOP,
      states)
check("gelandet am Boden, weiter links", f.pet_y == f.ground_y and f.pet_x < 1650 and "fly" in actions)

f._start_flying(-1)
finja.frame(1 / 30, "fall", -1, (200, 200))
f.current_state = V.STATE_RAISED   # gegriffen
run(f, 15, extra=lambda f: None)
check("im Flug gegriffen: Flug-Animation hoert auf", finja.action != "fly", finja.action)

f = make()
f.current_state, f.is_on_ground = V.STATE_CLIMBING_WALL, False
f.pet_x, f.pet_y = -260.0, 20.0
f._start_ceiling(1)
ys = []
states, actions = run(f, 330, extra=lambda f: (states_step(f), ys.append(f.pet_y)
                                                if f.current_state == V.STATE_CLIMBING_CEILING else None))
target = -f.pet_height * V.CEILING_GRIP_SHARE
info(f"Decke: y {ys[0]:.0f} -> {min(ys):.0f} (Ziel {target:.0f})")
check("an der Decke bis zur Griffhoehe hoch", abs(min(ys) - target) <= 1)
check("Decke entlang nach rechts, dann losgelassen", "ceiling" in actions and V.STATE_FLYING in states
      and f.pet_x > 0, (states, f.pet_x))

f = make()
f.pet_x, f.pet_y = 500.0, f.ground_y
f.pet_x_mid = f.pet_x + f.pet_width / 2
V.PEEK_CHANCE, V.PEEK_SECONDS = 1.0, (2.5, 2.5)
decision, peek = f._maybe_peek(f.logic.walk_decision(1200, 1))
check("Spaziergang wird zu Verstecken am linken Rand", peek and decision.walk.direction == -1)
f._apply_animation_decision(decision)
f._peek_pending = peek
f.peeked = False


def peek_step(f):
    states_step(f)
    f.peeked = f.peeked or f.current_state == V.STATE_PEEKING


states, actions = run(f, 600, extra=peek_step, until=lambda f: f.peeked and f.current_state == V.STATE_WALKING
                      and f.wall_left_x <= f.pet_x)
check("lugt hervor (peek)", V.STATE_PEEKING in states and "peek" in actions, states)
check("kommt danach wieder ganz ins Bild", f.wall_left_x <= f.pet_x <= f.wall_right_x, f.pet_x)

walked = {}
for ill in (False, True):
    f = make()
    f.pet_x, f.pet_y, f.current_state, f.current_walk_phase = 0.0, f.ground_y, V.STATE_WALKING, "B"
    f.current_walk_target_x = 1500
    finja.set_limp(V.LIMP_ILL if ill else 0.0)
    for _ in range(90):
        f._advance_walk_position()
        finja.frame(1 / 30, "walk", 1, (200, 200), (3, 0))
    walked[ill] = f.pet_x
finja.set_limp(0.0)
info(f"in 3 s: gesund {walked[False]:.0f} px, krank {walked[True]:.0f} px")
check("krank humpelt langsamer", walked[True] < 0.85 * walked[False])

f = make()
f.pet_x, f.pet_y, f.current_state = 800.0, f.ground_y, V.STATE_IDLE_SAFE_LOOP
f.is_walking_to_climb, f.current_action_base = False, None
f._begin_raise(QPointF(1000, 900))
finja.frame(1 / 30, "fall", 1, (200, 200))
check("gegriffen -> RAISED/raised", f.current_state == V.STATE_RAISED and finja.action == "raised")
for k in range(12):
    f._drag_raised(QPointF(1000 + 30 * k, 900 - 25 * k))
    clock.sleep(1 / 30)
f._release_raised()
check("seitlich geworfen -> fliegt nach rechts oben", f.current_state == V.STATE_FLYING and f.pet_vx > 5
      and f.pet_vy < 0, (f.current_state, f.pet_vx, f.pet_vy))
states, _ = run(f, 200, until=lambda f: f.current_state == V.STATE_IDLE_SAFE_LOOP and finja.action is None)
check("Wurf endet am Boden in Idle", states[-1] == V.STATE_IDLE_SAFE_LOOP and f.pet_y == f.ground_y, states)
check("Sprechblasen: hochgehoben + geworfen", f.bubbles == ["pickup", "thrown"], f.bubbles)
finja.close()
H.finish()
