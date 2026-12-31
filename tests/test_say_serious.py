"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_say_serious
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Ernst reden: verschraenkte Arme, Blick, Bildrand und wann sie es beim Sprechen macht.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Ernst reden: verschraenkte Arme, Blick, Bildrand und wann sie es beim Sprechen macht.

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
import vpet_app as V

H.fake_clock(V)
reg = mod_loader.load_mods()
fin = H.finja3d(reg, 256)
fin.set_props(reg.props())
fin.set_mood("normal")
ANIM = V.SAY_SERIOUS_ANIMATION
STEP = 1 / 30
A, B, C = (fin.phase_seconds(ANIM, p) for p in "ABC")
CHEST_M = 0.115                  # so weit vorn liegt die Brust (z, Ruhepose)


def tick(direction, size=64):
    return fin.frame(STEP, "idle", direction, (size, size))


def joint(name):
    """Gelenk im Raum des Oberkoerpers (Ruhepose), damit Atmen und Drehen nicht mitzaehlen."""
    spine = fin.pose.node("Spine")
    local = np.linalg.inv(fin.pose.globals[spine] @ np.linalg.inv(fin.pose.rest_globals[spine]))
    return (local @ np.append(fin.pose.globals[fin.pose.node(name)][:3, 3], 1.0))[:3]


def palm(side):
    spine = fin.pose.node("Spine")
    local = np.linalg.inv(fin.pose.globals[spine] @ np.linalg.inv(fin.pose.rest_globals[spine]))
    node, matrix = fin._palms[side]
    return (local @ (fin.pose.globals[node] @ matrix)[:, 3])[:3]


def segment(point, a, b):
    """Abstand eines Punkts von der Strecke a-b."""
    t = np.clip((point - a) @ (b - a) / ((b - a) @ (b - a)), 0.0, 1.0)
    return float(np.linalg.norm(point - a - t * (b - a)))


def between(a, b, c, d):
    """Kleinster Abstand zweier Strecken (abgetastet)."""
    return min(segment(a + t * (b - a), c, d) for t in np.linspace(0, 1, 21))


def closed():
    """Wie weit die Augen zu sind (0..1)."""
    return float(np.max(fin._action_lids))


for direction, label in ((1, "rechts"), (-1, "links")):
    over, under = ("Left", "Right") if direction == 1 else ("Right", "Left")     # oberer und unterer Arm
    fin.stop()
    for _ in range(60):
        tick(direction)
    fin.play(ANIM)
    arms, chest, on_arm, tucked, edge, lids, order = 9.0, 9.0, [], [], 0, [], []
    for i in range(int((A + 2 * B + C) / STEP) + 60):
        now = i * STEP
        if now >= A + 2 * B and not fin.finishing:
            fin.finish(ANIM)
        big = i % 5 == 0
        image = tick(direction, 200 if big else 64)
        if big:
            raw = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
            alpha = raw[:, 3:4 * image.width():4]
            edge = max(edge, alpha[0].max(), alpha[-1].max(), alpha[:, 0].max(), alpha[:, -1].max())
        if fin.action is None or now < 0.2:
            continue                # vorher und nachher mischt sich noch das normale Herumstehen hinein
        elbow_o, wrist_o, elbow_u, wrist_u = (joint(over + "ForeArm"), joint(over + "Hand"),
                                              joint(under + "ForeArm"), joint(under + "Hand"))
        hand_o, hand_u = palm(over.lower()), palm(under.lower())
        arms = min(arms, between(elbow_o, wrist_o, elbow_u, wrist_u), segment(hand_o, elbow_u, wrist_u),
                   segment(hand_u, elbow_o, wrist_o))
        for p in (wrist_o, wrist_u, hand_o, hand_u):
            if abs(p[0]) < 0.08 and p[1] > 0.7:
                chest = min(chest, p[2] - CHEST_M)
        b = now + STEP - A
        if 0.1 < b < 2 * B - 0.1:
            on_arm.append(segment(hand_o, elbow_u, wrist_u))
            tucked.append(segment(hand_u, elbow_o, wrist_o))
            order.append(wrist_o[2] - wrist_u[2])
            lids.append(closed())
    info(f"{label}: Arme zueinander (mm)", round(arms * 1000), "vor der Brust (mm)", round(chest * 1000),
         "Hand auf Arm (mm)", round(min(on_arm) * 1000), round(max(on_arm) * 1000), round(max(tucked) * 1000),
         "oben vor unten (mm)", round(min(order) * 1000))
    check(f"Arme ({label}): verschraenkt, beide Haende liegen am anderen Arm", max(on_arm) < 0.085 and max(tucked) < 0.07,
          (round(max(on_arm), 3), round(max(tucked), 3)))
    check(f"Arme ({label}): der obere liegt vor dem unteren", min(order) > 0.02, round(min(order), 3))
    check(f"Arme ({label}): stecken nie ineinander, auch nicht beim Verschraenken", arms > 0.03, round(arms, 3))
    check(f"Arme ({label}): Haende bleiben vor der Brust", chest > 0.012, round(chest, 3))
    check(f"Blick ({label}): skeptisch, zwischendurch Augen zu", 0.1 < np.median(lids) < 0.5 and max(lids) > 0.8,
          (round(float(np.median(lids)), 2), round(max(lids), 2)))
    check(f"Ernst reden ({label}): nichts wird am Rand abgeschnitten", edge < 40, edge)
    check(f"Ernst reden ({label}): danach ist sie wieder frei", fin.action is None, fin.action)

# --- In der App: beim Sprechen ---
Window = H.window_class("_play_scene", "_advance_scene", "_end_scene", "_maybe_say_gesture")
f = Window()
f.brain_timer, f.action_timer, f.logic = H.Timer(), H.Timer(), H.Logic()
f.finja3d = fin
f._set_animation = lambda key: None
f.stats = SimpleNamespace(now_work=None)
mood, talking = ["normal"], [True]
f._mood_3d = lambda: mood[0]
V.lipsync = SimpleNamespace(speaking=lambda: talking[0])


def gesture(name):
    mood[0], f.current_state, f._scene = name, V.STATE_IDLE_SAFE_LOOP, None
    fin.stop()
    f._maybe_say_gesture()
    return f._scene["id"] if f._scene else None


random.seed(7)
share = {name: sum(gesture(name) == ANIM for _ in range(300)) / 300
         for name in ("normal", "bored", "happy", "sad", "ill", "tired")}
check("Ernst: manchmal normal, oefter gelangweilt, sonst nie", 0.2 < share["normal"] < 0.4 < share["bored"] < 0.6
      and not any(share[n] for n in ("happy", "sad", "ill", "tired")), share)
talking[0] = False
check("Sie redet nicht: keine Geste", gesture("normal") is None)
talking[0] = True
V.SAY_SERIOUS_CHANCE = {"normal": 1.0}
gesture("normal")
SPEECH_S = 6.0


def step(i):
    talking[0] = i / 30 < SPEECH_S
    f._advance_scene()
    tick(1)
    return f._scene is not None


ticks = H.realtime(int((SPEECH_S + 5) * 30), step)
check("dauert so lange wie die Stimme, dann Idle", abs(ticks / 30 - (SPEECH_S + V.HOLD_TAIL_S + C)) < 0.4
      and f.current_state == V.STATE_IDLE_SAFE_LOOP, round(ticks / 30, 1))
fin.close()
H.finish()
