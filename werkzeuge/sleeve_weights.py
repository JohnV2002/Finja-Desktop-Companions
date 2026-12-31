"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  werkzeuge.sleeve_weights
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Aermel sauber an den Arm haengen: gleichmaessige Gewichte rund um den Arm, weicher Uebergang an der Achsel.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Aermel sauber an den Arm haengen: gleichmaessige Gewichte rund um den Arm, weicher Uebergang an der Achsel.

Aufruf (im Ordner Test): python werkzeuge/sleeve_weights.py <eingabe.glb> <ausgabe.glb>

Innen am Aermel hingen Punkte noch zu 5 bis 25 % am Rumpf und am Buendchen unterschiedlich stark an der Hand. Hob
Finja die Arme, zog der Rumpf am Stoff: Dellen im Aermel, Zickzack im Buendchen. Hier bekommt jeder Ring um den Arm
dieselben Gewichte. An der Achsel ist der Aermel mit der Bluse verwachsen; dort laufen die Gewichte weich ineinander
(Diffusion ueber die Kanten). Alles andere bleibt, wie es ist.
Nach einem neuen Blender-Export vor skirt_keys.py laufen lassen.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""
import heapq
import json
import logging
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.getcwd())
from render3d.gltf_model import load_glb  # noqa: E402
from render3d.pose import Pose  # noqa: E402

logger = logging.getLogger("tools.sleeve_weights")

MESH = "Finja_Koerper"
FREE = ("Hair", "Collar", "Tie", "Head", "neck", "Ear")     # diese Punkte bleiben unveraendert
# Entlang der Linie Schulter -> Handgelenk (m ab Schulter):
SHOULDER = (-.045, .055)     # bis hierhin loest sich der Aermel vom Rumpf
ELBOW = (.07, .23)           # Oberarm -> Unterarm
CUFF, CUFF_HAND = (.255, .345), .62      # das Buendchen folgt der Hand zu einem Teil
SOLID = .155                 # ab hier haengt der Aermel nirgends mehr an der Bluse
WEB_FROM = .02               # Achsel: Kanten zwischen Aermel und Rumpf ab hier
WEB_REACH = (.015, .060)     # so weit (m, ueber den Stoff) reicht der weiche Uebergang
HOLD = 40.0                  # wie fest Punkte ausserhalb der Achsel an ihrem Sollwert haengen


def step(value, low, high):
    x = np.clip((value - low) / (high - low), 0.0, 1.0)
    return x * x * (3 - 2 * x)


def walk(count, edges, lengths, starts):
    """Kuerzester Weg ueber die Kanten zu den Startpunkten (m)."""
    links = [[] for _ in range(count)]
    for (a, b), d in zip(edges, lengths):
        links[a].append((b, d))
        links[b].append((a, d))
    far = np.full(count, np.inf)
    far[starts] = 0.0
    queue = [(0.0, int(s)) for s in starts]
    while queue:
        d, a = heapq.heappop(queue)
        if d > far[a] or d > .2:
            continue
        for b, w in links[a]:
            if d + w < far[b]:
                far[b] = d + w
                heapq.heappush(queue, (d + w, b))
    return far


def solve(model):
    """Neue Gewichte (Punkte x Knochen) des Koerper-Meshes."""
    prim = model.meshes[next(n for n in model.nodes if n.name == MESH).mesh][0]
    names = [model.nodes[j].name for j in model.skin_joints]
    pose = Pose(model)
    joint = lambda name: pose.rest_globals[pose.node(name)][:3, 3]    # noqa: E731
    full = np.zeros((len(prim.positions), len(names)))
    for k in range(4):
        np.add.at(full, (np.arange(len(full)), prim.joints[:, k].astype(int)), prim.weights[:, k])
    # UV-Naehte verdoppeln Punkte: gleiche Stelle = ein Punkt
    _, weld = np.unique(np.round(prim.positions.astype(float), 6), axis=0, return_inverse=True)
    weld = weld.ravel()
    count = weld.max() + 1
    place, old = np.zeros((count, 3)), np.zeros((count, len(names)))
    place[weld], old[weld] = prim.positions, full
    tris = weld[prim.indices.reshape(-1, 3).astype(int)]
    edges = np.unique(np.sort(np.concatenate((tris[:, :2], tris[:, 1:], tris[:, ::2])), axis=1), axis=0)
    edges = edges[edges[:, 0] != edges[:, 1]]
    lengths = np.linalg.norm(place[edges[:, 0]] - place[edges[:, 1]], axis=1).clip(1e-5)
    owner = np.array(names)[old.argmax(axis=1)]
    free = np.array([str(o).startswith(FREE) for o in owner])
    new = old.copy()
    for side in ("Left", "Right"):
        arm = [names.index(side + b) for b in ("Arm", "ForeArm", "Hand")]
        start, wrist = joint(side + "Arm"), joint(side + "Hand")
        along = (place - start) @ ((wrist - start) / np.linalg.norm(wrist - start))
        share = old[:, arm].sum(axis=1)
        sleeve = (share >= .35) & ~free
        crossing = sleeve[edges[:, 0]] != sleeve[edges[:, 1]]
        web = edges[crossing & (along[edges].max(axis=1) > WEB_FROM)]
        web = np.unique(web[~free[web].any(axis=1)])
        far = walk(count, edges, lengths, web)
        # Sollwerte: rund um den Arm ueberall gleich
        hand = CUFF_HAND * step(along, *CUFF)
        fore = step(along, *ELBOW) * (1 - hand)
        torso = old.copy()
        torso[:, arm] = 0.0
        torso /= torso.sum(axis=1, keepdims=True).clip(1e-9)
        body = np.where(old[:, arm].sum(axis=1) < .999, 1 - step(along, *SHOULDER), 0.0)
        goal = torso * body[:, None]
        for column, value in zip(arm, (1 - fore - hand, fore, hand)):
            goal[:, column] += (1 - body) * value
        goal[~sleeve] = old[~sleeve]
        solid = sleeve & (along >= SOLID)
        open_ = ~free & ~solid & ((sleeve & (along > SHOULDER[0])) | (far < WEB_REACH[1]))
        index = np.full(count, -1)
        index[open_] = np.arange(open_.sum())
        matrix = np.zeros((open_.sum(), open_.sum()))
        right = np.zeros((open_.sum(), len(names)))
        fixed = np.where(sleeve[:, None], goal, old)
        scale = np.median(lengths[open_[edges].any(axis=1)])
        for (a, b), d in zip(edges, lengths):
            pull = scale / d
            for p, q in ((a, b), (b, a)):
                if index[p] < 0 or free[q]:
                    continue
                matrix[index[p], index[p]] += pull
                if index[q] >= 0:
                    matrix[index[p], index[q]] -= pull
                else:
                    right[index[p]] += pull * fixed[q]
        hold = 1e-4 + HOLD * step(far[open_], *WEB_REACH)
        matrix[np.arange(len(hold)), np.arange(len(hold))] += hold
        right += hold[:, None] * goal[open_]
        new[open_] = np.linalg.solve(matrix, right)
        new[solid] = goal[solid]
        logger.info("%s: %d Aermelpunkte, %d an der Achsel, %d neu gerechnet", side, sleeve.sum(), len(web), open_.sum())
    return new[weld], (np.abs(new - old).max(axis=1) > 1e-4)[weld]


def write(src, dst, model, weights, changed):
    """Gewichte (hoechstens vier je Punkt) an Ort und Stelle in die GLB schreiben."""
    raw = bytearray(open(src, "rb").read())
    size = struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20:20 + size])
    mesh = gltf["meshes"][next(n for n in gltf["nodes"] if n.get("name") == MESH and "mesh" in n)["mesh"]]
    parts = mesh["primitives"][0]["attributes"]
    kinds = {5121: ("B", 255), 5123: ("H", 65535), 5126: ("f", 1)}

    def accessor(name):
        a = gltf["accessors"][parts[name]]
        view = gltf["bufferViews"][a["bufferView"]]
        code, full = kinds[a["componentType"]]
        begin = 28 + size + view.get("byteOffset", 0) + a.get("byteOffset", 0)
        return begin, view.get("byteStride", 4 * struct.calcsize(code)), code, full

    joints, values = accessor("JOINTS_0"), accessor("WEIGHTS_0")
    best = np.argsort(-weights, axis=1)[:, :4]
    amount = np.take_along_axis(weights, best, axis=1).clip(0)
    amount /= amount.sum(axis=1, keepdims=True)
    for v in np.flatnonzero(changed):
        w = amount[v]
        if values[2] != "f":
            w = np.round(w * values[3]).astype(int)
            w[0] += values[3] - w.sum()
        struct.pack_into("<4" + joints[2], raw, joints[0] + v * joints[1], *(int(j) for j in best[v]))
        struct.pack_into("<4" + values[2], raw, values[0] + v * values[1], *(w.tolist()))
    with open(dst, "wb") as f:
        f.write(raw)


def main():
    model = load_glb(sys.argv[1])
    weights, changed = solve(model)
    write(sys.argv[1], sys.argv[2], model, weights, changed)
    logger.info("%d Punkte geaendert", int(changed.sum()))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
