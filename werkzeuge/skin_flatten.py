"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  werkzeuge.skin_flatten
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Eingebackene Glanzstreifen und Knie-Rosa auf Finjas Beinen aus der Meshy-Textur nehmen.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Eingebackene Glanzstreifen und Knie-Rosa auf Finjas Beinen aus der Meshy-Textur nehmen.

Meshy malt Licht in die Grundfarbe: helle Streifen hinten am Oberschenkel, rosa Knie. Im VPet wandern sie mit
dem Bein und sehen aus wie falsches Licht (der Renderer schattiert selbst). Das Skript sucht die Haut zwischen
Sockenrand und Rock (Vertices an den Bein-Bones, Ruhepose-Hoehe), rechnet daraus einen weichen Grundton und
zieht dort jede Abweichung auf KEEP zusammen. Blau (Rock) und Weiss unterhalb des Sockenrands bleiben.

Aufruf (aus dem Test-Ordner, VPet-venv): skin_flatten.py <eingabe.glb> <ausgabe.glb> [vorschau.png]
Nach einem neuen Export aus Blender erneut ausfuehren (nach uv_inset.py).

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
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.getcwd())
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPolygonF  # noqa: E402

from render3d.gltf_model import load_glb  # noqa: E402

logger = logging.getLogger("tools.skin_flatten")

MESH, MATERIAL_IMAGE = "Finja_Koerper", 1
LEG_BONES = ("LeftUpLeg", "LeftLeg", "RightUpLeg", "RightLeg")
SKIN_Y = (0.265, 0.56)      # Ruhepose-Hoehe (m): ueber dem Sockenrand bis unter den Rock
KEEP = 0.3                  # so viel der Abweichung vom Grundton bleibt (Haut-Struktur)
WORK = 1024                 # Grundton auf dieser Aufloesung rechnen
BLUR_PX = 18                # Grundton-Weichheit (bei WORK)
FEATHER_PX = 24             # Rand nach innen weich auslaufen lassen (volle Aufloesung)
JPEG_QUALITY = 95


def box_blur(img, radius, axis_mask=None):
    """Separierbarer Kastenfilter ueber Integralbilder (2 Durchgaenge ~ Gauss)."""
    out = img.astype(np.float64)
    for _ in range(2):
        for axis in (0, 1):
            pad = [(0, 0)] * out.ndim
            pad[axis] = (radius + 1, radius)
            c = np.cumsum(np.pad(out, pad, mode="edge"), axis=axis)
            hi = np.take(c, range(2 * radius + 1, c.shape[axis]), axis=axis)
            lo = np.take(c, range(0, c.shape[axis] - 2 * radius - 1), axis=axis)
            out = (hi - lo) / (2 * radius + 1)
    return out


def qimage_rgb(image):
    image = image.convertToFormat(QImage.Format.Format_RGB888)
    w, h = image.width(), image.height()
    return np.frombuffer(image.constBits(), np.uint8, image.sizeInBytes()).reshape(h, image.bytesPerLine())[:, :w * 3] \
        .reshape(h, w, 3).copy()


def rgb_qimage(arr):
    h, w, _ = arr.shape
    arr = np.ascontiguousarray(arr)
    return QImage(arr.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()


def skin_mask(model, size):
    """Maske (size x size, 0/1) der Bein-Haut-Dreiecke im UV-Raum."""
    node = next(n for n in model.nodes if n.name == MESH)
    prim = model.meshes[node.mesh][0]
    names = [model.nodes[j].name for j in model.skin_joints]
    leg = [i for i, n in enumerate(names) if n in LEG_BONES]
    w = sum(np.isin(prim.joints[:, k], leg) * prim.weights[:, k] for k in range(4))
    y = prim.positions[:, 1]
    ok = (w > 0.5) & (y >= SKIN_Y[0]) & (y < SKIN_Y[1])
    tris = prim.indices.reshape(-1, 3)
    tris = tris[ok[tris].all(axis=1)]
    mask = QImage(size, size, QImage.Format.Format_Grayscale8)
    mask.fill(0)
    painter = QPainter(mask)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255))
    uv = prim.uv0 * size
    for tri in tris:
        painter.drawPolygon(QPolygonF([QPointF(*uv[i]) for i in tri]))
    painter.end()
    arr = np.frombuffer(mask.constBits(), np.uint8, mask.sizeInBytes()).reshape(size, mask.bytesPerLine())[:, :size]
    return (arr > 127).astype(np.float32), len(tris)


def flatten(rgb, mask):
    size = rgb.shape[0]
    small_rgb = qimage_rgb(rgb_qimage(rgb).scaled(WORK, WORK, Qt.AspectRatioMode.IgnoreAspectRatio,
                                                  Qt.TransformationMode.SmoothTransformation)).astype(np.float64) / 255
    small_mask = mask[::size // WORK, ::size // WORK] > 0.5
    r, g, b = small_rgb[..., 0], small_rgb[..., 1], small_rgb[..., 2]
    mx, mn = small_rgb.max(-1), small_rgb.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1e-6)
    skin = small_mask & (b < r - 0.05)
    typical = np.median(sat[skin])
    base_src = skin & (sat > typical - 0.06) & (sat < typical + 0.08)     # ohne Glanz und ohne kraeftiges Rosa
    weight = box_blur(base_src.astype(np.float64), BLUR_PX)
    base = np.stack([box_blur(small_rgb[..., c] * base_src, BLUR_PX) for c in range(3)], -1)
    base = base / np.maximum(weight[..., None], 1e-6)
    fallback = small_rgb[base_src].mean(axis=0)
    base = np.where(weight[..., None] > 1e-3, base, fallback)
    base_img = rgb_qimage(np.clip(base * 255, 0, 255).astype(np.uint8)).scaled(
        size, size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    base_full = qimage_rgb(base_img)
    # Rand nach innen weich: auf 1/4 Aufloesung rechnen, dann hochskalieren (spart GBs)
    step = 4
    quarter = mask[::step, ::step]
    inner_q = (box_blur(quarter, max(1, FEATHER_PX // (2 * step))) * quarter).astype(np.float32)
    inner_img = QImage(np.ascontiguousarray((inner_q * 255).astype(np.uint8)).data, quarter.shape[1], quarter.shape[0],
                       quarter.shape[1], QImage.Format.Format_Grayscale8).copy()
    inner_img = inner_img.scaled(size, size, Qt.AspectRatioMode.IgnoreAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
    inner = np.frombuffer(inner_img.constBits(), np.uint8, inner_img.sizeInBytes()).reshape(
        size, inner_img.bytesPerLine())[:, :size]
    out = rgb.copy()
    for y0 in range(0, size, 512):                      # in Streifen: volle Aufloesung als float waere zu gross
        rows = slice(y0, y0 + 512)
        k = inner[rows].astype(np.float32) / 255 * mask[rows]
        if not k.any():
            continue
        rf = rgb[rows].astype(np.float32)
        bf = base_full[rows].astype(np.float32)
        k = k * np.clip((rf[..., 0] - rf[..., 2] - 10) / 30, 0, 1)    # kein Rock-Blau
        blended = rf + (bf + KEEP * (rf - bf) - rf) * k[..., None]
        out[rows] = np.clip(blended + 0.5, 0, 255).astype(np.uint8)
    return out, typical


def replace_image(src_path, dst_path, image_index, data):
    """GLB neu schreiben: Bytes eines Bildes ersetzen, folgende bufferViews verschieben."""
    raw = open(src_path, "rb").read()
    jlen = struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20:20 + jlen])
    bin_start = 20 + jlen + 8
    blen = struct.unpack_from("<I", raw, 20 + jlen)[0]
    blob = raw[bin_start:bin_start + blen]
    view_index = gltf["images"][image_index]["bufferView"]
    views = gltf["bufferViews"]
    order = sorted(range(len(views)), key=lambda i: views[i].get("byteOffset", 0))
    out = bytearray()
    for i in order:
        v = views[i]
        chunk = data if i == view_index else blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]
        while len(out) % 4:
            out.append(0)
        v["byteOffset"] = len(out)
        v["byteLength"] = len(chunk)
        out += chunk
    while len(out) % 4:
        out.append(0)
    gltf["buffers"][0]["byteLength"] = len(out)
    js = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(out)
    with open(dst_path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(out), 0x004E4942) + bytes(out))


def main():
    src, dst = sys.argv[1], sys.argv[2]
    preview = sys.argv[3] if len(sys.argv) > 3 else None
    app = QGuiApplication([])  # noqa: F841  (QImage/QPainter brauchen sie)
    model = load_glb(src)
    mime, data = model.images[MATERIAL_IMAGE][:2]
    rgb = qimage_rgb(QImage.fromData(data))
    size = rgb.shape[0]
    mask, count = skin_mask(model, size)
    out, typical = flatten(rgb, mask)
    image = rgb_qimage(out)
    buffer = QByteArray()
    device = QBuffer(buffer)
    device.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(device, "JPG", JPEG_QUALITY)
    device.close()
    replace_image(src, dst, MATERIAL_IMAGE, bytes(buffer))
    logger.info("%d Haut-Dreiecke, Saettigung typisch %.2f, Textur %d -> %d KB (%s)",
                count, typical, len(data) // 1024, buffer.size() // 1024, mime)
    if preview:
        ys, xs = np.nonzero(mask)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        both = np.concatenate([rgb[y0:y1, x0:x1], out[y0:y1, x0:x1]], axis=1)
        rgb_qimage(both).scaled(1600, 800, Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation).save(preview)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
