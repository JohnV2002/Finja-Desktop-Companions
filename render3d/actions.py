"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  render3d.actions
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.9.0
  Description: Animationen aus Mods: Phasen A (Anfang), B (Schleife), C (Ende) -- wie im OG-VPet.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Animationen aus Mods: Phasen A (Anfang), B (Schleife), C (Ende) -- wie im OG-VPet.

Eine Phase ist entweder ein Clip aus dem GLB ({"clip": "Walking", "speed": 1, "loop": true}) oder eine
Folge von Schluesselposen. Eine Pose beschreibt nur, was sich aendert -- Werte zwischen den Keys werden
weich (Catmull-Rom) interpoliert, jeder Kanal fuer sich:

    {"t": 0.4,                          Zeit in s
     "hips": [0, -0.45, 0.1],           Huefte verschieben (m, Modellraum: x links, y oben, z vorn)
     "body": [80, 0, 0],                ganzen Koerper um die Huefte drehen (Grad um x/y/z; x+ = nach vorn kippen)
     "turn": {"Spine01": [10, 0, 0]},   Knochen drehen (Grad um die Koerperachsen)
     "aim":  {"*Arm": [0.2, 1, 0.3]},   Knochen (Laengsachse) in eine Richtung zeigen lassen (Koerperraum)
     "fingers": 0.4}                    Fingerbeugung 0..1 (oder [links, rechts])

Gebaut wird fuer Blickrichtung rechts (direction +1); schaut sie nach links, spiegelt mirror() die Pose
(links <-> rechts), damit z. B. ein Seitwaerts-Lehnen immer zur gleichen Seite ihres Blicks geht. GLB-Clips
werden nicht gespiegelt.

Props in der Hand: "hold": {"right": "$item"} (Animations-Feld) legt ein Prop in eine Hand -- eine Prop-id
oder "$item" (das, was die App mitgibt, z. B. das gekaufte Essen). Keys steuern es mit "props":

    "props": {"right": {"show": 1,                 sichtbar 1 / weg 0 (springt, wird nicht ueberblendet)
                        "move": [0, 0.02, 0],      ganzes Prop verschieben (m, Handflaechen-Achsen)
                        "turn": [0, 0, 40],        ganzes Prop drehen (Grad, um seine Mitte)
                        "parts": {"piece_1": {"show": 0, "move": [...], "turn": [...],
                                              "hand": "left"}}}}   Teil in die andere Hand ("prop" = zurueck)

Prop-Werte werden nicht gespiegelt: "right" ist immer die Hand auf ihrer Blickseite, auch nach links.

"*Arm" heisst beide Seiten: LeftArm wie angegeben, RightArm gespiegelt. Der Koerperraum ist der Modellraum
nach "body" -- "aim": [0, 1, 0] zeigt also immer zum Kopf, egal wie sie gerade liegt. Knochen, die ein
Modell nicht hat, werden uebersprungen. parse() prueft eine Animation aus JSON (ValueError mit Grund).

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
import re
from dataclasses import dataclass, field

import numpy as np

PHASES = ("A", "B", "C")
MAX_KEYS = 64
MAX_SECONDS = 30.0
BONE_RE = re.compile(r"^\*?[A-Za-z0-9_.:-]{1,64}$")
ANIMATION_KEYS = {"id", "name", "facing", "look", "droop", "hold", "phases"}
PHASE_KEYS = {"duration", "loop", "keys", "clip", "speed"}
POSE_KEYS = {"t", "hips", "body", "turn", "aim", "fingers", "props"}
HANDS = ("left", "right")
ITEM = "$item"
PROP_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
PROP_SLOT_KEYS = {"show", "move", "turn", "parts"}
PROP_PART_KEYS = {"show", "move", "turn", "hand"}
PART_HANDS = ("prop", "left", "right")        # Kodierung als Zahl 0/1/2 (Stufen-Kanal)
STEP_FIELDS = ("show", "hand")


@dataclass
class Track:
    times: np.ndarray
    values: np.ndarray            # (n, dim)


@dataclass
class Phase:
    duration: float
    loop: bool
    clip: str | None = None
    speed: float = 1.0
    tracks: dict = field(default_factory=dict)   # ("hips",) / ("body",) / ("turn", bone) / ("aim", bone) / ("fingers",)
    prop_tracks: dict = field(default_factory=dict)   # (Hand, Teil oder "", Feld) -> Track


@dataclass
class Animation:
    id: str
    name: str
    facing: float | None          # Blickrichtung (rad, wie FACING); None = wie der aktuelle Modus
    look: float                   # wie stark der Kopf dabei noch der Maus folgt (0..1)
    phases: dict
    droop: float = 0.0            # Schweife zusaetzlich nach unten haengen lassen (0..1), z. B. beim Haengen
    hold: dict = field(default_factory=dict)   # Hand ("left"/"right") -> Prop-id oder "$item"


def parse(data):
    """JSON-Eintrag -> Animation. ValueError mit lesbarem Grund, wenn etwas nicht stimmt."""
    if not isinstance(data, dict):
        raise ValueError("Animation muss ein JSON-Objekt sein.")
    unknown = set(data) - ANIMATION_KEYS - {"mod"}
    if unknown:
        raise ValueError(f"unbekannte Felder {sorted(unknown)}")
    phases_in = data.get("phases")
    if not isinstance(phases_in, dict) or not phases_in or set(phases_in) - set(PHASES):
        raise ValueError("'phases' braucht A, B und/oder C.")
    facing = data.get("facing")
    if facing is not None:
        facing = math.radians(_number(facing, "facing", -360, 360))
    look = _number(data.get("look", 0.3), "look", 0, 1)
    droop = _number(data.get("droop", 0.0), "droop", 0, 1)
    hold = data.get("hold", {})
    if not isinstance(hold, dict) or set(hold) - set(HANDS) or not all(
            isinstance(v, str) and (v == ITEM or PROP_ID_RE.match(v)) for v in hold.values()):
        raise ValueError("'hold' erwartet {\"left\"/\"right\": Prop-id oder \"$item\"}.")
    phases = {name: _phase(spec, name, tuple(hold)) for name, spec in phases_in.items()}
    return Animation(str(data.get("id", "")), str(data.get("name", data.get("id", ""))), facing, look, phases,
                     droop, dict(hold))


def _phase(spec, name, held=()):
    where = f"phases.{name}"
    if not isinstance(spec, dict):
        raise ValueError(f"{where} muss ein Objekt sein.")
    unknown = set(spec) - PHASE_KEYS
    if unknown:
        raise ValueError(f"{where}: unbekannte Felder {sorted(unknown)}")
    loop = spec.get("loop", name == "B")
    if not isinstance(loop, bool):
        raise ValueError(f"{where}.loop muss true/false sein.")
    if "clip" in spec:
        if "keys" in spec:
            raise ValueError(f"{where}: entweder 'clip' oder 'keys'.")
        clip = spec["clip"]
        if not isinstance(clip, str) or not 0 < len(clip) <= 64:
            raise ValueError(f"{where}.clip muss der Name eines Clips im Modell sein.")
        speed = _number(spec.get("speed", 1.0), f"{where}.speed", 0.05, 20)
        duration = spec.get("duration")
        duration = None if duration is None else _number(duration, f"{where}.duration", 0.05, MAX_SECONDS)
        return Phase(duration or 0.0, loop, clip, speed)
    keys = spec.get("keys")
    if not isinstance(keys, list) or not 1 <= len(keys) <= MAX_KEYS:
        raise ValueError(f"{where}.keys: 1 bis {MAX_KEYS} Posen erwartet.")
    raw = {}
    prop_raw = {}
    last_t = -1.0
    for k, key in enumerate(keys):
        at = f"{where}.keys[{k}]"
        if not isinstance(key, dict):
            raise ValueError(f"{at} muss ein Objekt sein.")
        unknown = set(key) - POSE_KEYS
        if unknown:
            raise ValueError(f"{at}: unbekannte Felder {sorted(unknown)}")
        t = _number(key.get("t", 0.0 if k == 0 else None), f"{at}.t", 0, MAX_SECONDS)
        if t <= last_t:
            raise ValueError(f"{at}.t muss groesser sein als beim Key davor.")
        last_t = t
        if "hips" in key:
            raw.setdefault(("hips",), []).append((t, _vector(key["hips"], f"{at}.hips", 2.0)))
        if "body" in key:
            raw.setdefault(("body",), []).append((t, _vector(key["body"], f"{at}.body", 1080.0)))
        if "fingers" in key:
            value = key["fingers"]
            pair = value if isinstance(value, list) else [value, value]
            if len(pair) != 2:
                raise ValueError(f"{at}.fingers: Zahl oder [links, rechts].")
            raw.setdefault(("fingers",), []).append(
                (t, [_number(v, f"{at}.fingers", 0, 1) for v in pair]))
        for kind, limit in (("turn", 1080.0), ("aim", 10.0)):
            bones = key.get(kind, {})
            if not isinstance(bones, dict):
                raise ValueError(f"{at}.{kind} muss ein Objekt {{Knochen: [x, y, z]}} sein.")
            for bone, value in bones.items():
                if not isinstance(bone, str) or not BONE_RE.match(bone):
                    raise ValueError(f"{at}.{kind}: ungueltiger Knochenname '{bone}'.")
                vec = _vector(value, f"{at}.{kind}.{bone}", limit)
                if kind == "aim" and not any(vec):
                    raise ValueError(f"{at}.aim.{bone}: Richtung darf nicht [0, 0, 0] sein.")
                for name, v in _sides(bone, vec, kind):
                    raw.setdefault((kind, name), []).append((t, v))
        if "props" in key:
            _prop_key(key["props"], f"{at}.props", t, held, prop_raw)
    duration = spec.get("duration", last_t)
    duration = _number(duration, f"{where}.duration", 0.0 if not loop else 0.05, MAX_SECONDS)
    if duration < last_t:
        raise ValueError(f"{where}.duration ist kuerzer als der letzte Key.")
    tracks = {ch: Track(np.array([t for t, _ in items]), np.array([v for _, v in items], np.float64))
              for ch, items in raw.items()}
    prop_tracks = {ch: Track(np.array([t for t, _ in items]), np.array([v for _, v in items], np.float64))
                   for ch, items in prop_raw.items()}
    return Phase(duration, loop, None, 1.0, tracks, prop_tracks)


def _prop_key(value, where, t, held, out):
    if not isinstance(value, dict):
        raise ValueError(f"{where} muss ein Objekt {{Hand: {{...}}}} sein.")
    for hand, slot in value.items():
        if hand not in held:
            raise ValueError(f"{where}.{hand}: diese Hand haelt nichts (erst 'hold' setzen).")
        if not isinstance(slot, dict) or set(slot) - PROP_SLOT_KEYS:
            raise ValueError(f"{where}.{hand}: erlaubt sind {sorted(PROP_SLOT_KEYS)}.")
        _prop_fields(slot, f"{where}.{hand}", t, hand, "", out)
        parts = slot.get("parts", {})
        if not isinstance(parts, dict):
            raise ValueError(f"{where}.{hand}.parts muss ein Objekt {{Teil: {{...}}}} sein.")
        for part, fields in parts.items():
            if not isinstance(part, str) or not BONE_RE.match(part) or part.startswith("*"):
                raise ValueError(f"{where}.{hand}.parts: ungueltiger Teilname '{part}'.")
            if not isinstance(fields, dict) or set(fields) - PROP_PART_KEYS:
                raise ValueError(f"{where}.{hand}.parts.{part}: erlaubt sind {sorted(PROP_PART_KEYS)}.")
            _prop_fields(fields, f"{where}.{hand}.parts.{part}", t, hand, part, out)


def _prop_fields(fields, where, t, hand, part, out):
    if "show" in fields:
        if fields["show"] not in (0, 1) or isinstance(fields["show"], bool):
            raise ValueError(f"{where}.show: 0 oder 1 erwartet.")
        out.setdefault((hand, part, "show"), []).append((t, [float(fields["show"])]))
    if "hand" in fields:
        if fields["hand"] not in PART_HANDS:
            raise ValueError(f"{where}.hand: erlaubt sind {', '.join(PART_HANDS)}.")
        out.setdefault((hand, part, "hand"), []).append((t, [float(PART_HANDS.index(fields["hand"]))]))
    if "move" in fields:
        out.setdefault((hand, part, "move"), []).append((t, _vector(fields["move"], f"{where}.move", 2.0)))
    if "turn" in fields:
        out.setdefault((hand, part, "turn"), []).append((t, _vector(fields["turn"], f"{where}.turn", 1080.0)))


def _sides(bone, vec, kind):
    if not bone.startswith("*"):
        return [(bone, vec)]
    base = bone[1:]
    mirrored = (-vec[0], vec[1], vec[2]) if kind == "aim" else (vec[0], -vec[1], -vec[2])
    return [("Left" + base, vec), ("Right" + base, list(mirrored))]


def _number(value, where, low, high):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{where}: Zahl von {low:g} bis {high:g} erwartet.")
    return float(value)


def _vector(value, where, limit):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError(f"{where}: [x, y, z] erwartet.")
    return [_number(v, where, -limit, limit) for v in value]


# -- Auswerten -------------------------------------------------------------------------------------

_SIDE_SWAPS = (("Left", "Right"), (".L.", ".R."), ("_L_", "_R_"))


def mirror_name(bone):
    """Knochen der Gegenseite: LeftArm <-> RightArm, Schwanz.L.Oben.01 <-> Schwanz.R.Oben.01."""
    for a, b in _SIDE_SWAPS:
        if a in bone:
            return bone.replace(a, b, 1)
        if b in bone:
            return bone.replace(b, a, 1)
    for a, b in ((".L", ".R"), ("_L", "_R")):
        if bone.endswith(a):
            return bone[:-len(a)] + b
        if bone.endswith(b):
            return bone[:-len(b)] + a
    return bone


def mirror(params):
    """Abgetastete Kanalwerte an der Koerpermitte (x = 0) spiegeln."""
    out = {}
    for channel, value in params.items():
        kind = channel[0]
        v = np.asarray(value, np.float64)
        if kind == "hips" or kind == "aim":
            v = v * (-1.0, 1.0, 1.0)
        elif kind in ("body", "turn"):
            v = v * (1.0, -1.0, -1.0)
        elif kind == "fingers":
            v = v[::-1]
        out[(kind, mirror_name(channel[1])) if len(channel) > 1 else channel] = v
    return out


def sample(track, t, duration, loop):
    """Wert eines Kanals zur Zeit t (Catmull-Rom; Schleifen laufen vom letzten Key weich zum ersten)."""
    times, values = track.times, track.values
    n = len(times)
    if n == 1:
        return values[0]
    if loop:
        t = t % duration if duration > 0 else 0.0
        if t < times[0] or t >= times[-1]:
            gap = duration - times[-1] + times[0]
            u = ((t - times[-1]) % duration) / gap if gap > 1e-6 else 0.0
            return _hermite(values[-2], values[-1], values[0], values[1 % n], u)
    elif t <= times[0]:
        return values[0]
    elif t >= times[-1]:
        return values[-1]
    j = int(np.searchsorted(times, t, side="right")) - 1
    j = min(max(j, 0), n - 2)
    u = (t - times[j]) / (times[j + 1] - times[j])
    before = values[j - 1] if j > 0 else (values[-1] if loop else values[j])
    after = values[j + 2] if j + 2 < n else (values[0] if loop else values[j + 1])
    return _hermite(before, values[j], values[j + 1], after, u)


def sample_props(phase, t, duration):
    """{(Hand, Teil, Feld): Wert} zur Zeit t. show/hand springen (letzter Key davor; vor dem ersten Key fehlt
    der Wert = Normalwert), move/turn sind weich."""
    out = {}
    for channel, track in phase.prop_tracks.items():
        if channel[2] in STEP_FIELDS:
            times = track.times
            tt = t % duration if phase.loop and duration > 0 else t
            j = int(np.searchsorted(times, tt, side="right")) - 1
            if j < 0 and not phase.loop:
                continue            # vor dem ersten Key gilt noch der Normalwert (sichtbar, in der Hand)
            out[channel] = track.values[j]          # Schleife: vor dem ersten Key gilt der letzte
        else:
            out[channel] = sample(track, t, duration, phase.loop)
    return out


def _hermite(p0, p1, p2, p3, u):
    u2, u3 = u * u, u * u * u
    return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2 + (-p0 + 3 * p1 - 3 * p2 + p3) * u3)
