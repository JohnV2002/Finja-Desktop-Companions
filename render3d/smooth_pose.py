"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  render3d.smooth_pose
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Weiche Uebergaenge: faengt Spruenge in Mod-Animationen ab und laesst sie ausklingen.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Weiche Uebergaenge: faengt Spruenge in Mod-Animationen ab und laesst sie ausklingen.

Drei Dinge liessen Finja frueher zucken:
  - Eine Animation geht zu Ende, waehrend die Schleife (B) mitten in der Bewegung ist: C faengt woanders an.
  - Das Ende einer Phase passt nicht genau zum Anfang der naechsten.
  - "aim" dreht einen Knochen auf dem kuerzesten Weg. Zeigt er fast entgegen der Ausgangslage (Arm nach oben,
    Unterarm stark angewinkelt), kippt dieser Weg in einem einzigen Bild um bis zu 180 Grad um die Laengsachse.
Hier bleibt die Pose in so einem Moment stehen, wo sie war, und der Unterschied klingt weich aus (Inertialisierung).
Gerechnet wird relativ zur Huefte, damit Drehungen des ganzen Koerpers nicht als Sprung zaehlen. Haltungen, die
stehen, und Uebergaenge, die schon passen, bleiben genau gleich.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import math

import numpy as np

from render3d.pose import mat3_to_quat, quat_axis_angle, quat_between, quat_to_mat3

TWIST_RATE = math.radians(480.0)    # schneller (rad/s) dreht sich kein Knochen mit Absicht um seine Laengsachse
SWING_RATE = math.radians(1100.0)   # ... und schneller schwenkt keiner
SETTLE = 12.0                       # so schnell klingt ein abgefangener Sprung aus (1/s, kritisch gedaempft)
SEAM_ANGLE = math.radians(4.0)      # kleinere Unterschiede zwischen zwei Phasen bleiben unveraendert
SEAM_MOVE_M = 0.01                  # dasselbe fuer die Hoehe und den Platz der Huefte
DONE = 0.004                        # ab hier (rad) ist ein Sprung ausgeklungen


def _unit(matrix):
    m = matrix[:3, :3]
    return m / np.linalg.norm(m, axis=0)


def _to_vec(m):
    """Rotationsmatrix -> Drehvektor (Achse * Winkel, hoechstens 180 Grad)."""
    q = mat3_to_quat(m)
    q = -q if q[3] < 0 else q
    size = float(np.linalg.norm(q[:3]))
    return q[:3] * (2.0 * math.atan2(size, q[3]) / size) if size > 1e-9 else np.zeros(3)


def _to_mat(vec, share=1.0):
    return quat_to_mat3(quat_axis_angle(vec, float(np.linalg.norm(vec)) * share))


def _settle(rest, speed, dt):
    fade = math.exp(-SETTLE * dt)
    step = (speed + SETTLE * rest) * dt
    return (rest + step) * fade, (speed - SETTLE * step) * fade


def _limited(old, new, dt):
    """old in Richtung new gedreht, aber nur so schnell, wie es natuerlich aussieht."""
    swing = _to_vec(quat_to_mat3(quat_between(old[:, 1], new[:, 1])))
    moved = _to_mat(swing) @ old
    axis = new[:, 1]
    twist = math.atan2(float(np.dot(axis, np.cross(moved[:, 0], new[:, 0]))), float(np.dot(moved[:, 0], new[:, 0])))
    angle = float(np.linalg.norm(swing))
    if angle <= SWING_RATE * dt and abs(twist) <= TWIST_RATE * dt:
        return None
    part = _to_mat(swing, min(1.0, SWING_RATE * dt / angle) if angle > 1e-9 else 1.0) @ old
    twist = max(-TWIST_RATE * dt, min(TWIST_RATE * dt, twist))
    return quat_to_mat3(quat_axis_angle(part[:, 1], twist)) @ part


class PoseSmoother:
    """Merkt sich je Knochen die gewollte und die gezeigte Lage (relativ zur Huefte) und den Rest dazwischen."""

    def __init__(self, pose, hips):
        self._pose, self._hips = pose, hips
        self._bones = {}      # Knoten -> [gewollt, gezeigt, Rest (Drehvektor), Geschwindigkeit]
        self._place = None    # dasselbe fuer den Platz der Huefte
        self._depths = {}

    def step(self, nodes, dt, seam):
        """Nach allen Drehungen der Animation aufrufen. nodes = Knoten, die sie bewegt; seam = Phase gewechselt."""
        pose, hips = self._pose, self._hips
        if hips < 0 or dt <= 0.0:
            return
        if seam:                                    # was die neue Phase nicht mehr bewegt, klingt auch aus
            nodes = set(nodes) | set(self._bones)
        for node in [n for n, s in self._bones.items()
                     if n != hips and n not in nodes and np.abs(s[2]).max() < DONE]:
            del self._bones[node]
        active = sorted((set(nodes) | set(self._bones)) - {hips}, key=self._depth)
        if not active:
            self._place = None
            self._bones.clear()
            return
        root = _unit(pose.globals[hips])
        wanted = {hips: root, **{n: root.T @ _unit(pose.globals[n]) for n in active}}
        busy = False
        for node, new in wanted.items():
            state = self._bones.get(node)
            if state is None:
                self._bones[node] = [new, new, np.zeros(3), np.zeros(3)]
                continue
            old, shown, rest, speed = state
            rest, speed = _settle(rest, speed, dt)
            if seam:
                gap = _to_vec(shown @ new.T)
                if np.linalg.norm(gap) > SEAM_ANGLE:
                    rest, speed = gap, np.zeros(3)
            elif node != hips:
                part = _limited(old, new, dt)
                if part is not None:
                    rest = _to_vec(_to_mat(rest) @ part @ new.T)
            moving = np.abs(rest).max() > DONE
            busy = busy or moving
            self._bones[node] = [new, _to_mat(rest) @ new if moving else new, rest, speed]
        self._move_hips(dt, seam)
        if not busy:
            return
        self._turn(hips, self._bones[hips][1])
        root = _unit(pose.globals[hips])
        for node in active:
            self._turn(node, root @ self._bones[node][1])

    def _turn(self, node, target):
        gap = _to_vec(target @ _unit(self._pose.globals[node]).T)
        angle = float(np.linalg.norm(gap))
        if angle > 1e-4:
            self._pose.rotate_world(node, quat_axis_angle(gap, angle))

    def _move_hips(self, dt, seam):
        pose, hips = self._pose, self._hips
        new = pose.T[hips].copy()
        if self._place is None:
            self._place = [new, np.zeros(3), np.zeros(3)]
            return
        shown, rest, speed = self._place
        rest, speed = _settle(rest, speed, dt)
        scale = np.linalg.norm(pose.globals[pose.parent[hips]][:3, 0]) if pose.parent[hips] >= 0 else 1.0
        if seam and np.linalg.norm(shown - new) * scale > SEAM_MOVE_M:
            rest, speed = shown - new, np.zeros(3)
        self._place = [new + rest, rest, speed]
        if np.linalg.norm(rest) * scale > 1e-4:
            pose.T[hips] = new + rest
            pose.compute_globals(hips)

    def _depth(self, node):
        if node not in self._depths:
            parent = self._pose.parent[node]
            self._depths[node] = 0 if parent < 0 else self._depth(parent) + 1
        return self._depths[node]
