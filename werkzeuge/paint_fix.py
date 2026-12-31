"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  werkzeuge.paint_fix
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Malfehler in Finjas Koerper-Textur ausbessern: Kragen- und Aermelstreifen, Fleck auf dem Kopf, Haar, Hals.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Malfehler in Finjas Koerper-Textur ausbessern: Kragen- und Aermelstreifen, Fleck auf dem Kopf, Haar, Hals.

Aufruf (im Ordner Test): python werkzeuge/paint_fix.py <eingabe.glb> <ausgabe.glb>

Die Textur besteht aus vielen Stuecken (UV-Inseln). An ihren Kanten passten die gemalten Streifen nicht zusammen.
Das Skript rechnet fuer jeden Bildpunkt aus, wo er auf Finjas Koerper sitzt (Ruhepose, Meter), und malt dort im
Raum statt auf den einzelnen Stuecken: So laufen die Streifen durch. Die Masse unten gelten nur fuer Finja.
Nach einem neuen Blender-Export nach uv_inset.py und skin_flatten.py, aber vor skirt_keys.py laufen lassen.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""
import logging
import os
import sys

import numpy as np

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage  # noqa: E402

from render3d.gltf_model import load_glb  # noqa: E402
from render3d.pose import Pose  # noqa: E402
from skin_flatten import JPEG_QUALITY, MATERIAL_IMAGE, MESH, qimage_rgb, replace_image, rgb_qimage  # noqa: E402

logger = logging.getLogger("tools.paint_fix")

BLUE, BLUE_BACK, WHITE = np.array((4.0, 86.0, 151.0)), np.array((5.0, 90.0, 157.0)), np.array((250.0, 250.0, 250.0))
PAD = 2.0                   # so viele Texel ueber den Rand jeder Insel hinaus malen (gegen Naehte)
# Kragenstreifen, linke Haelfte (die rechte ist das Spiegelbild), in m: von hinten ueber die Schulter von oben
# gesehen (x, z), danach von vorn gesehen (x, y) bis zum Knoten
COLLAR = ((.1009, -.0365), (.1009, -.0280), (.1006, -.0195), (.0997, -.0025), (.0980, .0145), (.0952, .0315), (.0893, .0485))
COLLAR_FRONT = ((.0770, .9540), (.0623, .9455), (.0425, .9355), (.0227, .9262), (.0113, .9205), (.0055, .9145))
COLLAR_INNER = ((.0907, -.0365), (.0912, -.0280), (.0938, -.0167), (.0972, -.0053), (.0992, .0030))   # laeuft in den aeusseren
STRIPE = .0056              # Streifenbreite (m)
COLLAR_BACK_Z = -.0355      # weiter hinten sind die Streifen in Ordnung
CLEAR = .0085               # so weit neben dem neuen Streifen wird der alte uebermalt
# Aermel: kaputtes Stueck je Seite als Winkel um den Unterarm (Grad), dazu die Hoehe der Baender an beiden Enden
# (m entlang des Arms, 0 = Handgelenk): Beginn der Manschette, Beginn und Ende des weissen Streifens
CUFFS = {"Left": ((50.0, -.0215, -.0086, .0003), (124.5, -.0205, -.0067, .0024)),
         "Right": ((-119.5, -.0267, -.0131, -.0049), (-54.0, -.0278, -.0147, -.0060))}
CUFF_END = .0165
CROWN_Z, CROWN_X = (-.068, .064), .034
HAIR_SLITS, HAIR_Y = ((.080, .099), (-.099, -.080)), (1.108, 1.172)      # x-Bereiche und Hoehe am Hinterkopf
NECK_Y, NECK_X = (.979, .996), .048


class Paint:
    """Textur plus Lage jedes Texels im Raum."""

    def __init__(self, model):
        node = next(n for n in model.nodes if n.name == MESH)
        self.prim = model.meshes[node.mesh][0]
        self.rgb = qimage_rgb(QImage.fromData(model.images[MATERIAL_IMAGE][1]))
        self.size = self.rgb.shape[0]
        self.tris = self.prim.indices.reshape(-1, 3).astype(int)
        self.middle = self.prim.positions[self.tris].mean(axis=1)
        names = np.array([model.nodes[j].name for j in model.skin_joints])
        joints = self.prim.joints.astype(int)
        owner = names[joints[np.arange(len(joints)), self.prim.weights.argmax(axis=1)]]
        hair = np.char.startswith(owner.astype(str), "Hair") | (owner == "Head")
        self.sleeve = np.isin(owner, [s + b for s in ("Left", "Right") for b in ("ForeArm", "Hand")])[self.tris].all(axis=1)
        self.flap = np.char.startswith(owner.astype(str), "Collar")[self.tris].any(axis=1)     # hintere Kragenklappe
        a, b, c = (self.prim.positions[self.tris[:, k]].astype(float) for k in range(3))
        face = np.cross(b - a, c - a)
        self.face = face / np.linalg.norm(face, axis=1, keepdims=True).clip(1e-12)
        self.body = ~hair[self.tris].any(axis=1)                  # Dreiecke ohne Kopf und Haare

    def texels(self, chosen):
        """Texel der Dreiecke: (Zeile, Spalte, Ort in m)."""
        uv = self.prim.uv0[self.tris[chosen]].astype(float) * self.size - 0.5
        spots = self.prim.positions[self.tris[chosen]].astype(float)
        rows, cols, places = [], [], []
        for (a, b, c), corner in zip(uv, spots):
            low = np.floor(np.min((a, b, c), axis=0) - PAD).astype(int).clip(0, self.size - 1)
            high = np.ceil(np.max((a, b, c), axis=0) + PAD).astype(int).clip(0, self.size - 1)
            area = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(area) < 1e-9:
                continue
            x, y = np.meshgrid(np.arange(low[0], high[0] + 1), np.arange(low[1], high[1] + 1))
            u = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / area
            v = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / area
            w = 1.0 - u - v
            edge = [PAD * np.linalg.norm(e) / abs(area) for e in (b - c, c - a, a - b)]
            inside = (u >= -edge[0]) & (v >= -edge[1]) & (w >= -edge[2])
            rows.append(y[inside])
            cols.append(x[inside])
            places.append(np.stack((u[inside], v[inside], w[inside]), axis=1) @ corner)
        return np.concatenate(rows), np.concatenate(cols), np.concatenate(places)

    def put(self, rows, cols, color, share=1.0):
        share = np.broadcast_to(np.asarray(share, float), rows.shape)[:, None]
        old = self.rgb[rows, cols].astype(float)
        self.rgb[rows, cols] = np.clip(old + (color - old) * share + 0.5, 0, 255).astype(np.uint8)


def ramp(value, low, high):
    return np.clip((value - low) / (high - low), 0.0, 1.0)


def curve(points, count=120):
    """Glatte Kurve (Catmull-Rom) durch die Punkte."""
    p = np.asarray(points, float)
    p = np.concatenate((2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]))
    t = np.linspace(0, len(p) - 3 - 1e-9, count)
    i, f = t.astype(int), (t % 1.0)[:, None]
    a, b, c, d = p[i], p[i + 1], p[i + 2], p[i + 3]
    return 0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3)


def distance(places, line):
    """Abstand jedes Ortes zur Linie (m) und Stelle auf ihr (0..1)."""
    best, where = np.full(len(places), np.inf), np.zeros(len(places))
    for start in range(0, len(places), 20000):
        part = places[start:start + 20000]
        a, d = line[:-1], np.diff(line, axis=0)
        t = np.clip(((part[:, None] - a) * d).sum(axis=2) / (d * d).sum(axis=1), 0, 1)
        gap = np.linalg.norm(part[:, None] - (a + t[..., None] * d), axis=2)
        k = gap.argmin(axis=1)
        rows = np.arange(len(part))
        best[start:start + 20000], where[start:start + 20000] = gap[rows, k], (k + t[rows, k]) / len(d)
    return best, where


def surface(at, across, depth):
    """Raster der aeussersten Flaeche, gesehen entlang der Achse depth -> (welche Texel liegen darauf, Hoehe an a, b)."""
    cell, count = .0015, 900
    low = at[:, across].min(axis=0) - 2 * cell
    place = ((at[:, across] - low) / cell).astype(int)
    top = np.full((count, count), -np.inf)
    np.maximum.at(top, (place[:, 0], place[:, 1]), at[:, depth])
    on = at[:, depth] > top[place[:, 0], place[:, 1]] - .004
    total, hits = np.zeros((count, count)), np.zeros((count, count))
    np.add.at(total, (place[on, 0], place[on, 1]), at[on, depth])
    np.add.at(hits, (place[on, 0], place[on, 1]), 1)

    def height(points):
        a, b = ((points - low) / cell).astype(int).T
        return np.array([total[x - 1:x + 2, y - 1:y + 2].sum() / max(1, hits[x - 1:x + 2, y - 1:y + 2].sum())
                         for x, y in zip(a, b)])
    return on, height


def smooth(line, reach):
    pad = np.concatenate((2 * line[:1] - line[reach:0:-1], line, 2 * line[-1:] - line[-2:-reach - 2:-1]))
    kernel = np.ones(2 * reach + 1) / (2 * reach + 1)
    return np.stack([np.convolve(pad[:, k], kernel, mode="valid") for k in range(3)], axis=1)


def fix_collar(paint):
    m = paint.middle
    rows, cols, at = paint.texels(np.flatnonzero((m[:, 1] > .87) & (m[:, 1] < 1.035) & (np.abs(m[:, 0]) < .135)
                                                 & (m[:, 2] > -.06) & paint.body))
    above, height = surface(at, [0, 2], 1)
    ahead, front = surface(at, [0, 1], 2)
    texel = .00012
    old = paint.rgb[rows, cols].astype(int)
    blue = old[:, 2] > old[:, 0] + 40
    # Schulter: das Blau hatte Kanten und Flecken -> ein sanfter Verlauf von hinten nach vorn
    z = at[:, 2]
    flat = np.flatnonzero(above & blue & (z > COLLAR_BACK_Z - .004) & (z < .040))
    tone = BLUE_BACK + (BLUE - BLUE_BACK) * ramp(z[flat], -.030, .030)[:, None]
    paint.put(rows[flat], cols[flat], tone, ramp(z[flat], COLLAR_BACK_Z - .004, COLLAR_BACK_Z) * ramp(-z[flat], -.040, -.030))
    for side in (1.0, -1.0):
        back = curve(COLLAR, 70) * (side, 1.0)
        inner = curve(COLLAR_INNER, 40) * (side, 1.0)
        fore = curve(COLLAR_FRONT, 60) * (side, 1.0)
        outer = smooth(np.concatenate((np.stack((back[:, 0], height(back), back[:, 1]), axis=1),
                                       np.stack((fore[:, 0], fore[:, 1], front(fore)), axis=1))), 4)
        inner = smooth(np.stack((inner[:, 0], height(inner), inner[:, 1]), axis=1), 3)
        near = np.flatnonzero((above | ahead) & (at[:, 0] * side > .002) & (z > COLLAR_BACK_Z) & (np.abs(at[:, 0]) < .125))
        gap, where = distance(at[near], outer)
        gap_inner, _ = distance(at[near], inner)
        cloth = old[near, 2] > old[near, 0] - 8                   # Blau oder Reinweiss, nicht Bluse oder Haut
        clear = cloth & ((gap < CLEAR) | (gap_inner < CLEAR))
        tone = BLUE_BACK + (BLUE - BLUE_BACK) * ramp(z[near][clear], -.030, .030)[:, None]
        paint.put(rows[near][clear], cols[near][clear], tone)
        half = STRIPE / 2 * ramp(1.0 - where, -0.02, 0.10)        # laeuft am Knoten spitz zu
        white = np.maximum(ramp(half - gap, -texel, texel), ramp(STRIPE / 2 * .95 - gap_inner, -texel, texel))
        drawn = white > 0
        paint.put(rows[near][drawn], cols[near][drawn], WHITE, white[drawn])


def fix_flap(paint):
    """Innenseite der hinteren Kragenklappe: fransige weisse Striche weg, sie ist einfach blau."""
    rows, cols, at = paint.texels(np.flatnonzero(paint.flap & (paint.face[:, 2] > .15) & (paint.middle[:, 2] < -.02)
                                                 & (paint.middle[:, 1] < 1.0)))
    paint.put(rows, cols, BLUE)


def fix_cuffs(paint, model):
    pose, m = Pose(model), paint.middle
    joint = lambda name: pose.rest_globals[pose.node(name)][:3, 3]    # noqa: E731
    for side, (begin, end) in CUFFS.items():
        elbow, wrist = joint(side + "ForeArm"), joint(side + "Hand")
        axis = (wrist - elbow) / np.linalg.norm(wrist - elbow)
        chosen = paint.sleeve & (np.linalg.norm(m - wrist, axis=1) < .075)      # nicht den Rock daneben
        rows, cols, at = paint.texels(np.flatnonzero(chosen))
        front = np.array((0.0, 0.0, 1.0)) - axis[2] * axis
        front /= np.linalg.norm(front)
        rel = at - wrist
        along = rel @ axis
        out = rel - along[:, None] * axis
        angle = np.degrees(np.arctan2(out @ np.cross(axis, front), out @ front))
        old = paint.rgb[rows, cols].astype(int)
        skin = (old[:, 0] > old[:, 2] + 28) & (along > 0)
        part = np.flatnonzero((angle > begin[0]) & (angle < end[0]) & (along < CUFF_END) & ~skin)
        share = (angle[part] - begin[0]) / (end[0] - begin[0])
        top, white, stop = (begin[k] + (end[k] - begin[k]) * share for k in (1, 2, 3))
        t, texel = along[part], .00012
        cuff = ramp(t - top, -texel, texel)
        paint.put(rows[part], cols[part], BLUE, cuff)
        band = ramp(t - white, -texel, texel) * ramp(stop - t, -texel, texel)
        paint.put(rows[part], cols[part], WHITE, band)


def fix_crown(paint):
    m = paint.middle
    rows, cols, at = paint.texels(np.flatnonzero((np.abs(m[:, 0]) < .045) & (m[:, 1] > 1.2) & (m[:, 2] > -.08) & (m[:, 2] < .08)))
    old = paint.rgb[rows, cols].astype(float)
    blond = (old[:, 1] > 190) & (old[:, 2] < 170)
    front, back = (np.median(old[blond & w], axis=0) for w in (at[:, 2] > CROWN_Z[1], at[:, 2] < CROWN_Z[0]))
    # Das Ohr beginnt seitlich vom Scheitel; dazwischen gehoert alles zum Haar.
    reach = np.interp(at[:, 2], (-.068, -.02, .0, .032, .040, .064), (.030, .0235, .0225, .0225, CROWN_X, CROWN_X))
    spot = (np.abs(at[:, 0]) < reach) & (at[:, 2] > CROWN_Z[0]) & (at[:, 2] < CROWN_Z[1]) & (old[:, 1] < 198)
    share = ramp(at[spot, 2], *CROWN_Z)[:, None]
    paint.put(rows[spot], cols[spot], back + (front - back) * share)


def fix_hair(paint):
    m = paint.middle
    rows, cols, at = paint.texels(np.flatnonzero((m[:, 2] < -.03) & (m[:, 1] > 1.08) & (m[:, 1] < 1.2) & (np.abs(m[:, 0]) < .125)))
    old = paint.rgb[rows, cols].astype(float)
    blond = (old[:, 1] > 190) & (at[:, 1] > HAIR_Y[0])
    base = np.median(old[blond], axis=0)
    for low, high in HAIR_SLITS:
        spot = (at[:, 0] > low) & (at[:, 0] < high) & (at[:, 1] > HAIR_Y[0]) & (at[:, 1] < HAIR_Y[1]) & (old[:, 1] < 201)
        # nach unten in die orangen Spitzen auslaufen lassen
        paint.put(rows[spot], cols[spot], base, ramp(at[spot, 1], HAIR_Y[0], HAIR_Y[0] + .014))


def fix_neck(paint):
    m = paint.middle
    rows, cols, at = paint.texels(np.flatnonzero((np.abs(m[:, 0]) < .06) & (m[:, 1] > .955) & (m[:, 1] < 1.02) & (m[:, 2] > .0)))
    old = paint.rgb[rows, cols].astype(float)
    skin = (old[:, 0] > 235) & (old[:, 2] > 150) & (old[:, 2] < 215)
    inside = skin & (at[:, 1] > NECK_Y[0]) & (at[:, 1] < NECK_Y[1]) & (np.abs(at[:, 0]) < NECK_X)
    base = np.median(old[inside], axis=0)
    paint.put(rows[inside], cols[inside], base, ramp(base[1] - old[inside, 1], 3.0, 9.0))


def main():
    src, dst = sys.argv[1], sys.argv[2]
    app = QGuiApplication([])  # noqa: F841  (QImage braucht sie)
    model = load_glb(src)
    paint = Paint(model)
    before = paint.rgb.copy()
    fix_flap(paint)
    fix_collar(paint)
    fix_cuffs(paint, model)
    fix_crown(paint)
    fix_hair(paint)
    fix_neck(paint)
    buffer = QByteArray()
    device = QBuffer(buffer)
    device.open(QIODevice.OpenModeFlag.WriteOnly)
    rgb_qimage(paint.rgb).save(device, "JPG", JPEG_QUALITY)
    device.close()
    replace_image(src, dst, MATERIAL_IMAGE, bytes(buffer))
    logger.info("%d Texel uebermalt, Textur %d KB", int((before != paint.rgb).any(axis=2).sum()), buffer.size() // 1024)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
