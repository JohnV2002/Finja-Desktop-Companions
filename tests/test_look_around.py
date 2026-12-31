"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_look_around
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Umschauen: Kopf, Augen, Haende, Fuesse, Bildrand und Idle-Geste.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Umschauen: Kopf, Augen, Haende, Fuesse, Bildrand und Idle-Geste.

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
from types import SimpleNamespace

import numpy as np
from PySide6.QtWidgets import QApplication
app = QApplication([])

import mod_loader
import ui_text
import vpet_app as V
from render3d import actions
from render3d.pose import EYE_YAW_MAX

H.fake_clock(V)
reg = mod_loader.load_mods()
ui_text.install(reg, "de")
fin = H.finja3d(reg, 256)
ANIM = "look_around"
STEP = 1 / 30
A, B, C = (fin.phase_seconds(ANIM, p) for p in "ABC")
BROW = (0.05, 1.195, 0.15)       # vor der Stirn ueber dem linken Auge (Ruhepose, m)
CHIN = (0.028, 1.043, 0.108)     # Kinn neben der Mitte


def tick(direction, size=64):
    return fin.frame(STEP, "idle", direction, (size, size))


def node(name):
    return fin.pose.globals[fin.pose.node(name)]


def on_head(point, m):
    """Punkt am Kopf der Ruhepose -> wo er jetzt ist (m = Spiegelung fuer die Blickrichtung)."""
    head = fin.pose.node("Head")
    return (fin.pose.globals[head] @ np.linalg.inv(fin.pose.rest_globals[head]) @ np.append(np.array(point) * m, 1))[:3]


def head_yaw():
    """Wohin ihr Gesicht im Bild zeigt (Grad, + = nach rechts)."""
    head = fin.pose.node("Head")
    front = (fin.model_matrix() @ fin.pose.globals[head] @ np.linalg.inv(fin.pose.rest_globals[head]))[:3, 2]
    return float(np.degrees(np.arctan2(front[0], front[2])))


eyes_seen = {}
for direction, label in ((1, "rechts"), (-1, "links")):
    m = np.array((direction, 1, 1))
    left, side = ("Left", "L") if direction == 1 else ("Right", "R")
    fin.stop()
    for _ in range(60):
        tick(direction)
    fin.play(ANIM)
    feet, brow, chin, yaws, eyes, edge = [], [], [], [], [], 0
    for i in range(int((A + B + C) / STEP) + 60):
        now = i * STEP
        if now >= A + B - 0.1 and not fin.finishing:
            fin.finish(ANIM)
        big = i % 5 == 0
        image = tick(direction, 200 if big else 64)
        if big:
            raw = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
            alpha = raw[:, 3:4 * image.width():4]
            edge = max(edge, alpha[0].max(), alpha[:, 0].max(), alpha[:, -1].max())
        b = now - A
        if 0 <= b <= B:
            feet.append(np.r_[node("LeftFoot")[:3, 3], node("RightFoot")[:3, 3]])
            yaws.append((b, head_yaw() * direction))
            eyes.append((b, fin.eyes[0] / EYE_YAW_MAX * direction))
        palm = fin._palms["left" if direction == 1 else "right"]
        if 0.75 <= b <= 2.4:
            brow.append(np.linalg.norm((fin.pose.globals[palm[0]] @ palm[1])[:3, 3] - on_head(BROW, m)))
        if 5.9 <= b <= 8.0:
            chin.append(np.linalg.norm(node(f"Index.{side}.03")[:3, 3] - on_head(CHIN, m)))
    slide = float(np.ptp(np.array(feet), axis=0).max())
    first = max(y for t, y in yaws if t < 2.5)
    second = min(y for t, y in yaws if 3.5 < t < 5.0)
    info(f"{label}: Fuesse (mm)", round(slide * 1000, 1), "Hand-Stirn (mm)", round(max(brow) * 1000),
         "Finger-Kinn (mm)", round(max(chin) * 1000), "Kopf (Grad)", round(first), round(second))
    check(f"Fuesse ({label}): rutschen nicht", slide < 0.005, round(slide, 4))
    check(f"Umschauen ({label}): erst in Blickrichtung, dann zur anderen Seite", 25 < first < 75 and -75 < second < -25,
          (first, second))
    check(f"Ausschau ({label}): Hand bleibt vor der Stirn", max(brow) < 0.04, round(float(max(brow)), 3))
    check(f"Nachdenken ({label}): Finger am Kinn", max(chin) < 0.045, round(float(max(chin)), 3))
    glance = [next(e for t, e in eyes if t >= at) for at in (6.3, 6.9, 8.05)]
    check(f"Seitenblick ({label}): Augen erst zurueck, dann nach vorn, dann geradeaus",
          glance[0] < -0.8 and glance[1] > 0.8 and abs(glance[2]) < 0.2, glance)
    check(f"Umschauen ({label}): nichts wird am Rand abgeschnitten", edge < 40, edge)
    check(f"Umschauen ({label}): danach ist sie wieder frei", fin.action is None, fin.action)
follow = []
fin.frame(STEP, "idle", 1, (64, 64), cursor=(32, 20))     # erst eine Bewegung zaehlt, eine liegende Maus nicht
for x in (0, 200):                                        # Maus links, dann rechts von ihr
    for i in range(45):
        fin.frame(STEP, "idle", 1, (64, 64), cursor=(x, 20))
    follow.append(fin.eyes[0])
check("danach folgen die Augen wieder der Maus", follow[0] < -EYE_YAW_MAX and follow[1] > follow[0] + 2 * EYE_YAW_MAX, follow)


def parses(value):
    try:
        actions.parse({"id": "t", "phases": {"A": {"keys": [{"t": 0, "eyes": value}]}}})
    except ValueError:
        return False
    return True


check("eyes: [zur Seite, hoch] von -1 bis 1, sonst abgelehnt",
      parses([1, -1]) and parses([0, 0.5]) and not parses(1) and not parses([0]) and not parses([0, 2])
      and not parses([0, 0, 0]) and not parses("links"))

# --- In der App ---
Window = H.window_class("_play_scene", "_advance_scene", "_end_scene", "_try_idle_animation")
f = Window()
f.brain_timer, f.action_timer, f.logic = H.Timer(), H.Timer(), H.Logic()
f.finja3d = fin
f._set_animation = lambda key: None
f._react_3d = lambda *args: None
f.stats = SimpleNamespace(feeling=50, now_work=None)
mood = ["normal"]
f._mood_3d = lambda: mood[0]
V.IDLE_ANIM_CHANCE = 1.0
real, seen = random.choices, {}


def pick(name):
    """Idle-Geste bei dieser Laune starten; Umschauen gewinnt. Rueckgabe: Gewicht."""
    mood[0], f.current_state, f._scene = name, V.STATE_IDLE_SAFE_LOOP, None
    fin.stop()
    seen.clear()
    random.choices = lambda options, weights: (seen.update({o[0]: w for o, w in zip(options, weights)})
                                               or [o for o in options if o[0] == ANIM] or options[:1])
    try:
        f._try_idle_animation()
    finally:
        random.choices = real
    return seen.get(ANIM, 0.0)


chance = {name: pick(name) for name in ("bored", "ill", "tired", "normal")}
check("Idle: oefter bei Langeweile, nie krank oder muede",
      chance["bored"] > chance["normal"] > 0 and not chance["ill"] and not chance["tired"], chance)
check("Idle startet das Umschauen", f._scene is not None and f._scene["id"] == ANIM, f._scene)


def step(_i):
    f._advance_scene()
    tick(1)
    return f._scene is not None


ticks = H.realtime(int((A + B + C + 3) * 30), step)
check("Szene laeuft genau einmal ganz durch und endet im Idle", abs(ticks / 30 - (A + B + C)) < 0.4
      and f.current_state == V.STATE_IDLE_SAFE_LOOP, round(ticks / 30, 1))
fin.close()
H.finish()
