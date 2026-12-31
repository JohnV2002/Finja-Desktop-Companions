"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  render3d.props3d
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Props: starre Modelle (Essen, Trinken, Werkzeug), die Finja in der Hand haelt.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Props: starre Modelle (Essen, Trinken, Werkzeug), die Finja in der Hand haelt.

Ein Prop ist eine GLB-Datei ohne Rig. Jeder Knoten mit Mesh ist ein **Teil** (Name = Knotenname): Animationen
koennen Teile verschieben, drehen, ausblenden oder in die andere Hand geben (Sushi-Stueck, Geschenkdeckel).
Der Ursprung eines Teils ist sein Drehpunkt. Teile sind flach: Ein bewegtes Teil nimmt keine Kinder mit.

Alles, was jedes Modell betreffen kann, passiert hier beim Laden -- ein Modder braucht kein Werkzeug:
- Knoten-Transformationen werden je Teil als Ruhelage gemerkt (der Renderer zeichnet Meshes sonst am Ursprung).
- Materialfarben stehen im glTF linear; sie werden fuer die Anzeige nach sRGB umgerechnet.
- Bilder, die kein Material als Grundfarbe nutzt (Rauheit, Normal ...), werden gar nicht erst gelesen.

Griff ("grip" im Mod-Eintrag): wie das Prop in der Hand liegt.
    "fist"  aufrecht in der Faust (Flasche, Tasse, Apfel): Prop-Oben zeigt zum Daumen.
    "palm"  flach auf der offenen Handflaeche (Teller, Brett): Prop-Oben zeigt aus der Handflaeche.
Das Prop wird automatisch an die Handflaeche gelegt (Mitte bzw. Unterseite, je nach Groesse). Feinschliff:
{"style": "fist", "offset": [x, y, z] (m), "turn": [x, y, z] (Grad), "scale": 1.0}. "offset" verschiebt in den
Achsen der Handflaeche (x zum Handgelenk, y zum Daumen, z aus der Handflaeche heraus), "turn" dreht das Prop
um seine eigenen Achsen und seine Mitte.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from exceptions import Model3DLoadError
from render3d.gltf_model import load_glb

GRIP_STYLES = ("fist", "palm")
GRIP_KEYS = {"style", "offset", "turn", "scale"}
PALM_SKIN_M = 0.012       # Mitte des Hand-Bones bis zur Haut der Handflaeche
FIST_SHIFT_M = 0.022      # in der Faust sitzt das Prop weiter vorn als die Handflaechen-Mitte (zu den Fingern)
ICON_YAW, ICON_PITCH = math.radians(-35), math.radians(22)   # Shop-Bild: schraeg von vorn oben
ICON_MARGIN = 1.12


@dataclass
class Grip:
    style: str = "fist"
    offset: tuple = (0.0, 0.0, 0.0)
    turn: tuple = (0.0, 0.0, 0.0)
    scale: float = 1.0


@dataclass
class PropPart:
    name: str
    node: int                 # Knoten im Modell (Mesh = model.nodes[node].mesh)
    rest: np.ndarray          # 4x4: Teil -> Prop-Raum
    center: np.ndarray        # Mitte der Teil-Geometrie (Teil-Raum)
    half: np.ndarray          # halbe Ausdehnung (Teil-Raum)


@dataclass
class PropModel:
    model: object             # GltfModel (Materialfarben schon sRGB)
    parts: list
    low: np.ndarray           # Huelle des ganzen Props in Ruhelage (Prop-Raum)
    high: np.ndarray
    names: dict = field(default_factory=dict)   # Teilname -> Index in parts

    def part(self, name):
        index = self.names.get(name)
        return None if index is None else self.parts[index]


def parse_grip(data):
    """Mod-Wert -> Grip. ValueError mit lesbarem Grund."""
    if data is None:
        return Grip()
    if isinstance(data, str):
        data = {"style": data}
    if not isinstance(data, dict):
        raise ValueError("'grip' muss \"fist\", \"palm\" oder ein Objekt sein.")
    unknown = set(data) - GRIP_KEYS
    if unknown:
        raise ValueError(f"grip: unbekannte Felder {sorted(unknown)}")
    style = data.get("style", "fist")
    if style not in GRIP_STYLES:
        raise ValueError(f"grip.style: erlaubt sind {', '.join(GRIP_STYLES)}.")
    scale = data.get("scale", 1.0)
    if type(scale) not in (int, float) or not 0.05 <= scale <= 20:
        raise ValueError("grip.scale: Zahl von 0.05 bis 20 erwartet.")
    return Grip(style, _vec(data.get("offset", [0, 0, 0]), "grip.offset", 1.0),
                _vec(data.get("turn", [0, 0, 0]), "grip.turn", 360.0), float(scale))


def _vec(value, where, limit):
    if not isinstance(value, list) or len(value) != 3 or not all(
            type(v) in (int, float) and math.isfinite(v) and -limit <= v <= limit for v in value):
        raise ValueError(f"{where}: [x, y, z] mit Zahlen von {-limit:g} bis {limit:g} erwartet.")
    return tuple(float(v) for v in value)


def _srgb(c):
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def quat_matrix(q):
    x, y, z, w = q
    return np.array(((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
                     (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
                     (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y))))


def euler_matrix(degrees):
    """Drehung aus Grad um x, dann y, dann z (wie 'turn' in den Animationen)."""
    ax, ay, az = (math.radians(d) for d in degrees)
    cx, sx, cy, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    rx = np.array(((1, 0, 0), (0, cx, -sx), (0, sx, cx)))
    ry = np.array(((cy, 0, sy), (0, 1, 0), (-sy, 0, cy)))
    rz = np.array(((cz, -sz, 0), (sz, cz, 0), (0, 0, 1)))
    return rz @ ry @ rx


def affine(rotation=None, translation=(0.0, 0.0, 0.0), scale=1.0):
    m = np.eye(4)
    if rotation is not None:
        m[:3, :3] = rotation
    m[:3, :3] = m[:3, :3] * scale
    m[:3, 3] = translation
    return m


def load_prop(path):
    """GLB -> PropModel. Wirft Model3DLoadError."""
    model = load_glb(path, require_skin=False)
    for mat in model.materials:
        r, g, b, a = mat.base_color
        mat.base_color = (_srgb(r), _srgb(g), _srgb(b), a)
    local = []
    for node in model.nodes:
        m = affine(quat_matrix(node.rotation) * node.scale, node.translation)
        local.append(m)
    worlds = {}

    def world(index):
        if index not in worlds:
            parent = model.nodes[index].parent
            worlds[index] = local[index] if parent < 0 else world(parent) @ local[index]
        return worlds[index]

    parts, names, corners = [], {}, []
    for index, node in enumerate(model.nodes):
        if node.mesh < 0:
            continue
        points = np.concatenate([p.positions for p in model.meshes[node.mesh]])
        if not len(points):
            continue
        low, high = points.min(axis=0), points.max(axis=0)
        rest = world(index)
        name = node.name or f"part_{len(parts)}"
        names.setdefault(name, len(parts))
        parts.append(PropPart(name, index, rest, (low + high) / 2, (high - low) / 2))
        corners.append(points @ rest[:3, :3].T + rest[:3, 3])
    if not parts:
        raise Model3DLoadError("Das Prop enthaelt keine Meshes.")
    allpts = np.concatenate(corners)
    return PropModel(model, parts, allpts.min(axis=0), allpts.max(axis=0), names)


def hold_matrix(prop, grip):
    """4x4: Prop-Raum -> Handflaechen-Raum (Ursprung Mitte der Handflaeche, x Handgelenk, y Daumen, z heraus)."""
    low, high = prop.low * grip.scale, prop.high * grip.scale
    centre, half = (low + high) / 2, (high - low) / 2
    turn = euler_matrix(grip.turn)
    if grip.style == "palm":
        style = np.array(((0, 0, 1), (1, 0, 0), (0, 1, 0)), float)   # Prop x->y, y->z (oben = aus der Hand), z->x
        anchor = np.array((centre[0], low[1], centre[2]))            # Unterseite liegt auf
        seat = np.array((0.0, 0.0, PALM_SKIN_M))
    else:
        style = np.eye(3)
        anchor = centre
        seat = np.array((-FIST_SHIFT_M, 0.0, PALM_SKIN_M + half[2]))
    rot = style @ turn
    return affine(translation=seat + np.array(grip.offset)) @ affine(rot) @ affine(scale=grip.scale) \
        @ affine(translation=-anchor / grip.scale)


def part_in_hand_matrix(part, scale=1.0):
    """4x4: Teil-Raum -> Handflaechen-Raum, wenn ein einzelnes Teil in der (anderen) Faust liegt.
    scale = Groesse aus dem Griff des Props (das Teil bleibt so gross wie am Prop)."""
    seat = np.array((-FIST_SHIFT_M, 0.0, PALM_SKIN_M + part.half[2] * scale))
    return affine(translation=seat) @ affine(scale=scale) @ affine(translation=-part.center)


def icon_view(prop):
    """(Modellmatrix, view_box) fuer ein Shop-Bild: schraeg von vorn oben, Prop fuellt das Bild."""
    cy, sy, cp, sp = math.cos(ICON_YAW), math.sin(ICON_YAW), math.cos(ICON_PITCH), math.sin(ICON_PITCH)
    rot = np.array(((1, 0, 0), (0, cp, -sp), (0, sp, cp))) @ np.array(((cy, 0, sy), (0, 1, 0), (-sy, 0, cy)))
    pts = []
    for part in prop.parts:
        corners = np.array([[sx, sy_, sz] for sx in (-1, 1) for sy_ in (-1, 1) for sz in (-1, 1)]) * part.half \
            + part.center
        pts.append(corners @ part.rest[:3, :3].T + part.rest[:3, 3])
    pts = np.concatenate(pts) @ rot.T
    low, high = pts.min(axis=0), pts.max(axis=0)
    mid = (low + high) / 2
    half = max(high[0] - low[0], high[1] - low[1]) / 2 * ICON_MARGIN
    return affine(rot), (mid[0] - half, mid[0] + half, mid[1] - half, mid[1] + half)
