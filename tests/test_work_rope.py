"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_work_rope
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Seilspringen: Das Seil haengt an den Griffen und geht nicht durch Finja hindurch; oben wird nichts abgeschnitten.

  New in v0.10.0:
    - Seilspringen (work_rope): Seil an den Griffen, unter den Fuessen und ueber den Ohren durch.
    - Beim Malen, Putzen und Seilspringen schneidet der Fensterrand oben nichts ab.

----------------------------------------------------------------------

Seilspringen: Das Seil haengt an den Griffen und geht nicht durch Finja hindurch; oben wird nichts abgeschnitten.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import _harness as H
from _harness import check

import math

import numpy as np
from PySide6.QtWidgets import QApplication
app = QApplication([])

import mod_loader
import vpet_app as V

H.fake_clock(V)
reg = mod_loader.load_mods()
works = {work["id"]: work for work in reg.works()}
fin = H.finja3d(reg, 64)
fin.set_props(reg.props())
ROPE_ANIM = works["seilspringen"].get("animation")
ROPE, GRIP = fin.prop_model("rope_arc"), fin.prop_model("jump_rope")
ROPE_HANDLE, GRIP_HANDLE = (fin._prop(name)[1] for name in ("rope_arc", "jump_rope"))
# Seil-Raum: Bogen haengt nach unten, Enden bei x = +-ROPE_END auf Hoehe 0. Griff: Oese oben auf der y-Achse.
ROPE_END, LOW = 0.345, float(ROPE.low[1])
EYE = np.array((0, float(GRIP.high[1]), 0, 1.0))


def joint(name):
    return fin.pose.globals[fin.pose.node(name)][:3, 3]


def cut_off(img):
    """Beruehrt etwas Sichtbares den oberen Bildrand?"""
    return any(img.pixelColor(x, 0).alpha() > 20 for x in range(img.width()))


for direction in (1, -1):
    where = "rechts" if direction == 1 else "links"
    fin.play(ROPE_ANIM)
    start = int(fin.phase_seconds(ROPE_ANIM, "A") * 30) + 1
    H.realtime(start, lambda i: fin.frame(1 / 30, "idle", direction, (16, 16)))
    counts, loose, under, over, angles = set(), [], [], [], []
    for i in range(int(fin.phase_seconds(ROPE_ANIM, "B") * 30)):
        fin.frame(1 / 30, "idle", direction, (16, 16))
        held = fin._held_props()
        ropes = [parts[0][1] @ np.linalg.inv(ROPE.parts[0].rest) for handle, parts in held if handle is ROPE_HANDLE]
        eyes = [(parts[0][1] @ np.linalg.inv(GRIP.parts[0].rest) @ EYE)[:3] for handle, parts in held
                if handle is GRIP_HANDLE]
        counts.add((len(ropes), len(eyes)))
        rope = ropes[0]
        ends = [(rope @ np.array((side * ROPE_END, 0, 0, 1.0)))[:3] for side in (1, -1)]
        loose.append(max(min(float(np.linalg.norm(eye - end)) for end in ends) for eye in eyes))
        middle = (rope @ np.array((0, LOW, 0, 1.0)))[:3]
        hang = middle - rope[:3, 3]
        angles.append(math.atan2(-hang[2], -hang[1]))
        if abs(angles[-1]) < math.radians(12):
            under.append(float(min(joint(f"{side}{bone}")[1] for side in ("Left", "Right")
                                   for bone in ("Foot", "ToeBase")) - middle[1]))
        elif abs(angles[-1]) > math.radians(165):
            over.append(float(middle[1] - max(joint(f"Ear.{side}.02")[1] for side in "LR")))
    turns = (np.unwrap(angles)[-1] - angles[0]) / (2 * math.pi)
    steps = np.diff(np.unwrap(angles))
    check(f"Seil: immer genau ein Seil und zwei Griffe ({where})", counts == {(1, 2)}, counts)
    check(f"Seil: es haengt an den Griffen ({where})", max(loose) < 0.035, round(max(loose), 3))
    check(f"Seil: es dreht sich elfmal vorwaerts und nie zurueck ({where})",
          abs(turns - 11) < 0.1 and steps.min() > -0.12, (round(float(turns), 2), round(float(steps.min()), 3)))
    check(f"Seil: beim Sprung sind die Fuesse darueber ({where})", len(under) >= 10 and min(under) > 0.03,
          (len(under), round(min(under, default=9), 3)))
    check(f"Seil: es geht ueber die Ohren ({where})", len(over) >= 8 and min(over) > 0.0,
          (len(over), round(min(over, default=9), 3)))
    fin.stop()
    H.realtime(40, lambda i: fin.frame(1 / 30, "idle", direction, (16, 16)))

# Huepfen darf sie nur so hoch, dass die Ohrspitzen im Fenster bleiben.
for work in ("malen_lernen", "bildschirm_putzen", "seilspringen"):
    name, cut = works[work]["animation"], []
    fin.play(name)
    length = int((fin.phase_seconds(name, "A") + fin.phase_seconds(name, "B")) * 30) + 1
    for i in range(length + 50):
        if i == length:
            fin.finish(name)
        if cut_off(fin.frame(1 / 30, "idle", 1, (146, 146))):
            cut.append(round(i / 30, 2))
    check(f"{works[work]['name']}: oben wird nichts abgeschnitten", not cut, cut[:6])
    fin.stop()
    H.realtime(30, lambda i: fin.frame(1 / 30, "idle", 1, (16, 16)))
check("nach stop() ist alles weggeraeumt", not fin._held_props())
fin.close()
H.finish()
