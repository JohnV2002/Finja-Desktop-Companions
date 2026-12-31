"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_model
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Finjas Modell: Aermel haengen gleichmaessig am Arm, Streifen und Haare sind sauber bemalt.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Finjas Modell: Aermel haengen gleichmaessig am Arm, Streifen und Haare sind sauber bemalt.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import os
import sys

import _harness as H
from _harness import check, info

import numpy as np
from PySide6.QtWidgets import QApplication
app = QApplication([])

import mod_loader
import vpet_app as V

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "werkzeuge"))
import paint_fix
from render3d.gltf_model import load_glb
from render3d.pose import Pose

H.fake_clock(V)
model = load_glb(mod_loader.load_mods().character().model_path)
paint = paint_fix.Paint(model)
prim, pose = paint.prim, Pose(model)
names = [model.nodes[j].name for j in model.skin_joints]
weights = np.zeros((len(prim.positions), len(names)))
for k in range(4):
    np.add.at(weights, (np.arange(len(weights)), prim.joints[:, k].astype(int)), prim.weights[:, k])
check("Gewichte: jeder Punkt hat zusammen 1", np.abs(weights.sum(axis=1) - 1).max() < 0.01)


def joint(name):
    return pose.rest_globals[pose.node(name)][:3, 3]


for side in ("Left", "Right"):
    arm = [names.index(side + b) for b in ("Arm", "ForeArm", "Hand")]
    start, wrist = joint(side + "Arm"), joint(side + "Hand")
    along = (prim.positions - start) @ ((wrist - start) / np.linalg.norm(wrist - start))
    sleeve = (weights[:, arm].sum(axis=1) > 0.35) & (along > 0.16)
    loose = 1 - weights[sleeve][:, arm].sum(axis=1)
    ring = max(float(weights[sleeve & (np.abs(along - t) < 0.004)][:, arm[2]].std()) for t in np.arange(0.27, 0.33, 0.01))
    info(side, "Punkte", int(sleeve.sum()), "am Rumpf", round(float(loose.max()), 3), "Streuung im Ring", round(ring, 3))
    check(f"Aermel ({side}): unter der Achsel haengt nichts mehr am Rumpf", loose.max() < 0.02, round(float(loose.max()), 3))
    check(f"Buendchen ({side}): folgt der Hand rundherum gleich stark", ring < 0.06, round(ring, 3))

# Streifen am Kragen: entlang der gemalten Linie muss die Textur ueberall weiss sein, ohne Luecke.
m = paint.middle
rows, cols, at = paint.texels(np.flatnonzero((m[:, 1] > .89) & (m[:, 1] < 1.03) & (np.abs(m[:, 0]) < .12)
                                             & (m[:, 2] > -.03) & paint.body))
color = paint.rgb[rows, cols].astype(int)
above, _ = paint_fix.surface(at, [0, 2], 1)
for side in (1, -1):
    gaps = 0
    for x, z in paint_fix.curve(paint_fix.COLLAR, 40)[8:-4] * (side, 1.0):
        spot = above & (np.abs(at[:, 0] - x) < .0008) & (np.abs(at[:, 2] - z) < .0008)
        gaps += int(np.median(color[spot].min(axis=1)) < 200) if spot.any() else 1
    check(f"Kragenstreifen ({'links' if side > 0 else 'rechts'}): laeuft ohne Luecke ueber die Schulter", gaps == 0, gaps)

rows, cols, at = paint.texels(np.flatnonzero((np.abs(m[:, 0]) < .018) & (m[:, 1] > 1.2) & (m[:, 2] > -.06) & (m[:, 2] < .05)))
orange = float((paint.rgb[rows, cols][:, 1] < 185).mean())
check("Scheitel: kein oranger Fleck zwischen den Ohren", orange < 0.01, round(orange, 3))
H.finish()
