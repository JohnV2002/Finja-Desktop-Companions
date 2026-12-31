"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_work_game
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Zocken: Beide Haende bleiben am Controller und die Decke liegt auf dem Schoss, solange Finja sitzt.

  New in v0.10.0:
    - Zocken (work_game): Haende am Controller, Decke auf dem Schoss, Sitzsack darunter.
    - Jeder Job hat jetzt eine eigene Animation.

----------------------------------------------------------------------

Zocken: Beide Haende bleiben am Controller und die Decke liegt auf dem Schoss, solange Finja sitzt.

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
check("jeder Job hat eine Animation", all("animation" in work for work in works.values()),
      [name for name, work in works.items() if "animation" not in work])
fin = H.finja3d(reg, 64)
fin.set_props(reg.props())
GAME = works["zocken"].get("animation")
PROPS = {name: (fin.prop_model(name), fin._prop(name)[1]) for name in ("gamepad", "beanbag", "lap_blanket")}


def joint(name):
    return fin.pose.globals[fin.pose.node(name)][:3, 3]


def placed(name):
    """Alle sichtbaren Exemplare eines Props als 4x4 (Modellraum des Props -> Welt)."""
    model, wanted = PROPS[name]
    found = [parts[0][1] @ np.linalg.inv(model.parts[0].rest) for handle, parts in fin._held_props() if handle is wanted]
    return [m for m in found if np.linalg.norm(m[:3, 0]) > 0.05]


def palms():
    return [(fin.pose.globals[node] @ grip)[:3, 3] for node, grip in (fin._palms[side] for side in ("left", "right"))]


for direction in (1, -1):
    where = "rechts" if direction == 1 else "links"
    fin.play(GAME)
    start = int(fin.phase_seconds(GAME, "A") * 30) + 1
    length = int(fin.phase_seconds(GAME, "B") * 30)
    counts, reach, cheer, bare, away, feet, cut = set(), [], 0, [], [], [], []
    for i in range(start + length + 60):
        if i == start + length:
            fin.finish(GAME)
        img = fin.frame(1 / 30, "idle", direction, (146, 146))
        if fin.action is None:
            break
        t = round((i + 1 - start) / 30, 2)
        if any(img.pixelColor(x, 0).alpha() > 20 for x in range(img.width())):
            cut.append(t)
        blankets = placed("lap_blanket")
        thighs = [joint(f"{side}Leg") - joint(f"{side}UpLeg") for side in ("Left", "Right")]
        lifted = max(math.degrees(math.acos(-v[1] / np.linalg.norm(v))) for v in thighs)
        lap = np.mean([joint(f"{side}{bone}") for side in ("Left", "Right") for bone in ("UpLeg", "Leg")], axis=0)
        if lifted > 40:
            if not blankets or np.linalg.norm(blankets[0][:3, 0]) < 0.95:
                bare.append(t)
            else:
                away.append(float(np.linalg.norm(blankets[0][:3, 3] - lap)))
        feet.append(float(min(joint(f"{side}ToeBase")[1] for side in ("Left", "Right"))))
        if start <= i < start + length:
            pads = placed("gamepad")
            counts.add((len(pads), len(placed("beanbag")), len(blankets)))
            hands = palms()
            if min(hand[1] for hand in hands) > joint("neck")[1]:
                cheer += 1
            reach.append((t, [float(np.linalg.norm(hand - pads[0][:3, 3])) for hand in hands]))
    loose = [t for t, both in reach if max(both) > 0.13]
    check(f"Zocken: ein Controller, ein Sitzsack, eine Decke ({where})", counts == {(1, 1, 1)}, counts)
    check(f"Zocken: beide Haende am Controller, ausser beim Jubeln ({where})",
          loose and loose[-1] - loose[0] < 2.2 and len(loose) < 0.2 * len(reach),
          (loose[:1], loose[-1:], len(loose), len(reach)))
    check(f"Zocken: nach dem Sieg gehen beide Arme hoch ({where})", cheer > 20, cheer)
    check(f"Zocken: mit angehobenen Beinen liegt immer die Decke darueber ({where})", not bare, bare[:6])
    check(f"Zocken: die Decke bleibt auf dem Schoss ({where})", max(away) < 0.16, round(max(away), 3))
    check(f"Zocken: die Fuesse bleiben ueber dem Boden ({where})", min(feet) > -0.03, round(min(feet), 3))
    check(f"Zocken: oben wird nichts abgeschnitten ({where})", not cut, cut[:6])
    fin.stop()
    H.realtime(30, lambda i: fin.frame(1 / 30, "idle", direction, (16, 16)))
check("nach stop() ist alles weggeraeumt", not fin._held_props())
fin.close()
H.finish()
