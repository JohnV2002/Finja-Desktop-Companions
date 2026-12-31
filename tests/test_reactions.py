"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_reactions
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Reaktionen mit echter Finja3D (Fake-Fenster, Echtzeit): Sprechen, Mood, Level-up, Tanzen zur Musik, Rennen, Krabbeln und Hochheben mitten im Krabbeln.

  New in v0.10.0:
    - Laeuft auf der Test-Uhr (fake_clock) statt in Echtzeit.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Reaktionen mit echter Finja3D (Fake-Fenster, Echtzeit): Sprechen, Mood, Level-up, Tanzen zur Musik,
Rennen, Krabbeln und Hochheben mitten im Krabbeln.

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
from collections import deque

from PySide6.QtWidgets import QApplication
app = QApplication([])

import audio_meter
import mod_loader
import vpet_app as V
from voice import lipsync

clock = H.fake_clock(V, lipsync)

reg = mod_loader.load_mods()


class Stats:
    now_work = None
    mode = "Nomal"

    def cal_mode(self):
        return self.mode

    def is_exhausted(self):
        return False


class Walk:
    def __init__(self, center_x, direction):
        self.center_x, self.direction, self.is_climbing = center_x, direction, False


class Decision:
    def __init__(self, state, walk=None):
        self.state, self.walk, self.animation, self.action_base = state, walk, None, None


class Track:
    duration = 2.0

    def sample(self, t):
        return {}


class Meter:
    level = 0.2

    music = True

    def peak(self):
        return self.level

    def music_peak(self):
        return self.level if self.music else 0.0

    def close(self):
        pass


Window = H.window_class("_play_scene", "_advance_scene", "_end_scene", "_sync_sleep_3d", "_react_3d",
                        "_scene_slot_free", "_maybe_say_gesture", "_sync_raised_3d", "_pick_gait", "_set_gait",
                        "_sync_mood_from_stats", "_poll_music", "_music_share", "_close_music_meter",
                        "_advance_walk_position", "_apply_animation_decision", "_mode_3d", "_debug_crawl")
f = Window()
f.brain_timer, f.action_timer, f.stats, f.logic = H.Timer(), H.Timer(), Stats(), H.Logic()
f.current_state = V.STATE_IDLE_SAFE_LOOP
f.current_walk_phase, f.is_walking_to_climb, f._peek_pending, f._scene = None, False, False, None
f.mood, f._mood_seen = "Nomal", False
f._gait, f._gait_wait_until, f._raise_moved_at, f._dance_after = "walk", 0.0, 0.0, 0.0
f._music_samples, f._music_timer = deque(maxlen=50), H.Timer()
f.settings = {"dance_to_any_sound": False}
f.pet_x, f.pet_width, f.BUEHNEN_BREITE = 400.0, 300, 1600
f.wall_left_x, f.wall_right_x = 0, 1300
f.current_walk_speed, f.current_scale_factor, f._tick_factor = V.WALK_SPEED_3D, V.SCALE_FACTOR, 1.0
f.current_anim_key, f.animations_data = "x.B_1", {}
f.current_walk_target_x, f.current_walk_direction = None, 1
f.said = []
f._say = lambda text, seconds=0: f.said.append(text)
mood3d = ["normal"]
f._mood_3d = lambda: mood3d[0]
f._set_animation = lambda key: None
f.finja3d = H.finja3d(reg)
fin = f.finja3d


def run(ticks, extra=None):
    """Echtzeit-Takt wie in der App. Liefert (gesehene Animationen, gesehene Gangarten)."""
    actions, gaits = set(), set()

    def step(i):
        if extra:
            extra(i)
        if f.current_state == V.STATE_WALKING and f.current_walk_phase == "B":
            f._advance_walk_position()
        f._maybe_say_gesture()
        if f._scene is not None and f.current_state == f._scene["state"]:
            f._advance_scene()
        allowed = V.ANIMATION_STATES.get(fin.action, (V.STATE_ANIM_3D,))
        if fin.action is not None and f.current_state not in allowed:
            fin.stop()
        f._sync_raised_3d()
        fin.set_run(f._gait == "run" and f.current_state == V.STATE_WALKING)
        fin.frame(1 / 30, f._mode_3d(), f.current_walk_direction, (200, 200))
        actions.add(fin.action)
        gaits.add(f._gait)

    H.realtime(ticks, step)
    return actions, gaits


def idle():
    return f.current_state == V.STATE_IDLE_SAFE_LOOP and fin.action is None and f._scene is None


V.SAY_SERIOUS_CHANCE = {}        # die ernste Geste ist Zufall, siehe test_say_serious
lipsync.start(Track(), 0.1)
seen, _ = run(110)
check("Sprechen -> say_self, danach Idle", "say_self" in seen and idle(), seen)
mood3d[0] = "sad"
lipsync.start(Track())
seen, _ = run(110)
mood3d[0] = "normal"
check("Sprechen traurig -> say_shy", "say_shy" in seen and idle(), seen)

f._sync_mood_from_stats()
check("erster Mood-Abgleich spielt nichts", f._scene is None)
f.stats.mode = V.MODE_HAPPY
f._sync_mood_from_stats()
seen, _ = run(90)
check("Mood hoch -> mood_up", "mood_up" in seen and idle(), seen)
f.stats.mode = V.MODE_POOR
f._sync_mood_from_stats()
seen, _ = run(150)
check("Mood runter -> mood_down", "mood_down" in seen and idle(), seen)
f.mood, f.stats.mode = "Nomal", "Nomal"

check("Szenen-Platz frei", f._scene_slot_free())
f._play_scene(V.LEVELUP_ANIMATION, V.LEVELUP_LOOP_S)
seen, _ = run(140)
check("Level-up spielt und endet", "levelup" in seen and idle(), seen)

f._music_meter = meter = Meter()


def music(i):
    if i % 3 == 0:
        f._poll_music()
    if i == 240:
        meter.level = 0.0


seen, _ = run(340, music)
check("5 s laute Musik -> tanzen, leise -> Idle", "dance" in seen and idle(), seen)
check("danach Tanz-Pause", f._dance_after > clock.monotonic())
f._dance_after, meter.level, meter.music = 0.0, 0.2, False
seen, _ = run(240, lambda i: f._poll_music() if i % 3 == 0 else None)
check("YouTube-Video oder Spiel (Ton, aber keine Musik): sie tanzt nicht", "dance" not in seen, seen)
f.settings["dance_to_any_sound"] = True
f._music_samples.clear()
seen, _ = run(340, music)
check("... ausser man stellt es ein", "dance" in seen and idle(), seen)
check("Musik erkennen: Programme und Musikseiten ja, YouTube-Video nein",
      audio_meter.is_music("spotify", ()) and audio_meter.is_music("chrome", ["Lied - YouTube Music - Google Chrome"])
      and not audio_meter.is_music("chrome", ["Lustige Katzen - YouTube - Google Chrome"])
      and not audio_meter.is_music("vlc", ["Film"]))
info(f"naechster Tanz fruehestens in {f._dance_after - clock.monotonic():.0f} s")

random.seed(0)
V.RUN_CHANCE = {"normal": 1.0}
f.pet_x = 300
f._apply_animation_decision(Decision(V.STATE_WALKING, Walk(1000, 1)))
f.current_walk_phase = "B"
_, gaits = run(150)
check("Rennen: Gangart run, Ziel erreicht", "run" in gaits and f.current_state == V.STATE_IDLE_SAFE_LOOP
      and f.pet_x > 700, (gaits, f.current_state, f.pet_x))

V.RUN_CHANCE, V.CRAWL_CHANCE = {}, 1.0
f.pet_x = 300
f._apply_animation_decision(Decision(V.STATE_WALKING, Walk(700, 1)))
f.current_walk_phase = "B"
seen, gaits = run(330)
check("Krabbeln: crawl gespielt, vorangekommen", "crawl" in seen and "crawl" in gaits and f.pet_x > 400,
      (seen, gaits, f.pet_x))

f.current_state = V.STATE_IDLE_SAFE_LOOP
f.pet_x = 300
f._apply_animation_decision(Decision(V.STATE_WALKING, Walk(700, 1)))
f.current_walk_phase = "B"
run(40)
f.current_state = V.STATE_RAISED
f._raise_moved_at = clock.monotonic()
fin.play(V.RAISE_ANIMATION)
seen, _ = run(60, lambda i: setattr(f, "_raise_moved_at", clock.monotonic()) if i < 20 else None)
check("mitten im Krabbeln hochgehoben -> raised, still gehalten -> raised_still",
      {"raised", "raised_still"} <= seen and "crawl" not in seen, seen)
check("gehalten: Brain aus", not f.brain_timer.on)
fin.close()
H.finish()
