"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  render3d.gltf_model
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Minimaler GLB-Lader (glTF 2.0, binaer) fuer Finjas Modell.

  New in v0.10.0:
    - Material: alphaMode "BLEND" (durchsichtig) und KHR_materials_unlit (ohne Licht), z. B. fuer Seifenblasen.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Minimaler GLB-Lader (glTF 2.0, binaer) fuer Finjas Modell.

Liest genau das, was der Renderer braucht: Knoten-Hierarchie, Skin, Meshes mit
Skinning-Attributen, Materialien, Texturen (als Bytes) und Animationen.
Keine Extensions, kein Sparse -- beides kommt in Finja-Final.glb nicht vor.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from dataclasses import dataclass, field
import json
from pathlib import Path
import struct

import numpy as np

from exceptions import Model3DLoadError

_GLB_MAGIC = 0x46546C67
_CHUNK_JSON = 0x4E4F534A
_CHUNK_BIN = 0x004E4942
_COMPONENT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_NORMALIZE = {5121: 255.0, 5123: 65535.0}
_WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


@dataclass
class Node:
    name: str
    parent: int
    children: list
    translation: np.ndarray
    rotation: np.ndarray  # Quaternion x, y, z, w
    scale: np.ndarray
    mesh: int = -1
    skin: int = -1


@dataclass
class Primitive:
    positions: np.ndarray
    normals: np.ndarray
    uv0: np.ndarray
    uv1: np.ndarray
    joints: np.ndarray
    weights: np.ndarray
    indices: np.ndarray
    material: int
    morph: "Morph | None" = None


@dataclass
class Morph:
    """Shape Keys (glTF morph targets) eines Primitivs, nur fuer die Vertices, die sich bewegen."""
    names: list           # Shape-Key-Namen in Target-Reihenfolge
    rows: np.ndarray      # betroffene Vertex-Indizes (sortiert)
    positions: np.ndarray  # (Targets, len(rows), 3) Verschiebungen
    normals: np.ndarray    # (Targets, len(rows), 3) Normalen-Aenderungen


@dataclass
class Material:
    name: str
    base_color: tuple
    texture: int          # Index in GltfModel.images, -1 = keine Textur
    tex_coord: int
    alpha_mask: bool
    alpha_cutoff: float
    alpha_blend: bool = False
    unlit: bool = False   # KHR_materials_unlit: Farbe ohne Licht (Bilder wie die Seifenblase)


@dataclass
class Channel:
    node: int
    path: str             # translation / rotation / scale
    times: np.ndarray
    values: np.ndarray
    step: bool
    loop: bool = False    # erster == letzter Key: geschlossene Schleife (Gehen/Rennen)


@dataclass
class Clip:
    name: str
    duration: float
    channels: list = field(default_factory=list)


@dataclass
class GltfModel:
    nodes: list
    roots: list
    meshes: list          # Liste von Listen mit Primitive
    materials: list
    images: list          # (mime, bytes)
    skin_joints: list     # Knoten-Indizes
    inverse_bind: np.ndarray
    clips: dict

    def morph_names(self):
        """Alle Shape-Key-Namen des Modells (z. B. Blink, Blink_L, Blink_R)."""
        return {name for mesh in self.meshes for prim in mesh if prim.morph for name in prim.morph.names}

    def node_index(self, name):
        for index, node in enumerate(self.nodes):
            if node.name == name:
                return index
        return -1


class _Reader:
    def __init__(self, gltf, binary):
        self.gltf = gltf
        self.binary = binary

    def _read(self, index, view_index, byte_offset, component, width, count):
        dtype = np.dtype(_COMPONENT[component]).newbyteorder("<")
        view = self.gltf["bufferViews"][view_index]
        offset = view.get("byteOffset", 0) + byte_offset
        stride = view.get("byteStride", 0) or dtype.itemsize * width
        end = offset + stride * (count - 1) + dtype.itemsize * width
        if count and end > len(self.binary):
            raise Model3DLoadError("Accessor zeigt ueber das Ende des Binaerblocks.", accessor=index)
        return np.ndarray((count, width), dtype=dtype, buffer=self.binary, offset=offset,
                          strides=(stride, dtype.itemsize)).copy()

    def accessor(self, index):
        acc = self.gltf["accessors"][index]
        width = _WIDTH[acc["type"]]
        count = acc["count"]
        if "bufferView" in acc:
            data = self._read(index, acc["bufferView"], acc.get("byteOffset", 0), acc["componentType"], width, count)
        else:  # nur Sparse-Werte, Rest ist 0 (so speichert Blender Shape Keys)
            data = np.zeros((count, width), _COMPONENT[acc["componentType"]])
        sparse = acc.get("sparse")
        if sparse:
            n = sparse["count"]
            idx, val = sparse["indices"], sparse["values"]
            rows = self._read(index, idx["bufferView"], idx.get("byteOffset", 0), idx["componentType"], 1, n)[:, 0]
            if n and rows.max() >= count:
                raise Model3DLoadError("Sparse-Index ausserhalb des Accessors.", accessor=index)
            data[rows.astype(np.int64)] = self._read(index, val["bufferView"], val.get("byteOffset", 0),
                                                     acc["componentType"], width, n)
        if acc.get("normalized") and acc["componentType"] in _NORMALIZE:
            data = data.astype(np.float32) / _NORMALIZE[acc["componentType"]]
        return data if width > 1 else data[:, 0]

    def image_bytes(self, image):
        view = self.gltf["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        return image.get("mimeType", ""), bytes(self.binary[start:start + view["byteLength"]])


def _split_glb(raw):
    if len(raw) < 20:
        raise Model3DLoadError("Die GLB-Datei ist zu kurz.")
    magic, version, length = struct.unpack_from("<III", raw, 0)
    if magic != _GLB_MAGIC or version != 2 or length > len(raw):
        raise Model3DLoadError("Keine gueltige glTF-2.0-Binaerdatei.", version=version)
    json_chunk = binary = None
    offset = 12
    while offset + 8 <= length:
        size, kind = struct.unpack_from("<II", raw, offset)
        chunk = raw[offset + 8:offset + 8 + size]
        if kind == _CHUNK_JSON:
            json_chunk = json.loads(bytes(chunk).decode("utf-8"))
        elif kind == _CHUNK_BIN:
            binary = chunk
        offset += 8 + size
    if json_chunk is None or binary is None:
        raise Model3DLoadError("GLB ohne JSON- oder Binaerblock.")
    return json_chunk, binary


def _skin_weights(reader, attrs, count):
    """Bis zu 4 staerkste Knochen pro Vertex. Exporter ohne "auf 4 begrenzen" liefern mehr Sets
    (JOINTS_1, JOINTS_2 ...); die schwaechsten Einfluesse fallen weg, der Rest wird normiert."""
    sets = []
    k = 0
    while f"JOINTS_{k}" in attrs and f"WEIGHTS_{k}" in attrs:
        sets.append((reader.accessor(attrs[f"JOINTS_{k}"]).astype(np.float32),
                     reader.accessor(attrs[f"WEIGHTS_{k}"]).astype(np.float32)))
        k += 1
    if not sets:
        return np.zeros((count, 4), np.float32), np.zeros((count, 4), np.float32)
    joints = np.concatenate([j for j, _ in sets], axis=1)
    weights = np.concatenate([w for _, w in sets], axis=1)
    if joints.shape[1] > 4:
        strongest = np.argsort(-weights, axis=1, kind="stable")[:, :4]
        joints = np.take_along_axis(joints, strongest, axis=1)
        weights = np.take_along_axis(weights, strongest, axis=1)
    total = weights.sum(axis=1, keepdims=True)
    weights = np.where(total > 0, weights / np.maximum(total, 1e-8), weights)
    return np.ascontiguousarray(joints), np.ascontiguousarray(weights)


def _morph(reader, prim, names, count):
    targets = prim.get("targets") or []
    if not targets:
        return None
    zero = np.zeros((count, 3), np.float32)
    positions = np.stack([reader.accessor(t["POSITION"]).astype(np.float32) if "POSITION" in t else zero
                          for t in targets])
    normals = np.stack([reader.accessor(t["NORMAL"]).astype(np.float32) if "NORMAL" in t else zero
                        for t in targets])
    if positions.shape[1] != count:
        raise Model3DLoadError("Shape Key passt nicht zur Vertexanzahl.")
    rows = np.flatnonzero((np.abs(positions) > 1e-7).any(axis=(0, 2)) | (np.abs(normals) > 1e-7).any(axis=(0, 2)))
    if not len(rows):
        return None
    names = list(names) + [f"target_{i}" for i in range(len(names), len(targets))]
    return Morph(names[:len(targets)], rows, positions[:, rows], normals[:, rows])


def _primitive(reader, prim, morph_names=()):
    attrs = prim["attributes"]
    if prim.get("mode", 4) != 4 or "POSITION" not in attrs or "indices" not in prim:
        raise Model3DLoadError("Nur indizierte Dreiecke werden unterstuetzt.")
    positions = reader.accessor(attrs["POSITION"]).astype(np.float32)
    count = len(positions)
    normals = reader.accessor(attrs["NORMAL"]).astype(np.float32) if "NORMAL" in attrs else np.zeros((count, 3), np.float32)
    uv0 = reader.accessor(attrs["TEXCOORD_0"]).astype(np.float32) if "TEXCOORD_0" in attrs else np.zeros((count, 2), np.float32)
    uv1 = reader.accessor(attrs["TEXCOORD_1"]).astype(np.float32) if "TEXCOORD_1" in attrs else uv0
    joints, weights = _skin_weights(reader, attrs, count)
    indices = reader.accessor(prim["indices"]).astype(np.uint32)
    if indices.size and indices.max() >= count:
        raise Model3DLoadError("Dreiecksindex ausserhalb der Vertexliste.")
    return Primitive(positions, normals, uv0, uv1, joints, weights, indices, prim.get("material", -1),
                     _morph(reader, prim, morph_names, count))


SEAM_SIGMA_KEYS = 1.5   # Glaettung an der Loop-Naht (Gauss, in Keys) ...
SEAM_REACH_KEYS = 2.5   # ... die nach so vielen Keys von der Naht weg ausblendet


def _is_closed(values):
    return len(values) > 2 and bool(np.allclose(values[0], values[-1], atol=1e-5))


def _smooth_seam(values, rotation):
    """Glaettet die Naht einer geschlossenen Schleife. Beim Zuschneiden eines Zyklus auf ganze Bilder wird
    das letzte Stueck gestaucht: Position stimmt an der Naht, die Geschwindigkeit springt (Finjas Walking/
    Running: 3-8x staerker als irgendwo sonst im Zyklus). Ganze Figur ruckt dann bei jedem Zyklus-Neustart,
    Haare und Federn werden mitgerissen. Nur die Keys nahe der Naht aendern sich; der Rest bleibt exakt."""
    v = values.astype(np.float64)
    if rotation:   # alle Quaternionen auf dieselbe Halbkugel, sonst mittelt man Gegenrichtungen
        v = v * np.where(np.sum(v * v[0], axis=1) < 0, -1.0, 1.0)[:, None]
    cyc = v[:-1]
    n = len(cyc)
    if n < 8:
        return values
    offsets = np.arange(-4, 5)
    kernel = np.exp(-0.5 * (offsets / SEAM_SIGMA_KEYS) ** 2)
    kernel /= kernel.sum()
    smooth = sum(w * np.roll(cyc, -int(o), axis=0) for o, w in zip(offsets, kernel))
    dist = np.minimum(np.arange(n), n - np.arange(n))
    blend = np.exp(-(dist / SEAM_REACH_KEYS) ** 2)[:, None]
    out = cyc + blend * (smooth - cyc)
    if rotation:
        out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)
    return np.vstack([out, out[:1]]).astype(values.dtype)


def _clip(reader, anim, node_count):
    clip = Clip(anim.get("name", "clip"), 0.0)
    for channel in anim["channels"]:
        target = channel["target"]
        if "node" not in target or target["path"] not in ("translation", "rotation", "scale"):
            continue
        sampler = anim["samplers"][channel["sampler"]]
        times = reader.accessor(sampler["input"]).astype(np.float32)
        values = reader.accessor(sampler["output"]).astype(np.float32)
        interpolation = sampler.get("interpolation", "LINEAR")
        if interpolation == "CUBICSPLINE":
            values = values.reshape(len(times), 3, -1)[:, 1]
        if target["node"] >= node_count or len(times) == 0:
            continue
        step = interpolation == "STEP"
        loop = not step and _is_closed(values)
        if loop:
            values = _smooth_seam(values, target["path"] == "rotation")
        clip.channels.append(Channel(target["node"], target["path"], times, values, step, loop))
        clip.duration = max(clip.duration, float(times[-1]))
    return clip


def load_glb(path, require_skin=True):
    """Liest eine GLB-Datei. Wirft Model3DLoadError bei jedem Format- oder Lesefehler.
    require_skin=False fuer starre Props (Essen, Moebel): dann sind skin_joints leer."""
    try:
        raw = memoryview(Path(path).read_bytes())
    except OSError as cause:
        raise Model3DLoadError("Die 3D-Modelldatei kann nicht gelesen werden.", cause=cause,
                               model_file=Path(path).name) from cause
    try:
        gltf, binary = _split_glb(raw)
        reader = _Reader(gltf, binary)
        nodes = []
        for entry in gltf.get("nodes", []):
            nodes.append(Node(
                name=entry.get("name", ""), parent=-1, children=list(entry.get("children", [])),
                translation=np.array(entry.get("translation", (0, 0, 0)), np.float64),
                rotation=np.array(entry.get("rotation", (0, 0, 0, 1)), np.float64),
                scale=np.array(entry.get("scale", (1, 1, 1)), np.float64),
                mesh=entry.get("mesh", -1), skin=entry.get("skin", -1),
            ))
            if "matrix" in entry:
                raise Model3DLoadError("Knoten mit 'matrix' statt TRS werden nicht unterstuetzt.", node=entry.get("name"))
        for index, node in enumerate(nodes):
            for child in node.children:
                nodes[child].parent = index
        scene = gltf.get("scenes", [{}])[gltf.get("scene", 0)]
        roots = list(scene.get("nodes", [i for i, n in enumerate(nodes) if n.parent < 0]))
        meshes = [[_primitive(reader, p, (mesh.get("extras") or {}).get("targetNames", ()))
                   for p in mesh["primitives"]] for mesh in gltf.get("meshes", [])]
        materials = []
        for entry in gltf.get("materials", []):
            pbr = entry.get("pbrMetallicRoughness", {})
            texture = pbr.get("baseColorTexture")
            image = gltf["textures"][texture["index"]].get("source", -1) if texture else -1
            materials.append(Material(
                name=entry.get("name", ""), base_color=tuple(pbr.get("baseColorFactor", (1, 1, 1, 1))),
                texture=image, tex_coord=texture.get("texCoord", 0) if texture else 0,
                alpha_mask=entry.get("alphaMode") == "MASK", alpha_cutoff=float(entry.get("alphaCutoff", 0.5)),
                alpha_blend=entry.get("alphaMode") == "BLEND",
                unlit="KHR_materials_unlit" in (entry.get("extensions") or {}),
            ))
        # Nur Grundfarb-Bilder lesen: Rauheit, Normal usw. nutzt der Renderer nicht (Platzhalter haelt die Indizes)
        used = {mat.texture for mat in materials}
        images = [reader.image_bytes(image) if index in used else (image.get("mimeType", ""), b"")
                  for index, image in enumerate(gltf.get("images", []))]
        skins = gltf.get("skins", [])
        if not skins and require_skin:
            raise Model3DLoadError("Das Modell hat kein Skelett (skin).")
        if skins:
            joints = list(skins[0]["joints"])
            inverse_bind = reader.accessor(skins[0]["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(np.float64)
        else:
            joints, inverse_bind = [], np.zeros((0, 4, 4))
        clips = {}
        for anim in gltf.get("animations", []):
            clip = _clip(reader, anim, len(nodes))
            clips[clip.name] = clip
    except Model3DLoadError:
        raise
    except (KeyError, IndexError, ValueError, TypeError, UnicodeDecodeError) as cause:
        raise Model3DLoadError("Die 3D-Modelldatei hat einen unerwarteten Aufbau.", cause=cause,
                               model_file=Path(path).name) from cause
    return GltfModel(nodes, roots, meshes, materials, images, joints, inverse_bind, clips)
