"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  render3d.thigh_keys
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Kleidung folgt den Beinen: Shape Keys ThighUp<Winkel>_L/_R nach dem Winkel der Oberschenkel einblenden.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Kleidung folgt den Beinen: Shape Keys ThighUp<Winkel>_L/_R nach dem Winkel der Oberschenkel einblenden.

Ein Rock, der nur an den Knochen haengt, klappt beim Sitzen wie eine steife Glocke hoch. Ein Modell kann deshalb
Shape Keys mitbringen, die ihn auf die Beine legen: ThighUp90_L gehoert zum linken Oberschenkel, 90 Grad nach vorn
gehoben (0 = stehend). Beliebig viele Winkel sind erlaubt, dazwischen wird ueberblendet. Der erste Key blendet ab
seinem halben Winkel ein, damit sich beim Gehen nichts aendert; ueber dem letzten Winkel bleibt er ganz an.
Ohne solche Keys passiert nichts. Finjas Keys baut werkzeuge/skirt_keys.py.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""
import math
import re

import numpy as np

KEY_RE = re.compile(r"^ThighUp(\d{1,3})_([LR])$")
BONES = {"L": ("LeftUpLeg", "LeftLeg"), "R": ("RightUpLeg", "RightLeg")}


def find(names):
    """{"L"/"R": [(Winkel, Key-Name), ...] nach Winkel sortiert} aus den Shape-Key-Namen des Modells."""
    found = {}
    for name in names:
        match = KEY_RE.match(name)
        if match and int(match.group(1)) > 0:
            found.setdefault(match.group(2), []).append((float(match.group(1)), name))
    return {side: sorted(keys) for side, keys in found.items()}


def angle(pose, hips, thigh, knee):
    """Wie weit der Oberschenkel gegen das Becken nach vorn gehoben ist (Grad, 0 = Ruhepose)."""
    now, rest = pose.globals, pose.rest_globals
    body = now[hips][:3, :3] @ np.linalg.inv(rest[hips][:3, :3])

    def lift(direction):
        return math.atan2(float(direction[2]), -float(direction[1]))

    leg = np.linalg.solve(body, now[knee][:3, 3] - now[thigh][:3, 3])
    turned = lift(leg) - lift(rest[knee][:3, 3] - rest[thigh][:3, 3])
    if turned < -math.pi / 2:              # Knie bis an die Brust: atan2 springt hinter 180 Grad um
        turned += 2 * math.pi
    return math.degrees(turned)


def weights(keys, degrees):
    """{Key-Name: Gewicht} fuer diesen Winkel; keys wie aus find()."""
    points = [(keys[0][0] / 2, None)] + keys
    if degrees <= points[0][0]:
        return {}
    if degrees >= points[-1][0]:
        return {points[-1][1]: 1.0}
    for (low, below), (high, above) in zip(points, points[1:]):
        if degrees < high:
            share = (degrees - low) / (high - low)
            return {name: w for name, w in ((below, 1.0 - share), (above, share)) if name is not None}
    return {points[-1][1]: 1.0}
