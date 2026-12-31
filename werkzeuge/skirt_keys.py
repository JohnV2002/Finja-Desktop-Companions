"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  werkzeuge.skirt_keys
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Shape Keys ThighUp<Winkel>_L/_R bauen, die Finjas Rock beim Sitzen auf die Oberschenkel legen.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Shape Keys ThighUp<Winkel>_L/_R bauen, die Finjas Rock beim Sitzen auf die Oberschenkel legen.

Der Rock haengt an den Oberschenkel-Knochen und steht rundum etwa 6 cm ab. Hebt sie die Beine, klappt diese steife
Glocke hoch: Man sieht darunter, und am Bund schiebt sie sich durch die Bluse. Das Skript rechnet fuer mehrere
Winkel aus, wie es aussehen soll (Rock eng am Bein, Knick erst an der Huefte), und zieht davon ab, was das normale
Skinning macht. Der Rest wird als Shape Key gespeichert; Knochen und Gewichte bleiben, wie sie sind.
Die App blendet die Keys nach dem Beinwinkel ein (render3d/thigh_keys.py).

Aufruf (aus dem Test-Ordner, VPet-venv): skirt_keys.py <eingabe.glb> <ausgabe.glb>
Nach einem neuen Export aus Blender erneut ausfuehren (nach uv_inset.py und skin_flatten.py). Die Eingabe
darf noch keine ThighUp-Keys haben.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""
import json
import logging
import math
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.getcwd())
from PySide6.QtGui import QGuiApplication, QImage  # noqa: E402

from exceptions import Model3DLoadError  # noqa: E402
from render3d.gltf_model import load_glb  # noqa: E402

logger = logging.getLogger("tools.skirt_keys")

MESH = "Finja_Koerper"
ANGLES = (60, 75, 90, 110, 140)
STILL = ("Hips", "Spine02", "Spine01")
THIGHS = ("LeftUpLeg", "RightUpLeg")
SHINS = ("LeftLeg", "RightLeg")
REGION_Y = (0.48, 0.80)     # nur hier wird etwas veraendert (Ruhepose, m)
SKIRT_Y = (0.49, 0.735)     # hier ist Blau der Rock
LEG_TOP_Y = 0.585           # darunter sind die Beine zu sehen, darueber zaehlt die innerste Schicht als Koerper
FOLD_Y = (0.61, 0.70)       # zwischen diesen Hoehen knickt die Kleidung: unten ganz Bein, oben ganz Becken
SNUG_Y = (0.66, 0.72)       # ab hier zum Bund hin bleibt der Rock, wie er ist
WAIST = (0.72, 0.105)       # Bund vorn (Hoehe, Tiefe): von hier faellt der Stoff ueber den Schoss
HEM = 0.27                  # weiter als das reicht der Saum auf dem Oberschenkel nicht (m ab der Huefte)
SEAT = 0.08                 # so viel weiter reicht der Saum unter den Oberschenkeln (m)
THIGH_HALF = 0.08           # halbe Dicke des Oberschenkels an der Huefte
SKIN_TOP_Y = 0.64           # hoeher liegt der Rock selbst eng am Koerper
TUCK = 0.3                  # so viel flacher wird der Schoss unter dem Rock, damit er nicht durch den Knick drueckt
TUCK_MIDDLE = 0.75          # dasselbe zwischen den Beinen
TUCK_Y = (0.50, 0.56)       # von hier an aufwaerts (darunter schaut das Bein heraus)
GAP = 0.006                 # Luft zwischen Bein und Rock (m)
PLEATS = 0.22               # so viel vom Abstand bleibt (Falten)
LEG_LOW_Y = 0.34            # so weit am Bein hinunter wird der Umfang gemessen
BINS, LEVELS = 72, 48


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def face_colours(prim, image):
    image = image.convertToFormat(QImage.Format.Format_RGB888)
    w, h = image.width(), image.height()
    rgb = np.frombuffer(image.constBits(), np.uint8, image.sizeInBytes()).reshape(h, image.bytesPerLine())
    centre = prim.uv0[prim.indices.reshape(-1, 3)].mean(axis=1)
    x = np.clip((centre[:, 0] * w).astype(int), 0, w - 1)
    y = np.clip((centre[:, 1] * h).astype(int), 0, h - 1)
    return np.stack([rgb[y, x * 3 + c] for c in range(3)], axis=1).astype(int)


def body_shell(points, leg, torso, level_y):
    """Koerper unter dem Rock: je Hoehe Mitte (z) und Radius rundum."""
    turn = np.linspace(0, 2 * math.pi, BINS, endpoint=False)
    middle, shell = np.zeros(len(level_y)), np.zeros((len(level_y), BINS))
    for k, y in enumerate(level_y):
        near = np.abs(points[:, 1] - y) < 0.012
        ring = points[near & (leg if y < LEG_TOP_Y else torso)][:, (0, 2)]
        if y >= LEG_TOP_Y:                                   # innere Schicht: der naechste Punkt je Richtung
            centre = np.array((0.0, (ring[:, 1].min() + ring[:, 1].max()) / 2))
            slot = np.round(np.arctan2(*(ring - centre).T) / (2 * math.pi) * 24).astype(int) % 24
            size = np.linalg.norm(ring - centre, axis=1)
            ring = np.array([ring[slot == s][size[slot == s].argmin()] for s in range(24) if (slot == s).any()])
        middle[k] = (ring[:, 1].min() + ring[:, 1].max()) / 2
        ring = ring - np.array((0.0, middle[k]))
        support = np.array([(ring @ np.array((math.sin(a), math.cos(a)))).max() for a in turn])   # konvexe Huelle
        facing = np.cos(turn[:, None] - turn[None])
        shell[k] = np.where(facing > 0.15, support[None] / np.maximum(facing, 0.15), 9.0).min(axis=1)
    for _ in range(3):
        padded = np.pad(shell, ((1, 1), (0, 0)), mode="edge")
        shell = (padded[:-2] + 2 * shell + padded[2:]) / 4
    return middle, shell


def around(points, level_y, middle):
    """Abstand von der Mitte und Richtung (0 = vorn) je Punkt."""
    z = points[:, 2] - np.interp(points[:, 1], level_y, middle)
    return np.hypot(points[:, 0], z), np.arctan2(points[:, 0], z)


def shell_at(y, turn, level_y, shell):
    row = np.interp(y, level_y, np.arange(len(level_y)))
    slot = (turn / (2 * math.pi) * BINS) % BINS
    r0, s0 = np.minimum(row.astype(int), len(level_y) - 2), slot.astype(int) % BINS
    fr, fs = row - r0, slot - np.floor(slot)
    return sum(shell[r0 + i, (s0 + j) % BINS] * (fr if i else 1 - fr) * (fs if j else 1 - fs)
               for i in (0, 1) for j in (0, 1))


def lap(degrees, hip_y):
    """(so viel Stoff bleibt am Bauch, so weit vor dem Hueftgelenk trifft er auf den Oberschenkel)."""
    a = math.radians(degrees)
    y, z = WAIST[0] - hip_y, WAIST[1]
    along = (z - THIGH_HALF * math.cos(a)) / math.sin(a)
    down = y - (THIGH_HALF * math.sin(a) - along * math.cos(a))
    if down < 0:                                            # Schenkel hoeher als der Bund: Stoff beginnt am Bund
        return 0.0, z * math.sin(a) - y * math.cos(a)
    return down, along


def drape(points, skirt, degrees, hip_y, level_y, middle, shell):
    """Zwei Ruheposen mit anliegendem Rock (am Bauch, auf dem Bein), wie stark jeder Punkt dem Bein folgt und wo
    der Knick vor dem Bauch zu glaetten ist (0..1)."""
    size, turn = around(points, level_y, middle)
    body = shell_at(points[:, 1], turn, level_y, shell)
    front = np.maximum(np.cos(turn), 0.0)
    outer = np.maximum(smooth((size - body - 0.008) / 0.015), smooth((points[:, 1] - 0.63) / 0.04)) * skirt
    down, along = lap(degrees, hip_y)
    cloth = WAIST[0] - points[:, 1]                         # Stoff ab dem Bund
    length = WAIST[0] - points[skirt, 1].min() - down
    wanted_y = hip_y - along - (cloth - down) * min(1.0, (HEM - along) / length)
    y = points[:, 1] + (wanted_y - points[:, 1]) * front * outer
    # Hinten sitzt sie auf dem Rock: Er liegt unter den Schenkeln und reicht dort weiter Richtung Knie
    under_y = points[:, 1] - SEAT * smooth((degrees - 88) / 25) * smooth((0.63 - points[:, 1]) / 0.14)
    y += (under_y - points[:, 1]) * (1.0 - front) * outer
    follow = 1.0 - smooth((points[:, 1] - FOLD_Y[0]) / (FOLD_Y[1] - FOLD_Y[0]))
    follow += (smooth((cloth - down + 0.005) / 0.025) - follow) * front * outer
    amount = 1.0 - smooth((points[:, 1] - SNUG_Y[0]) / (SNUG_Y[1] - SNUG_Y[0]))
    pleats = PLEATS * (1.0 - front * outer * (1.0 - smooth((cloth - down - 0.02) / 0.08)))    # am Knick flach
    hidden = smooth((points[:, 1] - TUCK_Y[0]) / (TUCK_Y[1] - TUCK_Y[0])) * smooth((WAIST[0] - points[:, 1]) / 0.015)
    centre = np.interp(points[:, 1], level_y, middle)
    tuck = TUCK + (TUCK_MIDDLE - TUCK) * (1.0 - smooth(np.abs(points[:, 0]) / 0.045))
    depth = (points[:, 2] - centre) * (1.0 - tuck * hidden * (points[:, 2] > centre)) + centre
    inside = np.c_[points[:, :2], depth]
    poses = []
    for height, share in ((points[:, 1], amount), (y, amount + (1.0 - amount) * front)):
        under = shell_at(height, turn, level_y, shell)
        tight = np.minimum(size, under + GAP + pleats * np.maximum(size - body, 0.0))
        new = size + (np.where(size > body, tight, size) - size) * share
        out = np.c_[np.sin(turn) * new, height, np.cos(turn) * new + np.interp(height, level_y, middle)]
        poses.append(np.where(skirt[:, None], out, inside))
    fold = front * outer * (1.0 - smooth((np.abs(cloth - down - 0.02) - 0.03) / 0.04))
    return poses[0], poses[1], follow, fold


def relax(points, tris, same, amount, rounds=30):
    """Glaettet die Punkte mit amount > 0 (jeder rueckt zur Mitte seiner Nachbarn)."""
    count = same.max() + 1
    edges = np.unique(np.sort(same[np.concatenate([tris[:, (0, 1)], tris[:, (1, 2)], tris[:, (2, 0)]])], axis=1), axis=0)
    edges = edges[edges[:, 0] != edges[:, 1]]
    place, strength, degree = np.zeros((count, 3)), np.zeros(count), np.zeros(count)
    place[same], strength[same] = points, amount
    np.add.at(degree, edges.ravel(), 1)
    active = strength > 0
    for _ in range(rounds):
        total = np.zeros_like(place)
        np.add.at(total, edges[:, 0], place[edges[:, 1]])
        np.add.at(total, edges[:, 1], place[edges[:, 0]])
        mean = total / np.maximum(degree, 1)[:, None]
        place[active] += (mean - place)[active] * (0.6 * strength[active, None])
    return np.where((amount > 0)[:, None], place[same], points)


def lift(joint, degrees):
    """4x4: Drehung um die Querachse durch das Hueftgelenk, Bein nach vorn hoch."""
    a = -math.radians(degrees)
    m = np.eye(4)
    m[1:3, 1:3] = ((math.cos(a), -math.sin(a)), (math.sin(a), math.cos(a)))
    m[:3, 3] = joint - m[:3, :3] @ joint
    return m


def surface_normals(points, tris, same):
    """Weiche Normalen; Punkte an derselben Stelle (UV-Naht) teilen sich eine."""
    p = points[tris]
    face = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    total = np.zeros((same.max() + 1, 3))
    for k in range(3):
        np.add.at(total, same[tris[:, k]], face)
    total = total[same]
    return total / np.maximum(np.linalg.norm(total, axis=1, keepdims=True), 1e-12)


def build(model, prim):
    """[(Key-Name, Zeilen, Verschiebung, Normalen-Aenderung)]"""
    names = [model.nodes[j].name for j in model.skin_joints]
    points = prim.positions.astype(np.float64)
    tris = prim.indices.reshape(-1, 3).astype(np.int64)
    share = np.zeros((len(points), len(names)))
    np.add.at(share, (np.arange(len(points))[:, None], prim.joints.astype(int)), prim.weights)
    left, right = (share[:, names.index(b)] for b in THIGHS)
    still = share[:, [names.index(b) for b in STILL]].sum(axis=1)
    texture = model.materials[prim.material].texture
    colour = face_colours(prim, QImage.fromData(model.images[texture][1]))
    is_blue = (colour[:, 2] > colour[:, 0] + 40) & (colour[:, 2] > 70)
    centre = points[tris].mean(axis=1)
    is_blue &= (centre[:, 1] > SKIRT_Y[0]) & (centre[:, 1] < SKIRT_Y[1])
    ours = (left + right + still > 0.97) & (points[:, 1] > REGION_Y[0]) & (points[:, 1] < REGION_Y[1])
    blue = np.zeros(len(points), bool)
    blue[tris[is_blue]] = True
    blue &= ours
    if blue.sum() < 100:
        raise Model3DLoadError("Kein Rock gefunden.", mesh=MESH)
    leg = (left + right + share[:, [names.index(b) for b in SHINS]].sum(axis=1) > 0.97) & ~blue
    level_y = np.linspace(LEG_LOW_Y, points[blue, 1].max() - 0.01, LEVELS)
    middle, shell = body_shell(points, leg, ours, level_y)
    # Helle Falten sind nicht blau genug: Was deutlich vom Koerper absteht, gehoert auch zum Rock
    size, turn = around(points, level_y, middle)
    off = size - shell_at(points[:, 1], turn, level_y, shell)
    blue |= ours & (off > 0.012) & (points[:, 1] > SKIRT_Y[0]) & (points[:, 1] < SNUG_Y[1] - 0.01)
    # ... und Haut, auf die in der Textur Blau abgefaerbt hat, nicht
    blue &= (off > 0.018 * smooth((SKIN_TOP_Y - points[:, 1]) / 0.04)) | (points[:, 1] > SKIN_TOP_Y) | (points[:, 2] < 0.03)
    joints = [np.linalg.inv(model.inverse_bind[names.index(b)])[:3, 3] for b in THIGHS]
    side = np.where(left + right > 0.02, left / np.maximum(left + right, 1e-9),
                    smooth(points[:, 0] / 0.08 + 0.5))
    same = np.unique(points.round(5), axis=0, return_inverse=True)[1].ravel()
    near = tris[(points[tris][:, :, 1] > REGION_Y[0] - 0.05).any(axis=1)
                & (points[tris][:, :, 1] < REGION_Y[1] + 0.05).any(axis=1)]
    rest_normal = surface_normals(points, near, same)
    keys = []
    for degrees in ANGLES:
        lifts = [lift(j, degrees) for j in joints]
        now = (left[:, None, None] * lifts[0] + right[:, None, None] * lifts[1]
               + (1 - left - right)[:, None, None] * np.eye(4))
        still_pose, leg_pose, bend, fold = drape(points, blue, degrees, joints[0][1], level_y, middle, shell)
        thigh = side[:, None, None] * lifts[0] + (1 - side)[:, None, None] * lifts[1]
        posed = np.einsum("nij,nj->ni", thigh, np.c_[leg_pose, np.ones(len(points))])[:, :3]
        posed = posed * bend[:, None] + still_pose * (1 - bend)[:, None]
        posed = np.c_[relax(posed, near, same, fold), np.ones(len(points))]
        shift = np.zeros_like(points)
        shift[ours] = np.linalg.solve(now[ours], posed[ours][:, :, None])[:, :3, 0] - points[ours]
        fade = smooth((points[:, 1] - REGION_Y[0]) / 0.03) * smooth((REGION_Y[1] - points[:, 1]) / 0.05)
        shift *= fade[:, None]
        moved = np.einsum("nij,nj->ni", now, np.c_[points + shift, np.ones(len(points))])[:, :3]
        wanted = surface_normals(moved, near, same)
        back = np.linalg.solve(now[:, :3, :3], wanted[:, :, None])[:, :, 0]
        back /= np.maximum(np.linalg.norm(back, axis=1, keepdims=True), 1e-12)
        rows = np.flatnonzero(np.linalg.norm(shift, axis=1) > 2e-5)
        for name, part in (("L", side), ("R", 1 - side)):
            keys.append((f"ThighUp{degrees}_{name}", rows, (shift[rows] * part[rows, None]).astype(np.float32),
                         ((back - rest_normal)[rows] * part[rows, None]).astype(np.float32)))
        logger.info("%d Grad: %d Punkte, groesste Verschiebung %.1f cm", degrees, len(rows),
                    100 * np.linalg.norm(shift, axis=1).max())
    return keys


def write(src, dst, keys):
    """GLB neu schreiben: die Keys als Sparse-Accessors anhaengen."""
    with open(src, "rb") as f:
        raw = f.read()
    jlen = struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20:20 + jlen])
    blen = struct.unpack_from("<I", raw, 20 + jlen)[0]
    out = bytearray(raw[28 + jlen:28 + jlen + blen])
    mesh = next(m for m in gltf["meshes"] if m["name"] == MESH)
    names = mesh.setdefault("extras", {}).setdefault("targetNames", [])
    if any(n.startswith("ThighUp") for n in names):
        raise Model3DLoadError("Das Modell hat schon ThighUp-Keys. Bitte das Modell davor als Eingabe nehmen.")

    def view(data):
        while len(out) % 4:
            out.append(0)
        gltf["bufferViews"].append({"buffer": 0, "byteOffset": len(out), "byteLength": len(data)})
        out.extend(data)
        return len(gltf["bufferViews"]) - 1

    def accessor(count, rows=None, values=None):
        entry = {"componentType": 5126, "count": count, "type": "VEC3", "min": [0.0] * 3, "max": [0.0] * 3}
        if rows is not None:
            entry["min"] = np.minimum(values.min(axis=0), 0).tolist()
            entry["max"] = np.maximum(values.max(axis=0), 0).tolist()
            entry["sparse"] = {"count": len(rows), "indices": {"bufferView": rows_view[id(rows)], "componentType": 5125},
                               "values": {"bufferView": view(values.tobytes())}}
        gltf["accessors"].append(entry)
        return len(gltf["accessors"]) - 1

    rows_view = {}
    for name, rows, shift, normal in keys:
        if id(rows) not in rows_view:
            rows_view[id(rows)] = view(rows.astype("<u4").tobytes())
        for prim in mesh["primitives"]:
            count = gltf["accessors"][prim["attributes"]["POSITION"]]["count"]
            if gltf["materials"][prim["material"]]["name"] == MESH:
                target = {"POSITION": accessor(count, rows, shift), "NORMAL": accessor(count, rows, normal)}
            else:
                target = {"POSITION": accessor(count)}       # glTF: jedes Primitiv braucht gleich viele Targets
            prim["targets"].append(target)
        names.append(name)
        if "weights" in mesh:
            mesh["weights"].append(0.0)
    while len(out) % 4:
        out.append(0)
    gltf["buffers"][0]["byteLength"] = len(out)
    js = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    js += b" " * (-len(js) % 4)
    with open(dst, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(out)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(out), 0x004E4942) + bytes(out))


def main():
    src, dst = sys.argv[1], sys.argv[2]
    app = QGuiApplication([])  # noqa: F841  (QImage braucht sie)
    model = load_glb(src)
    node = next(n for n in model.nodes if n.name == MESH)
    prim = next(p for p in model.meshes[node.mesh] if model.materials[p.material].name == MESH)
    write(src, dst, build(model, prim))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
