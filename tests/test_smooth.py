"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_smooth
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Weiche Uebergaenge: keine zuckenden Arme, kein Sprung, wenn eine Animation mitten in der Schleife endet.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Weiche Uebergaenge: keine zuckenden Arme, kein Sprung, wenn eine Animation mitten in der Schleife endet.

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
JOLT = 34.0      # Grad pro Bild: so stark darf sich das Tempo eines Knochens von Bild zu Bild aendern
BONES = ["Hips", "Spine01", "Head"] + [s + b for s in ("Left", "Right") for b in (
    "Arm", "ForeArm", "Hand", "UpLeg", "Leg", "Foot")]
NODES = [fin.pose.node(b) for b in BONES]


def tick():
    fin.frame(STEP, "idle", 1, (32, 32))
    m = np.array([fin.pose.globals[n][:3, :3] for n in NODES])
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def jolt(anim, share):
    """Staerkster Ruck (Grad pro Bild) mit Knochen und Zeit, wenn B nach share seiner Laenge beendet wird."""
    fin.stop()
    for _ in range(25):
        tick()
    fin.play(anim)
    a, b, c = (fin.phase_seconds(anim, p) or 0.0 for p in "ABC")
    b = min(b or 2.0, 6.0) * share
    poses = []
    for i in range(int((a + b + c + 0.6) / STEP)):
        if i * STEP >= a + b and not fin.finishing:
            fin.finish(anim)
        poses.append(tick())
    poses = np.array(poses)
    turn = np.einsum("tnji,tnjk->tnik", poses[:-1], poses[1:])
    speed = np.degrees(np.arccos(np.clip((np.trace(turn, axis1=2, axis2=3) - 1) / 2, -1, 1)))
    change = np.abs(np.diff(speed, axis=0))
    t, k = np.unravel_index(change.argmax(), change.shape)
    return round(float(change[t, k]), 1), BONES[k], round((t + 1) * STEP, 2)


# Diese hier zuckten am staerksten (vorher 60 bis 173 Grad pro Bild)
WORST = ("dance", "levelup", "startup", "work_paint", "look_around", "work_calligraphy", "eat_plate", "pinch_left", "meow")
for anim in WORST:
    found = jolt(anim, 0.63)
    info(anim, *found)
    check(f"{anim}: kein Ruck, auch wenn sie mitten in der Schleife aufhoert", found[0] < JOLT, found)

# Haltungen duerfen sich nicht aendern: ist alles ausgeklungen, zeigt jeder Knochen genau dorthin, wo er soll.
fin.stop()
for _ in range(40):
    tick()
fin.play("think")
for _ in range(60):
    tick()
rest = max(float(np.abs(s[2]).max()) for s in fin._smoother._bones.values())
check("Ruhige Haltung: nichts bleibt verdreht", rest < 0.02, round(rest, 4))
fin.stop()
for _ in range(60):
    tick()
check("Danach ist alles vergessen", not fin._smoother._bones, len(fin._smoother._bones))
fin.close()
H.finish()
