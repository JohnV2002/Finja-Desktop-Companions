"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  werkzeuge.uv_inset
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: UV-Inseln im GLB an ihren Raendern ein paar Texel nach innen ruecken (Meshy-Atlas ohne Abstand).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

UV-Inseln im GLB an ihren Raendern ein paar Texel nach innen ruecken (Meshy-Atlas ohne Abstand).
Die Textur bleibt gleich: der Streifen zwischen neuem und altem Rand gehoert schon zur eigenen Insel,
so mischt Filterung/Mipmap an der Naht keine Fremdfarbe (Rock-Blau, Socken-Weiss) mehr ein.
Aufruf: uv_inset.py <glb> <ausgabe.glb> <texel> <accessor-uv:accessor-index:texturgroesse> ...
Finja-Final.glb (2026-12-06): 8 9:13:8192 336:339:2048 342:345:2048 354:357:8192 360:357:8192 365:368:8192 371:368:8192
(Koerper, beide Haende, vier Schweife). Nach einem neuen Export aus Blender erneut ausfuehren.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""
import json, logging, struct, sys
import numpy as np

logger = logging.getLogger("tools.uv_inset")
logging.basicConfig(level=logging.INFO, format="%(message)s")

src, dst, texels = sys.argv[1], sys.argv[2], float(sys.argv[3])
jobs = [tuple(int(x) for x in a.split(":")) for a in sys.argv[4:]]
data = bytearray(open(src, "rb").read())
jlen = struct.unpack_from("<I", data, 12)[0]
g = json.loads(data[20:20 + jlen])
bin_start = 20 + jlen + 8

def view(acc_i):
    acc = g["accessors"][acc_i]; bv = g["bufferViews"][acc["bufferView"]]
    comps = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[acc["type"]]
    dtype = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[acc["componentType"]]
    size = np.dtype(dtype).itemsize * comps
    stride = bv.get("byteStride", size)
    off = bin_start + bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    arr = np.ndarray((acc["count"], comps), dtype, buffer=data, offset=off, strides=(stride, np.dtype(dtype).itemsize))
    return arr

done = set()
for uv_i, idx_i, tex in jobs:
    if uv_i in done:
        continue
    done.add(uv_i)
    uv = view(uv_i); tris = view(idx_i).reshape(-1, 3).astype(np.int64)
    P = uv.astype(np.float64).copy()
    # Randkanten: kommen in nur einem Dreieck vor (Naht = andere Vertex-Indizes)
    e = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    third = np.concatenate([tris[:, 2], tris[:, 0], tris[:, 1]])
    key = np.sort(e, axis=1)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    border = cnt[inv.ravel()] == 1
    be, bt = e[border], third[border]
    d = P[be[:, 1]] - P[be[:, 0]]
    n = np.stack([-d[:, 1], d[:, 0]], 1)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    flip = ((P[bt] - P[be[:, 0]]) * n).sum(1) < 0      # nach innen = zur dritten Ecke
    n[flip] *= -1
    acc_n = np.zeros_like(P); np.add.at(acc_n, be[:, 0], n); np.add.at(acc_n, be[:, 1], n)
    hits = np.zeros(len(P)); np.add.at(hits, be.ravel(), 1)
    move = hits > 0
    dirs = acc_n[move]; length = np.linalg.norm(dirs, axis=1, keepdims=True)
    unit = dirs / np.maximum(length, 1e-12)
    # mittlere Kantennormale -> Versatz so, dass beide Kanten ~texels weit wandern (spitze Ecken begrenzt)
    cos_half = np.clip(length[:, 0] / np.maximum(hits[move], 1), 0.5, 1.0)
    amount = texels / tex / cos_half
    # nicht weiter als 30 % der kuerzesten anliegenden Dreieckskante (kleine Dreiecke nicht umklappen)
    elen = np.linalg.norm(P[e[:, 1]] - P[e[:, 0]], axis=1)
    minlen = np.full(len(P), np.inf); np.minimum.at(minlen, e[:, 0], elen); np.minimum.at(minlen, e[:, 1], elen)
    amount = np.minimum(amount, 0.3 * minlen[move])
    newP = P.copy(); newP[move] += unit * amount[:, None]
    # Pruefen: kein Dreieck kippt
    def area(Q): a, b, c = Q[tris[:, 0]], Q[tris[:, 1]], Q[tris[:, 2]]; return (b[:, 0]-a[:, 0])*(c[:, 1]-a[:, 1]) - (b[:, 1]-a[:, 1])*(c[:, 0]-a[:, 0])
    a0, a1 = area(P), area(newP)
    bad = (np.sign(a0) != np.sign(a1)) & (np.abs(a0) > 0)
    if bad.any():   # betroffene Ecken zuruecksetzen
        newP[np.unique(tris[bad])] = P[np.unique(tris[bad])]
    uv[:] = newP.astype(np.float32)
    logger.info("accessor %d: %d Ecken, %d am Rand verschoben, Median %.1f Texel, %d Dreiecke zurueckgesetzt",
                uv_i, len(P), move.sum(), np.median(amount) * tex, bad.sum())
open(dst, "wb").write(data)
