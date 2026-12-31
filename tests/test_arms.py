"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_arms
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Natuerliche Arme: kein Arm im Bauch, kein abgeknicktes Handgelenk; beim Gaehnen geht der Mund auf.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Natuerliche Arme: kein Arm im Bauch, kein abgeknicktes Handgelenk; beim Gaehnen geht der Mund auf.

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

import numpy as np
from PySide6.QtWidgets import QApplication
app = QApplication([])

import mod_loader
import vpet_app as V

H.fake_clock(V)
reg = mod_loader.load_mods()
fin = H.finja3d(reg, 256)
fin.set_props(reg.props())
STEP = 1 / 30


def unit(v):
    return v / np.linalg.norm(v)


def node(name):
    return fin.pose.globals[fin.pose.node(name)]


def arm(side):
    """(Knick des Handgelenks in Grad, wie tief der Arm im Rumpf steckt in m)."""
    shoulder, elbow, wrist = (node(side + b)[:3, 3] for b in ("Arm", "ForeArm", "Hand"))
    bend = np.degrees(np.arccos(np.clip(unit(node(side + "ForeArm")[:3, 1]) @ unit(node(side + "Hand")[:3, 1]), -1, 1)))
    deep = 0.0
    for x, y, z in (shoulder + (elbow - shoulder) * 0.8, elbow, elbow + (wrist - elbow) * 0.4):
        if 0.70 < y < 0.95:                     # Rumpf: Ellipse, halb so breit wie die Bluse
            deep = max(deep, 0.09 * (1 - np.hypot(x / 0.09, (z - 0.005) / 0.075)))
    return bend, deep


# Animation: (Arm, der etwas tut, groesster erlaubter Knick)
for anim, side, most in (("heart", "Left", 45), ("newyear", "Left", 30), ("bubbles", "Right", 45), ("bubbles", "Left", 30)):
    for direction, label in ((1, "rechts"), (-1, "links")):
        real = side if direction == 1 else {"Left": "Right", "Right": "Left"}[side]
        fin.stop()
        for _ in range(40):
            fin.frame(STEP, "idle", direction, (32, 32))
        fin.play(anim)
        a, b = fin.phase_seconds(anim, "A"), fin.phase_seconds(anim, "B")
        found = []
        for i in range(int((a + b) / STEP) - 3):
            fin.frame(STEP, "idle", direction, (32, 32))
            if i * STEP > 0.7:
                found.append((*arm(real), round(i * STEP, 2)))
        bend, deep = max(found), max(found, key=lambda f: f[1])
        info(anim, side, label, "Handgelenk", round(bend[0]), "Grad, im Rumpf", round(deep[1] * 1000), "mm")
        check(f"{anim} ({side}, {label}): das Handgelenk bricht nicht ab", bend[0] < most, (round(bend[0]), bend[2]))
        check(f"{anim} ({side}, {label}): der Arm steckt nicht im Bauch", deep[1] < 0.02, (round(deep[1], 3), deep[2]))

fin.stop()
fin.play("yawn")
mouth = []
for i in range(int(fin.phase_seconds("yawn", "A") / STEP)):
    fin.frame(STEP, "idle", 1, (32, 32))
    mouth.append(fin._action_mouth)
wide = [m > 0.7 for m in mouth]
check("Gaehnen: der Mund geht zweimal weit auf und wieder zu",
      sum(b and not a for a, b in zip(wide, wide[1:])) == 2 and mouth[-1] < 0.1, round(max(mouth), 2))
fin.close()
H.finish()
