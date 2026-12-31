"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  render3d.cheeks
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Weiche Wangen: macht das Gesicht eines Modells beim Laden dehnbar (Wange kneifen).

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Weiche Wangen: macht das Gesicht eines Modells beim Laden dehnbar (Wange kneifen).

Kein Modell braucht dafuer etwas Eigenes: Wo die Wangen sitzen, folgt aus den Shape Keys fuer Lider (Blink_L,
Blink_R) und Mund (A). Um jede Wange entsteht ein Feld, das an der Wange 1 ist und weich auf 0 faellt. Daraus
werden sechs berechnete Shape Keys (Wange x Achse) mit Gewicht -1..1 = -PULL_UNIT_M..PULL_UNIT_M. Haare und
Kragen haengen an anderen Knochen und bleiben, wo sie sind. Fehlen die Keys, hat das Modell keine Wangen.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import numpy as np

from render3d.gltf_model import Morph

SIDES = ("L", "R")              # Finjas linke / rechte Wange
PULL_UNIT_M = 0.1               # Verschiebung bei Gewicht 1
PLATEAU = 0.22                  # so viel des Radius geht ganz mit (sonst wird die Wange eine spitze Nadel)
RADIUS_FACE = 0.58              # Radius des weichen Bereichs, relativ zum Abstand Augen - Mund
OUTWARD = 1.12                  # Wange sitzt etwas weiter aussen als die Augenmitte ...
UPWARD = 0.04                   # ... und so weit ueber dem Mund (Anteil des Abstands Augen - Mund)
EYE_FADE = (0.12, 0.42)         # zwischen diesen Hoehen klingt der Zug zu den Augen hin aus (gleicher Massstab)
FACE_BONES = ("Head", "Eye.L", "Eye.R")
FACE_WEIGHT_MIN = 0.9           # ab diesem Knochengewicht zaehlt ein Punkt fuer die Suche als Gesicht


def key(side, axis):
    """Name des berechneten Shape Keys (axis 0..2 = x, y, z im Modell)."""
    return f"_cheek_{side}_{'xyz'[axis]}"


KEYS = tuple(key(side, axis) for side in SIDES for axis in range(3))


def _primitives(model):
    return [prim for mesh in model.meshes for prim in mesh]


def _moved(model, name):
    """Mitte der Punkte, die ein Shape Key deutlich bewegt (Modellraum), oder None."""
    points = []
    for prim in _primitives(model):
        if prim.morph is None or name not in prim.morph.names:
            continue
        size = np.linalg.norm(prim.morph.positions[prim.morph.names.index(name)], axis=1)
        if size.max() > 1e-4:
            points.append(prim.positions[prim.morph.rows[size > 0.5 * size.max()]])
    return np.concatenate(points).mean(axis=0).astype(np.float64) if points else None


def _face_share(model, prim):
    """Je Punkt: Anteil der Kopf-Knochen am Skinning (Haare haengen an eigenen Knochen)."""
    names = [model.nodes[node].name for node in model.skin_joints]
    face = np.array([name in FACE_BONES for name in names] or [False])
    joints = np.clip(prim.joints.astype(np.int64), 0, len(face) - 1)
    return (prim.weights * face[joints]).sum(axis=1)


def _surface(model, x, y, reach):
    """Vorderster Gesichtspunkt nahe (x, y) oder None."""
    best = None
    for prim in _primitives(model):
        near = np.hypot(prim.positions[:, 0] - x, prim.positions[:, 1] - y) < reach
        near &= (_face_share(model, prim) > FACE_WEIGHT_MIN) & (prim.normals[:, 2] > 0.2)
        if near.any():
            z = float(np.median(prim.positions[near, 2]))
            best = z if best is None else max(best, z)
    return best


def _smooth(t):
    """Weiche Stufe 0..1 und ihre Ableitung."""
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t), 6.0 * t * (1.0 - t)


def _field(positions, centre, radius, eye_fade):
    """Weicher Huegel um centre, der zu den Augen hin (eye_fade = von/bis Hoehe) ausklingt, und sein Anstieg."""
    d = positions - centre
    r = np.linalg.norm(d, axis=1)
    span = radius * (1.0 - PLATEAU)
    hill, hill_slope = _smooth((radius - r) / span)
    low, high = eye_fade
    free, free_slope = _smooth((high - positions[:, 1]) / (high - low))
    slope = (-hill_slope * free / (span * np.maximum(r, 1e-9)))[:, None] * d
    slope[:, 1] -= hill * free_slope / (high - low)
    return hill * free, slope


def _extend(prim, fields):
    """Haengt die sechs Keys an die Shape Keys des Primitivs an."""
    old = prim.morph
    rows = np.flatnonzero(sum(w for w, _slope in fields.values()) > 1e-4)
    if not len(rows):
        return
    if old is not None:
        rows = np.union1d(rows, old.rows)
    count = len(old.names) if old is not None else 0
    positions = np.zeros((count + len(KEYS), len(rows), 3), np.float32)
    normals = np.zeros_like(positions)
    if old is not None:
        at = np.searchsorted(rows, old.rows)
        positions[:count, at], normals[:count, at] = old.positions, old.normals
    k = count
    for side in SIDES:
        weight, slope = fields[side]
        for axis in range(3):
            positions[k, :, axis] = weight[rows] * PULL_UNIT_M
            # Normale kippt gegen den Anstieg des Feldes: n' = n - (Zug . n) * Anstieg
            normals[k] = -slope[rows] * prim.normals[rows, axis:axis + 1] * PULL_UNIT_M
            k += 1
    prim.morph = Morph((list(old.names) if old is not None else []) + list(KEYS), rows, positions, normals)


def soften(model):
    """Macht die Wangen des Modells dehnbar. Rueckgabe {"L"/"R": Wangenmitte in der Ruhepose}, leer ohne Wangen.
    Vor dem Hochladen auf die GPU aufrufen."""
    eyes = {side: _moved(model, f"Blink_{side}") for side in SIDES}
    mouth = _moved(model, "A")
    if mouth is None or any(eye is None for eye in eyes.values()):
        return {}
    centres, fades, radius = {}, {}, 0.0
    for side, eye in eyes.items():
        height = float(eye[1] - mouth[1])
        if height <= 1e-3:
            return {}
        radius = max(radius, RADIUS_FACE * height)
        x = float(mouth[0] + OUTWARD * (eye[0] - mouth[0]))
        y = float(mouth[1] + UPWARD * height)
        z = _surface(model, x, y, 0.25 * height)
        if z is None:
            return {}
        centres[side] = np.array((x, y, z))
        fades[side] = tuple(float(mouth[1]) + share * height for share in EYE_FADE)
    found = []
    for prim in _primitives(model):
        share = _face_share(model, prim)
        fields = {}
        for side, centre in centres.items():
            weight, slope = _field(prim.positions.astype(np.float64), centre, radius, fades[side])
            fields[side] = (weight * share, slope * share[:, None])
        found.append((prim, fields))
    # Die Wangenmitte haengt oft etwas mit am Hals-Knochen: so strecken, dass sie trotzdem ganz mitgeht.
    peak = {side: max(float(fields[side][0].max(initial=0.0)) for _prim, fields in found) for side in SIDES}
    if min(peak.values()) < 0.5:
        return {}
    for prim, fields in found:
        _extend(prim, {side: (weight / peak[side], slope / peak[side]) for side, (weight, slope) in fields.items()})
    return centres
