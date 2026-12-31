"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  render3d.finja3d
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Finja in Echtzeit-3D: uebersetzt VPet-Zustaende in Pose, Federn, Blick und ein fertiges Bild.

  New in v0.10.0:
    - Props einer Animation koennen auf dem Boden stehen ("stage"), nicht nur in der Hand liegen.
    - Animationen koennen die Augen schliessen ("lids") und den Mund oeffnen ("mouth").
    - Animationen koennen Finja kleiner machen ("size"): Tuer beim Start, Karton beim Beenden.
    - Animationen koennen den Mund spitzen ("pucker"), z. B. zum Pusten.
    - Seitenblick: Animationen drehen mit "eyes" die Augen.
    - Zwinkern ("lids" je Auge) und mit dem Zeigefinger zeigen ("point").
    - Rock beim Sitzen: Shape Keys ThighUp<Winkel>_L/_R legen ihn auf die Oberschenkel (thigh_keys.py).
    - Wange kneifen: Die Wange haengt am Mauszeiger, dehnt sich und flitscht zurueck (cheeks.py).
    - Geschlossene Augen behalten ihre Wimpern (lid_closed, je Figur).
    - Weiche Uebergaenge zwischen den Teilen einer Animation, keine zuckenden Arme mehr (smooth_pose.py).
    - Behoben: Eine laufende Idle-Geste verdrehte waehrend einer Animation die Haende.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Finja in Echtzeit-3D: uebersetzt VPet-Zustaende in Pose, Federn, Blick und ein fertiges Bild.

Der VPet ruft pro Takt frame(...) auf und setzt das gelieferte QImage in sein QLabel.
Modi: "idle", "walk", "fall", "sleep", "climb". Blickrichtung kommt ueber direction (-1/+1).

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import logging
import math
import random

import numpy as np

from exceptions import Model3DLoadError, Render3DError, report_error
from render3d.gl_renderer import GlRenderer
from render3d.gltf_model import load_glb
from render3d import actions, cheeks, props3d, smooth_pose, thigh_keys
from render3d.pose import (EYE_DOWN_MAX, EYE_UP_MAX, EYE_YAW_MAX, Pose, mat3_to_quat, nlerp, quat_axis_angle,
                           quat_between, quat_mul, quat_to_mat3)

VIEW_HEIGHT_M = 1.46      # sichtbare Bildhoehe in Metern (Modell ist 1,40 m inkl. Ohren)
FEET_MARGIN = 0.015       # Anteil der Bildhoehe unter den Fuessen
TILT = 0.07               # leichte Aufsicht (Bogenmass)
SPAWN_MIN_SCALE = 0.02    # kleiner wird Finja nicht gezeichnet (Spawn aus dem Ball: Groesse waechst von 0)
LOOK_DEPTH_M = 0.8        # angenommener Abstand des Mauszeigers vor Finja
FACING = {"idle": 0.22, "walk": 1.2, "fall": 0.9, "sleep": 0.15, "climb": math.pi / 2}
LOOK_WEIGHT = {"idle": 1.0, "walk": 0.55, "fall": 0.3, "sleep": 0.0, "climb": 0.2}
WALK_RATE_RANGE = (0.35, 1.3)  # Wiedergabetempo des Lauf-Clips (1 = Originaltempo)
RUN_BLEND_RATE = 4.0           # wie schnell zwischen Gehen und Rennen ueberblendet wird (1/s)
RUN_FACTOR_RANGE = (1.3, 3.0)  # Renn- / Gehtempo, falls der Clip etwas Unplausibles misst
CURSOR_IDLE_S = 5.0       # danach schaut sie sich selbst um
ARM_SPREAD = 0.24         # Abstand der Arme vom Koerper im Stand (x-Anteil der Armrichtung)
ARM_SPREAD_WALK = 0.20
ARM_SWING = 0.42          # Armschwung beim Gehen (z-Anteil bei voll vorgesetztem Gegenbein)
ARM_SWING_STRIDE_M = 0.26 # halbe Schrittlaenge des Lauf-Clips

EYE_LAYERS = ("Finja_Gesicht", "Finja_Augenweiss", "Finja_Iris")  # Oeffnung -> Weiss -> Iris

# Blinzeln ueber Shape Keys im Modell: Blink_L/Blink_R (je ein Auge, Finjas links/rechts) oder nur
# Blink (beide). Ein Modell ohne diese Keys blinzelt nicht -- mehr braucht ein Mod-Modell dafuer nicht.
BLINK_KEYS = ("Blink_L", "Blink_R")
BLINK_BOTH_KEY = "Blink"
# Blinzeln: zu, kurz halten, etwas langsamer wieder auf. Manchmal zweimal hintereinander,
# oft auch bei einem neuen Blickziel (wie bei echten Augen).
BLINK_GAP_S = (2.2, 6.0)
BLINK_CLOSE_S, BLINK_HOLD_S, BLINK_OPEN_S = 0.07, 0.035, 0.13
DOUBLE_BLINK_CHANCE = 0.18
DOUBLE_BLINK_GAP_S = (0.08, 0.16)
GLANCE_BLINK_CHANCE = 0.35
LID_DROOP = 0.25          # Oberlid folgt dem Blick nach unten (Anteil am Schluss bei vollem Blick nach unten)
LID_SHARE_YIELD = 0.3      # Ausdrucks-Keys, die Lider so weit mitbewegen (Sleepy), weichen beim Augenschliessen
LID_DROOP_PITCH = 0.3     # Augen-Neigung (rad, relativ zum Kopf), ab der der volle Droop erreicht ist
# Mund (Lippensync) ueber Shape Keys A/I/U/E/O; Gewichte kommen pro Bild von aussen (frame(mouth=...)).
# Fehlende Keys werden einfach weggelassen.
MOUTH_KEYS = ("A", "I", "U", "E", "O")
MOUTH_RATE = 28.0         # Glaettung im Renderer (1/s), faengt ruckelige Bildraten ab
# Freude (^^-Augen + Laecheln) ueber den Shape Key Joy. Joy schliesst die Augen selbst, darum wird das
# Blinzeln waehrenddessen ausgeblendet.
JOY_KEY = "Joy"
# Welche Ausdrucks-Keys die Lider schon selbst schliessen (Joy, Sleepy ...) oder den Mund oeffnen (Surprised ...),
# liest Finja3D aus dem Modell (_key_shares). Blinzeln fuellt dann nur den Rest bis "zu" (sonst schiebt sich das
# Lid doppelt bis auf die Wange), und mund-oeffnende Ausdruecke treten zurueck, solange sie spricht.
MOUTH_OPEN_SHARE = 0.3    # ab diesem Anteil der A-Oeffnung gilt ein Key als mund-oeffnend
TALK_THRESHOLD = 0.05     # Summe der Mundgewichte, ab der sie "spricht"
TALK_ON_RATE, TALK_OFF_RATE = 10.0, 1.5   # schnell weg beim ersten Laut, langsam zurueck nach dem Satz

# Stimmungen: Haltung (Knochen) + Lider + Gesichts-Keys aus dem Modell. Fehlende Keys (z. B. ein Mod-Modell ohne
# "Sleepy") fallen einfach weg -- die Haltung und der Lidschluss zeigen die Stimmung trotzdem.
#   head  Kopfneigung (rad, + = hoch)       ears  Ohren (+ = haengen, - = aufgestellt)
#   tail  Schwanz-Ausschlag (Faktor)        tail_speed  Schwanz-Tempo (Faktor)
#   lids  Grund-Lidschluss gesamt (0..1)    face  {Shape Key: Gewicht}
#         (schliesst ein face-Key die Lider schon teilweise, z. B. Sleepy, ergaenzen Blink-Keys nur den Rest)
#   gestures  erlaubte Idle-Gesten (None = alle)
EXPRESSIONS = {
    "normal": dict(head=0.0, ears=0.0, tail=1.0, tail_speed=1.0, lids=0.0, face={}, gestures=None),
    "happy": dict(head=0.04, ears=-0.12, tail=1.5, tail_speed=1.35, lids=0.0, face={"Happy": 0.5}, gestures=None),
    "bored": dict(head=-0.10, ears=0.25, tail=0.55, tail_speed=0.7, lids=0.3, face={"Sleepy": 0.3, "Worried": 0.3},
                  gestures=("kopf_schief", "haende_hinten")),
    "sad": dict(head=-0.20, ears=0.55, tail=0.35, tail_speed=0.6, lids=0.2, face={"Sad": 0.8, "Worried": 0.6},
                gestures=("haende_vorn",)),
    "tired": dict(head=-0.12, ears=0.35, tail=0.5, tail_speed=0.6, lids=0.5, face={"Sleepy": 0.65}, gestures=()),
    "ill": dict(head=-0.22, ears=0.6, tail=0.3, tail_speed=0.5, lids=0.35,
                face={"Sad": 0.5, "Sleepy": 0.4, "Worried": 0.4}, gestures=()),
    "joy": dict(head=0.08, ears=-0.15, tail=2.2, tail_speed=1.9, lids=0.0, face={JOY_KEY: 1.0, "Excited": 0.4},
                gestures=None),
    "surprised": dict(head=0.06, ears=-0.25, tail=1.4, tail_speed=1.6, lids=0.0, face={"Surprised": 0.9}, gestures=()),
    "pinched": dict(head=0.0, ears=0.45, tail=1.8, tail_speed=2.6, lids=0.0, face={"Worried": 1.0, "Sad": 0.5, "Scared": 0.6},
                    gestures=()),
    "pout": dict(head=-0.05, ears=0.3, tail=0.7, tail_speed=1.4, lids=0.15, face={"Angry": 0.8}, gestures=()),
}
FALL_FACE = {"Surprised": 0.8}   # beim Fallen (und wenn sie hochgehoben wird) -- nach Fall-Gewicht
EXPRESSION_RATE = 2.5     # wie schnell die Haltung zur neuen Stimmung gleitet (1/s)
REACTION_RATE = 9.0       # kurze Reaktionen (Strahlen beim Streicheln) kommen schneller
EAR_DROOP_MAX = 0.9       # rad bei ears = 1

# Idle-Gesten: (Name, Dauer-Bereich in s). Pausen dazwischen: GESTURE_GAP_S.
GESTURES = (("haende_vorn", (3.0, 5.5)), ("haende_hinten", (3.0, 5.5)), ("kopf_schief", (1.8, 3.0)),
            ("wedeln", (1.6, 2.6)))
GESTURE_GAP_S = (3.5, 8.0)
GESTURE_FADE_S = 0.55
# Armziele (Richtungen im Modellraum, x mal Seite) fuer die Hand-Gesten: Oberarm, Unterarm, Hand.
GESTURE_ARMS = {
    "haende_hinten": ((0.14, -1.0, -0.38), (-0.70, -0.75, -0.62), (-0.95, -0.55, -0.25)),
}
# "haende_vorn": Haende vor dem Bauch gefaltet, Finger verschraenkt (_clasp_hands, Arm-IK). Alles im
# Modellraum relativ zur Huefte; x zeigt nach links (Finjas Sicht), z nach vorn.
CLASP_CENTRE = (0.0, -0.005, 0.175)     # Mitte zwischen den Handgelenken, relativ zum Hips-Knoten (m)
CLASP_GAP_M = 0.060                     # Abstand der Handgelenke (Aermel beruehren sich nicht)
CLASP_SHIFT_M = 0.0045                  # eine Hand eine halbe Fingerbreite hoeher: Finger greifen ineinander
CLASP_HAND_DIR = (-0.22, -0.78, 0.58)   # Handgelenk -> Knoechel (vorn-unten, x mal Seite: zur Mitte)
CLASP_ELBOW_POLE = (1.0, -0.2, -0.55)   # Ellbogen zeigen nach aussen-hinten (x mal Seite)
CLASP_CURL = 0.72                       # Fingerbeugung: Finger liegen auf dem Handruecken der anderen Hand
# Modelle ohne Finger-Bones: haende_vorn nur als Armgeste (Handgelenke ueberkreuzt, wie vor v12).
CLASP_FALLBACK_ARMS = ((0.12, -1.0, 0.22), (-0.62, -0.72, 0.50), (-0.55, -0.85, 0.10))

_X, _Y, _Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
# Finger: lockere Ruhebeugung je Modus (0 gestreckt .. 1 Faust). Fallen: Finger gespreizt/gestreckt.
FINGER_REST = {"idle": 0.22, "walk": 0.28, "fall": 0.04, "sleep": 0.38, "climb": 0.55}
# Humpeln (krank/schlechter Zustand): das rechte Bein tut weh.
LIMP_RATE = 1.2         # wie schnell das Humpeln ein-/ausblendet (1/s)
LIMP_HURRY = 0.55       # Lauf-Clip so viel schneller, solange das kranke Bein traegt (Takt-Warp)
LIMP_DIP_M = 0.035      # so tief sackt die Huefte dabei ab
LIMP_LEAN = 0.13        # Seitneigung zum kranken Bein (rad)
LIMP_STIFF = 0.30       # Knie beugt beim Durchschwingen so viel weniger (rad)
LIMP_HUNCH = 0.20       # Oberkoerper nach vorn gebeugt (rad), Kopf etwas mit
FINGER_RATE = 6.0      # wie schnell die Finger ihrem Ziel folgen (1/s)
# Wange kneifen: bis PINCH_MAX_M folgt die Wange dem Zeiger (weich begrenzt), der Kopf gibt ein Stueck nach.
PINCH_REACH_M = 0.040   # so nah an der Wangenmitte zaehlt ein Griff als "Wange"
PINCH_MAX_M = 0.060
PINCH_FREE = 0.55       # bis zu diesem Anteil davon folgt sie genau, danach wird sie immer zaeher
PINCH_RATE = 30.0       # wie schnell die Wange dem Zeiger folgt (1/s)
PINCH_PUFF = 0.25       # seitlich gezogen steht sie etwas vom Gesicht ab, statt hineinzurutschen
PINCH_SNAP = (34.0, 0.2)   # Zurueckflitschen: Eigenfrequenz (rad/s), Daempfung
PINCH_LEAN = 0.30       # Neigung von Kopf und Oberkoerper zum Zug hin (rad, zusammen)
PINCH_LEAN_RATE = 9.0
SIZE_RATE = 8.0         # zurueck zur normalen Groesse, wenn eine Animation mit "size" abgebrochen wird (1/s)
ACTION_RATE = 10.0     # Ein-/Ausblenden einer Mod-Animation dauert etwa 1/ACTION_RATE (play/finish/stop), 1/s
ACTION_EASE = 16.0     # dasselbe als Feder: laeuft sanft an, ist nach 0,4 s fertig

_MODE_TARGETS = {
    #         walk  armsdown fall sleep climb
    "idle":  (0.0, 1.0, 0.0, 0.0, 0.0),
    "walk":  (1.0, 0.0, 0.0, 0.0, 0.0),
    "fall":  (0.0, 0.0, 1.0, 0.0, 0.0),
    "sleep": (0.0, 1.0, 0.0, 1.0, 0.0),
    "climb": (1.0, 0.0, 0.0, 0.0, 1.0),
}
# Handflaeche je Hand (Hand, Mittelfinger-, Zeigefinger-, Kleinfinger-Grundglied): daraus der Griff-Rahmen
PROP_BONES = {"left": ("LeftHand", "Middle.L.01", "Index.L.01", "Little.L.01"),
              "right": ("RightHand", "Middle.R.01", "Index.R.01", "Little.R.01")}
PROP_MIN_SCALE = 0.01     # kleinere Props werden nicht gezeichnet
PROP_MIN_WEIGHT = 0.3     # Props erst zeigen, wenn die Animation so weit eingeblendet ist

_TAILS = [f"Schwanz.{side}.{row}.0{k}" for side in "LR" for row in ("Oben", "Unten") for k in (1, 2, 3)]
# Schweife und Schwerkraft: im Stehen bleibt alles wie modelliert (aufgefaechert). Kippt das Becken (Krabbeln,
# Liegen, Vorbeugen), zieht es die Schweif-Wurzeln nach unten, statt dass sie stur mit dem Becken nach oben
# zeigen. Animationen mit "droop" (Decke, Hochheben) lassen sie auch aufrecht haengen. Schwingen bleibt.
TAIL_GRAVITY = 1.3         # Zug nach unten bei ganz gekipptem Becken (relativ zur Schweif-Richtung, 1 = 45 Grad)
TAIL_DROOP = 2.0           # Zug nach unten bei droop 1
TAIL_DROOP_BEND = 0.4      # so stark biegen sich die Spitzen bei droop 1 bzw. ganz gekipptem Becken (halb) nach
TAIL_DROOP_RATE = 3.0      # Ein-/Ausblenden von droop (1/s)
_DOWN = np.array((0.0, -1.0, 0.0))


def _approach(current, target, rate, dt):
    return current + (target - current) * (1.0 - math.exp(-rate * dt))


def _spring(current, velocity, target, omega, dt):
    """Kritisch gedaempfte Feder (exakt integriert) -> (wert, geschwindigkeit). Anders als _approach
    springt die Geschwindigkeit bei einem neuen Ziel nicht von 0 auf voll: weicher Anlauf, kein Ueberschwingen."""
    e = math.exp(-omega * dt)
    d = current - target
    tmp = (velocity + omega * d) * dt
    return target + (d + tmp) * e, (velocity - omega * tmp) * e


def _clamp(value, low, high):
    return max(low, min(high, value))


def _key_shares(model, refs):
    """Je Shape Key: wie weit er die Punkte, die refs (zusammen) am staerksten bewegen, in dieselbe Richtung
    schiebt (1 = genauso weit, 0 = gar nicht). Damit erkennt Finja3D z. B., dass Sleepy die Lider zu ~80 % schliesst."""
    num, den = {}, 0.0
    for mesh in model.meshes:
        for prim in mesh:
            morph = prim.morph
            if morph is None or not all(r in morph.names for r in refs):
                continue
            ref = sum(morph.positions[morph.names.index(r)] for r in refs)
            size = np.linalg.norm(ref, axis=1)
            if not len(size) or size.max() <= 0.0:
                continue
            strong = size > 0.5 * size.max()
            den += float((ref[strong] ** 2).sum())
            for k, name in enumerate(morph.names):
                num[name] = num.get(name, 0.0) + float((morph.positions[k][strong] * ref[strong]).sum())
    return {name: value / den for name, value in num.items()} if den > 0.0 else {}


def _wrap(degrees):
    """Winkel auf -180..180: eine ganze Rolle (360) ist keine Drehung -- wichtig beim Ein-/Ausblenden."""
    return (np.asarray(degrees, np.float64) + 180.0) % 360.0 - 180.0


def _euler(degrees):
    """Grad um x, dann y, dann z (Modellachsen) -> Quaternion [x, y, z, w]."""
    q = np.array((0.0, 0.0, 0.0, 1.0))
    for axis, angle in zip((_X, _Y, _Z), degrees):
        if abs(angle) > 1e-6:
            q = quat_mul(quat_axis_angle(axis, math.radians(angle)), q)
    return q


def _unit(v):
    v = np.asarray(v, np.float64)
    return v / max(np.linalg.norm(v), 1e-12)


def _frame(along, normal):
    """Orthonormale Basis (Spalten: along, normal senkrecht dazu, along x normal)."""
    a = _unit(along)
    n = _unit(np.asarray(normal, np.float64) - a * np.dot(normal, a))
    return np.column_stack((a, n, np.cross(a, n)))


def _elbow(shoulder, wrist, upper, lower, pole):
    """Zwei-Knochen-IK: Ellbogen-Position fuer Schulter -> Handgelenk, gebeugt Richtung pole."""
    reach = wrist - shoulder
    dist = _clamp(float(np.linalg.norm(reach)), 1e-4, (upper + lower) * 0.999)
    axis = _unit(reach)
    cos_a = _clamp((upper * upper + dist * dist - lower * lower) / (2 * upper * dist), -1.0, 1.0)
    side = _unit(pole - axis * np.dot(pole, axis))
    return shoulder + upper * (cos_a * axis + math.sqrt(1.0 - cos_a * cos_a) * side)


def _lerp_dir(a, b, t):
    a = np.asarray(a, np.float64) / np.linalg.norm(a)
    b = np.asarray(b, np.float64) / np.linalg.norm(b)
    return a * (1 - t) + b * t


class Finja3D:
    """Besitzt Modell, Pose und Renderer. close() gibt die GPU-Ressourcen frei."""

    def __init__(self, glb_path, max_texture=2048, seed=None, animations=None, lid_closed=1.0):
        self.lid_closed = lid_closed    # Blink-Gewicht fuer "Augen zu"; darueber verschwinden bei Finja die Wimpern
        self.model = load_glb(glb_path)
        self._thigh_keys = thigh_keys.find(self.model.morph_names())   # Kleidung legt sich beim Sitzen auf die Beine
        self._cheeks = cheeks.soften(self.model)    # {"L"/"R": Wangenmitte in der Ruhepose}, leer = nicht kneifbar
        self.pose = Pose(self.model)
        self.renderer = GlRenderer(self.model, max_texture=max_texture, eye_layers=EYE_LAYERS)
        self.rng = random.Random(seed)
        self.walk_clip = self.model.clips.get("Walking")
        self.walk_speed = self._natural_speed(self.walk_clip)
        self.run_clip = self.model.clips.get("Running")
        self.run_speed = self._natural_speed(self.run_clip)
        self.run, self._run_target, self.run_phase = 0.0, 0.0, 0.0
        self.mode, self.direction = "idle", 1
        self.yaw = FACING["idle"]
        self.weights = list(_MODE_TARGETS["idle"])
        self.time = 0.0
        self.walk_phase = 0.0
        self.limp, self._limp_target = 0.0, 0.0
        self._limp_offset = self._stance_phase("RightFoot", "LeftFoot")
        self.head = [0.0, 0.0]          # yaw, pitch (geglaettet)
        self._head_vel = [0.0, 0.0]
        self._yaw_vel = 0.0
        self.eyes = [0.0, 0.0]
        self.look_weight = 1.0
        self._glance = (0.0, 0.0)
        self._glance_until = 0.0
        self._last_cursor = None
        self._cursor_still = 0.0
        self._twitch = None             # (Ohr-Knoten, Startzeit, Richtung)
        self._next_twitch = 3.0
        self._head_px = None
        self._pinch = None              # (Seite, Griffversatz in px), solange jemand die Wange festhaelt
        self._pull = {side: np.zeros(3) for side in cheeks.SIDES}        # Dehnung je Wange (m, Ruhepose)
        self._pull_vel = {side: np.zeros(3) for side in cheeks.SIDES}
        self._pull_lean = np.zeros(2)   # geglaettet, -1..1: wohin Kopf und Oberkoerper nachgeben
        self.pinch_strain = 0.0         # Abstand Wange - Zeiger (m), auch ueber PINCH_MAX_M hinaus
        self._cheek_px = {}             # Seite -> (x, y, zum Betrachter gewandt?) im letzten Bild
        self._gesture = None            # (Name, Start, Dauer)
        self._gesture_side = 1.0
        self._tail_clock = 0.0
        self._next_gesture = 4.0
        self._blink_start = None
        self._next_blink = self.rng.uniform(*BLINK_GAP_S)
        self._double_blink = False
        self.lids = (0.0, 0.0)          # Schluss linkes/rechtes Auge, 0 offen .. 1 zu
        self.mouth = {}                 # aktuelle (geglaettete) Mundform {Key: Gewicht}
        self.mood = "normal"            # Grundstimmung (set_mood)
        self._reaction = None           # (Name, Ende) einer kurzen Reaktion (react/joy)
        base = EXPRESSIONS["normal"]
        self.expr = {k: base[k] for k in ("head", "ears", "tail", "tail_speed", "lids")}
        self.face = {}                  # aktuelle (geglaettete) Gesichts-Keys der Stimmung
        keys = self.model.morph_names()
        self._lid_keys = BLINK_KEYS if set(BLINK_KEYS) <= keys else (BLINK_BOTH_KEY,) if BLINK_BOTH_KEY in keys else ()
        self._mouth_keys = tuple(k for k in MOUTH_KEYS if k in keys)
        self._keys = keys
        self._lid_share = {k: v for k, v in _key_shares(self.model, self._lid_keys).items()
                           if v > 0.01 and k not in BLINK_KEYS + (BLINK_BOTH_KEY,)} if self._lid_keys else {}
        self._mouth_open = {k for k, v in _key_shares(self.model, ("A",)).items()
                            if v > MOUTH_OPEN_SHARE and k not in MOUTH_KEYS} if "A" in keys else set()
        self._talk = 0.0                # 0..1, ob sie gerade spricht (geglaettet)
        self.fingers = {"L": FINGER_REST["idle"], "R": FINGER_REST["idle"]}   # aktuelle Beugung je Hand
        self._grip = {}                 # side -> (Beugung, Ende oder None): gehalten/gegriffen (grip)
        self._idx = {name: self.pose.node(name) for name in (
            "Head", "Hips", "Spine01", "Spine02", "LeftArm", "RightArm", "LeftForeArm", "RightForeArm",
            "LeftHand", "RightHand", "LeftFoot", "RightFoot",
            "LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg", "Ear.L.01", "Ear.R.01", "neck")}
        self._tails = [(self.pose.node(name), int(name[-1]) - 1, name) for name in _TAILS if self.pose.node(name) >= 0]
        self._tail_rest = {node: self._rest_axis(node) for node, _segment, _name in self._tails}
        self._tail_length = self._tail_lengths()
        self._droop = 0.0
        self._closing = 0.0             # so weit gehen die Augen gerade zu (Schlaf, Animation, Blinzeln; 0..1)
        self._eye_lids = (0.0, 0.0)     # so weit schliesst die laufende Animation linkes/rechtes Auge (0..1)
        self._action_lids = 0.0         # ... das weiter geschlossene von beiden
        self._action_eyes = None        # Augen-Ziel der laufenden Animation ([zur Seite, hoch], -1..1) oder None
        self._point = {"L": 0.0, "R": 0.0}     # so weit zeigt der Zeigefinger (geglaettet, 0..1)
        self._action_pucker = 0.0       # so weit spitzt sie den Mund (0..1, Shape Key U)
        self._action_mouth = 0.0        # so weit oeffnet sie den Mund (0..1, Shape Key A)
        self._clasp = self._clasp_rig()
        self.animations = dict(animations or {})   # id -> render3d.actions.Animation (aus den Mods)
        self._action = None             # laufende Animation: {"anim", "phase", "t", "finish", "end"}
        self._action_weight = 0.0
        self._action_speed = 0.0        # wie schnell sich _action_weight gerade aendert
        self._smoother = smooth_pose.PoseSmoother(self.pose, self.pose.node("Hips"))
        self._seam = False              # gerade in eine andere Phase gewechselt
        self._prev_action = None        # [Kanalwerte, Gewicht]: die abgeloeste Animation blendet darunter aus
        self.prop_specs = {}            # Prop-id -> (GLB-Pfad, props3d.Grip), aus den Mods (set_props)
        self._loaded_props = {}         # Prop-id -> (PropModel, Handle, Haltematrix, Groesse) oder None (kaputt)
        self.action_size = 1.0          # "size" der laufenden Animation, multipliziert mit spawn_scale
        self.spawn_scale = 1.0          # Groesse der Figur (1 = normal); fast 0 = gar nicht gezeichnet
        self.free_props = []            # [(Prop-id, 4x4 Prop -> Bodenraum, {Teilname: 4x4 lokal})], siehe set_free_props
        self._palms = self._palm_rig()
        depth = [0] * len(self.pose.parent)
        for index in self.pose.order:
            parent = self.pose.parent[index]
            depth[index] = depth[parent] + 1 if parent >= 0 else 0
        self._depth = depth

    # -- Hilfen --
    def _rest_axis(self, node):
        """Richtung des Bones (lokale +Y-Achse) in der Ruhepose, Modellraum."""
        axis = self.pose.rest_globals[node][:3, :3] @ _Y
        return axis / max(float(np.linalg.norm(axis)), 1e-9)

    def _palm_rig(self):
        """Je Hand: (Hand-Knoten, 4x4 Hand-Bone -> Handflaechen-Rahmen). Achsen: x zum Handgelenk, y zum
        Daumen (Kleinfinger -> Zeigefinger), z aus der Handflaeche. Der linke Rahmen ist das Spiegelbild des
        rechten (Determinante -1): ein Prop links ist das Spiegelbild der Haltung rechts."""
        rig = {}
        rest = self.pose.rest_globals
        for side, names in PROP_BONES.items():
            ids = [self.pose.node(n) for n in names]
            if min(ids) < 0:
                continue
            hand, middle, index, little = (rest[i][:3, 3] for i in ids)
            along = _unit(middle - hand)
            thumb = index - little
            thumb = _unit(thumb - along * float(np.dot(thumb, along)))
            x_axis = -along
            z_axis = np.cross(x_axis, thumb) * (1.0 if side == "right" else -1.0)
            frame = np.eye(4)
            frame[:3, 0], frame[:3, 1], frame[:3, 2] = x_axis, thumb, z_axis
            frame[:3, 3] = (hand + middle) / 2
            rig[side] = (ids[0], np.linalg.inv(rest[ids[0]]) @ frame)
        return rig

    def set_props(self, specs):
        """specs = {Prop-id: (GLB-Pfad, props3d.Grip)}. Geladen wird erst, wenn eine Animation es braucht."""
        self.prop_specs = dict(specs)
        for loaded in self._loaded_props.values():
            if loaded is not None:
                self.renderer.remove_prop(loaded[1])
        self._loaded_props = {}

    def _prop(self, prop_id):
        """(PropModel, Handle, Haltematrix, Groesse) oder None. Ein kaputtes Prop meldet einmal einen
        VPET-Fehler und fehlt dann still (die Animation laeuft mit leerer Hand)."""
        if prop_id in self._loaded_props:
            return self._loaded_props[prop_id]
        spec = self.prop_specs.get(prop_id)
        loaded = None
        if spec is not None:
            try:
                prop = props3d.load_prop(spec[0])
                loaded = (prop, self.renderer.add_prop(prop), props3d.hold_matrix(prop, spec[1]), spec[1].scale)
            except (Model3DLoadError, Render3DError) as error:
                report_error(error, level=logging.WARNING)
        self._loaded_props[prop_id] = loaded
        return loaded

    def preload_props(self, on_step=None):
        """Alle Props jetzt laden (Ladebildschirm), statt beim ersten Gebrauch mitten in einer Animation.
        on_step(done, total) nach jedem Prop."""
        ids = list(self.prop_specs)
        for done, prop_id in enumerate(ids, 1):
            self._prop(prop_id)
            if on_step is not None:
                on_step(done, len(ids))

    def has_prop(self, prop_id):
        """True, wenn das Prop in den Mods steht und sich laden laesst (laedt es dabei)."""
        return self._prop(prop_id) is not None

    def prop_model(self, prop_id):
        loaded = self._prop(prop_id)
        return None if loaded is None else loaded[0]

    def set_spawn(self, scale):
        """Groesse der Figur fuer den Auftritt (0 = unsichtbar, 1 = normal). Die Fuesse bleiben stehen."""
        self.spawn_scale = max(0.0, float(scale))

    def set_free_props(self, items):
        """Props, die niemand haelt (z. B. der Ball beim Auftritt): [(Prop-id, 4x4 Prop -> Bodenraum,
        {Teilname: 4x4 lokal um den Teil-Ursprung})]. Bodenraum = wie Finja ohne Drehung: Ursprung zwischen den
        Fuessen, x nach rechts, y nach oben, z zum Betrachter; Meter."""
        self.free_props = list(items)

    def _free_props(self, model):
        out = []
        if not self.free_props:
            return out
        to_model = np.linalg.inv(model) @ self._tilt()
        for prop_id, matrix, locals_ in self.free_props:
            loaded = self._prop(prop_id)
            if loaded is None:
                continue
            prop, handle = loaded[0], loaded[1]
            base = to_model @ matrix
            out.append((handle, [(index, base @ part.rest @ locals_.get(part.name, np.eye(4)))
                                 for index, part in enumerate(prop.parts)]))
        return out

    def _stage_frame(self, anim):
        """4x4 Bodenraum der Animation -> Modellraum. Stehende Props folgen der Blickrichtung der Animation,
        nicht der federnden Drehung der Figur (sonst rutscht der Tisch beim Umdrehen mit). Nach links wird wie
        bei der Pose alles gespiegelt."""
        yaw = self.yaw if anim.facing is None else anim.facing * self.direction
        c, s = math.cos(yaw), math.sin(yaw)
        floor = np.array(((c, 0, s, 0), (0, 1, 0, 0), (-s, 0, c, 0), (0, 0, 0, 1.0)))
        mirror = np.diag((float(self.direction), 1.0, 1.0, 1.0))
        return np.linalg.inv(self.model_matrix()) @ self._tilt() @ floor @ mirror

    def _held_props(self):
        """[(Handle, [(Teil, 4x4 Teil -> Modellraum)])] fuer die Props der laufenden Animation (in der Hand
        und auf dem Boden)."""
        act = self._action
        if act is None or act["end"] or self._action_weight < PROP_MIN_WEIGHT or not act["anim"].props:
            return []
        anim = act["anim"]
        phase = anim.phases[act["phase"]]
        values = actions.sample_props(phase, act["t"], self._phase_length(phase))
        globals_ = self.pose.globals

        def palm(side):
            if self.direction == -1:
                side = "left" if side == "right" else "right"
            entry = self._palms.get(side)
            return None if entry is None else globals_[entry[0]] @ entry[1]

        out = []
        floor = self._stage_frame(anim) if anim.stage else None
        for side, ref in anim.props.items():
            on_stage = side in anim.stage
            loaded = self._prop(act.get("item") if ref == actions.ITEM else ref)
            frame = floor if on_stage else palm(side)
            size = float(values.get((side, "", "scale"), (1.0,))[0])
            if (loaded is None or frame is None or size < PROP_MIN_SCALE
                    or values.get((side, "", "show"), (1.0,))[0] < 0.5):
                continue
            prop, handle, hold, scale = loaded
            if on_stage:
                hold = np.eye(4)            # steht am Ursprung des Bodenraums, move/turn stellen es hin
            adjust = np.eye(4)
            turn = values.get((side, "", "turn"))
            if size != 1.0 or (on_stage and turn is not None):
                # Stehende Props drehen und wachsen um ihren Ursprung (Standflaeche), gehaltene um ihre Mitte.
                pivot = np.zeros(3) if on_stage else (hold @ np.append((prop.low + prop.high) / 2, 1.0))[:3]
                spin = props3d.euler_matrix(turn) if on_stage and turn is not None else np.eye(3)
                adjust = props3d.affine(translation=pivot) @ props3d.affine(spin * size) \
                    @ props3d.affine(translation=-pivot)
                turn = None if on_stage else turn
            if turn is not None:
                centre = hold @ np.append((prop.low + prop.high) / 2, 1.0)
                adjust = props3d.affine(translation=centre[:3]) @ props3d.affine(props3d.euler_matrix(turn)) \
                    @ props3d.affine(translation=-centre[:3]) @ adjust
            move = values.get((side, "", "move"))
            if move is not None:
                adjust = props3d.affine(translation=move) @ adjust
            base = frame @ adjust @ hold
            placements = []
            for index, part in enumerate(prop.parts):
                show = values.get((side, part.name, "show"))
                if show is not None and show[0] < 0.5:
                    continue
                local = np.eye(4)
                turn = values.get((side, part.name, "turn"))
                if turn is not None:
                    local = props3d.affine(props3d.euler_matrix(turn))
                move = values.get((side, part.name, "move"))
                shift = props3d.affine(translation=move) if move is not None else np.eye(4)
                hand = values.get((side, part.name, "hand"))
                target = actions.PART_HANDS[int(round(hand[0]))] if hand is not None else "prop"
                if target == "prop":
                    placements.append((index, base @ shift @ part.rest @ local))
                    continue
                other = palm(target)
                if other is not None:
                    placements.append((index, other @ shift @ props3d.part_in_hand_matrix(part, scale) @ local))
            out.append((handle, placements))
        return out

    def _tail_lengths(self):
        """Wurzel -> Laenge des ganzen Schweifs (Ruhepose, etwas Zugabe fuer das Fell an der Spitze)."""
        lengths, rest = {}, self.pose.rest_globals
        roots = {name[:-3]: node for node, segment, name in self._tails if segment == 0}
        for node, segment, name in self._tails:
            root = roots.get(name[:-3])
            if root is not None:
                reach = float(np.linalg.norm(rest[node][:3, 3] - rest[root][:3, 3]))
                lengths[root] = max(lengths.get(root, 0.1), reach * 1.4)
        return lengths

    def _hang_tails(self, dt):
        """Schwerkraft fuer die Schweife (siehe TAIL_GRAVITY): Wurzeln nach unten ziehen, je mehr das Becken
        gekippt ist bzw. je mehr droop die Animation will; die Spitzen biegen sich nach."""
        anim = self._action_anim()
        target = anim.droop * self._action_weight if anim is not None else 0.0
        self._droop = _approach(self._droop, target, TAIL_DROOP_RATE, dt)
        pose, droop = self.pose, self._droop
        tilt, low = None, 1.0
        for node, segment, _name in self._tails:
            if segment == 0:
                parent = pose.parent[node]
                now_p = pose.globals[parent][:3, :3]
                rest_p = pose.rest_globals[parent][:3, :3]
                body = (now_p / np.linalg.norm(now_p, axis=0)) @ (rest_p / np.linalg.norm(rest_p, axis=0)).T
                tilt = _clamp(1.0 - float(body[1, 1]), 0.0, 1.0)     # 0 aufrecht, 1 liegt/kopfueber halb
                if tilt < 1e-3 and droop < 1e-3:
                    low = 0.0
                    continue
                attached = body @ self._tail_rest[node]      # wohin die Ruhe-Richtung mit dem Becken gedreht ist
                want = attached + (TAIL_GRAVITY * tilt + TAIL_DROOP * droop) * _DOWN
                want = want / max(float(np.linalg.norm(want)), 1e-9)
                # Nicht durch den Boden (Fuesse bei y = 0): liegt sie, bleiben die Schweife flach.
                floor = -_clamp(float(pose.globals[node][1, 3]) / self._tail_length.get(node, 0.5), 0.0, 1.0)
                if want[1] < floor:
                    flat = np.array((want[0], 0.0, want[2]))
                    size = float(np.linalg.norm(flat))
                    flat = flat / size if size > 1e-6 else np.array((0.0, 0.0, -1.0))
                    want = flat * math.sqrt(1.0 - floor * floor) + _DOWN * -floor
                q = quat_between(attached, want)
                low = -floor                                  # Spitzen nur so weit biegen, wie Platz ist
            else:
                bend = TAIL_DROOP_BEND * (droop + 0.5 * (tilt or 0.0)) * low
                if bend < 1e-3:
                    continue
                current = pose.globals[node][:3, :3] @ _Y
                q = nlerp(np.array((0.0, 0.0, 0.0, 1.0)), quat_between(current, _DOWN), min(bend, 1.0))
            pose.rotate_world(node, q)

    def _natural_speed(self, clip):
        """Fussgeschwindigkeit des Lauf-Clips in m/s (Schrittweite / halbe Periode)."""
        foot = self.pose.node("LeftFoot")
        if clip is None or foot < 0 or clip.duration <= 0:
            return 1.0
        zs = []
        for i in range(24):
            self.pose.blend_clips([(clip, clip.duration * i / 24, 1.0)])
            self.pose.compute_globals()
            zs.append(self.pose.globals[foot][2, 3])
        self.pose.blend_clips([])
        self.pose.compute_globals()
        stride = max(zs) - min(zs)
        return max(0.2, 2 * stride / clip.duration)

    def model_matrix(self, scaled=True):
        """Modell -> Bild (ohne Projektion). scaled=False: nur die Drehung (Blick, Federn)."""
        cy, sy = math.cos(self.yaw), math.sin(self.yaw)
        ry = np.array(((cy, 0, sy, 0), (0, 1, 0, 0), (-sy, 0, cy, 0), (0, 0, 0, 1)))
        size = max(self.spawn_scale * self.action_size, SPAWN_MIN_SCALE) if scaled else 1.0
        return self._tilt() @ ry @ np.diag((size, size, size, 1.0))

    @staticmethod
    def _tilt():
        ct, st = math.cos(TILT), math.sin(TILT)
        return np.array(((1, 0, 0, 0), (0, ct, -st, 0), (0, st, ct, 0), (0, 0, 0, 1)))

    @staticmethod
    def view_box(width, height):
        bottom = -FEET_MARGIN * VIEW_HEIGHT_M
        half_w = VIEW_HEIGHT_M * width / height / 2
        return (-half_w, half_w, bottom, bottom + VIEW_HEIGHT_M)

    @staticmethod
    def pixels_per_meter(height):
        return height / VIEW_HEIGHT_M

    # -- pro Takt --
    def frame(self, dt, mode, direction, size, screen_delta=(0.0, 0.0), cursor=None, dpr=1.0, mouth=None,
              subpixel=(0.0, 0.0)):
        """dt in s, size=(breite, hoehe) in logischen Pixeln, screen_delta = Bewegung der Figur
        seit dem letzten Takt (px), cursor = Mauszeiger relativ zur Bildecke (px) oder None,
        subpixel = Nachkommaanteil der Fensterposition (px): Finja wird um so viel versetzt gezeichnet,
        weil das Fenster selbst nur ganze Pixel springen kann (sonst laeuft sie 3-4-3-4 px ruckelig),
        mouth = Mundform {A/I/U/E/O: 0..1} vom Lippensync oder None (Mund zu)."""
        dt = _clamp(dt, 0.0, 0.1)
        width, height = size
        ppm = self.pixels_per_meter(height)
        self.time += dt
        if mode not in _MODE_TARGETS:
            mode = "idle"
        self.mode = mode
        if direction in (-1, 1):
            self.direction = direction
        action = self._action_anim()
        facing = action.facing if action is not None and action.facing is not None else FACING[mode]
        target_yaw = facing * self.direction
        old_yaw = self.yaw
        self.yaw, self._yaw_vel = _spring(self.yaw, self._yaw_vel, target_yaw, 9.0, dt)
        self.pose.turn_springs(self.yaw - old_yaw)   # Haare/Ohren schwingen beim Umdrehen nach
        targets = _MODE_TARGETS[mode]   # laeuft unter einer Animation weiter: Ein-/Ausblenden ohne T-Pose
        self.weights = [_approach(w, t, 8.0, dt) for w, t in zip(self.weights, targets)]
        self._advance_action(dt)
        self._advance_size(dt)
        self.limp = _approach(self.limp, self._limp_target, LIMP_RATE, dt)
        self.run = _approach(self.run, self._run_target, RUN_BLEND_RATE, dt)
        self._advance_walk(dt, mode, screen_delta, ppm)
        model = self.model_matrix()
        turn = self.model_matrix(scaled=False)
        self._build_pose(dt)
        self._pinch_lean(dt)
        self._look(dt, cursor, turn, width, height, ppm)
        offset = turn[:3, :3].T @ np.array((screen_delta[0] / ppm, -screen_delta[1] / ppm, 0.0))
        self.pose.root_offset = self.pose.root_offset + offset
        self.pose.simulate_springs(dt)
        self._ear_pose()
        self._ear_twitch()
        self._advance_pinch(dt, cursor, model, width, height, ppm)
        self._update_face(dt, mouth or {})
        self.lids = self._lids()
        joints = self.pose.joint_matrices()
        self._head_px = self._project(self.pose.globals[self._idx["Head"]][:3, 3], model, width, height)
        px_w, px_h = max(1, round(width * dpr)), max(1, round(height * dpr))
        x0, x1, y0, y1 = self.view_box(width, height)
        sx, sy = subpixel[0] / ppm, subpixel[1] / ppm
        visible = self.spawn_scale >= SPAWN_MIN_SCALE
        props = (self._held_props() if visible else []) + self._free_props(model)
        image = self.renderer.render(px_w, px_h, joints, model, (x0 - sx, x1 - sx, y0 + sy, y1 + sy),
                                     morphs=self._face_morphs(), props=props,
                                     draw_model=self.spawn_scale * self.action_size >= SPAWN_MIN_SCALE)
        image.setDevicePixelRatio(dpr)
        return image

    def _advance_walk(self, dt, mode, screen_delta, ppm):
        if self.walk_clip is None:
            return
        if mode == "climb":
            travelled = abs(screen_delta[1]) / ppm
            sideways = 1.0
        else:
            travelled = abs(screen_delta[0]) / ppm
            sideways = max(0.3, abs(math.sin(self.yaw)))
        rate = travelled / max(dt, 1e-3) / (self.walk_speed * sideways) if dt > 0 else 0.0
        low, high = WALK_RATE_RANGE
        rate = _clamp(rate, low, high) if mode in ("walk", "climb") else low
        if mode == "walk" and self.limp > 1e-3:
            rate *= 1.0 + LIMP_HURRY * self.limp * self._limp_load()
        self.walk_phase = (self.walk_phase + dt * rate) % self.walk_clip.duration
        if self.run_clip is not None and self.run_clip.duration > 0:
            run_rate = travelled / max(dt, 1e-3) / (self.run_speed * sideways) if dt > 0 else 0.0
            run_rate = _clamp(run_rate, low, high) if mode == "walk" else low
            self.run_phase = (self.run_phase + dt * run_rate) % self.run_clip.duration

    def _build_pose(self, dt):
        walk, arms_down, fall, sleep, climb = self.weights
        pose, idx, t = self.pose, self._idx, self.time
        layers = [(None, 0.0, 1.0 - walk)]
        if self.walk_clip is not None and walk > 1e-3:
            run = self.run if self.run_clip is not None else 0.0
            if walk * (1.0 - run) > 1e-3:
                layers.append((self.walk_clip, self.walk_phase, walk * (1.0 - run)))
            if walk * run > 1e-3:
                layers.append((self.run_clip, self.run_phase, walk * run))
        params, clip_layer = self._action_sample()
        w_action = self._action_weight
        self._eye_lids = tuple(_clamp(float(v), 0.0, 1.0) * w_action for v in params.get(("lids",), (0.0, 0.0)))
        self._action_lids = max(self._eye_lids)
        self._action_eyes = params.get(("eyes",))
        self._action_mouth = _clamp(float(params.get(("mouth",), (0.0,))[0]), 0.0, 1.0) * w_action
        self._action_pucker = _clamp(float(params.get(("pucker",), (0.0,))[0]), 0.0, 1.0) * w_action
        if clip_layer is not None:
            layers = [(c, ct, cw * (1.0 - w_action)) for c, ct, cw in layers] + [clip_layer + (w_action,)]
        pose.blend_clips(layers)
        alive = arms_down * (1.0 - sleep)
        gesture, envelope = self._gesture_state(alive)
        if gesture != "wedeln":
            # Eine laufende Idle-Geste weicht der Animation: sonst verdreht sie darunter Arme und Haende.
            envelope *= 1.0 - max(w_action, self._prev_action[1] if self._prev_action is not None else 0.0)
        clasp = envelope * alive if gesture == "haende_vorn" and self._clasp else 0.0
        for side in ("L", "R"):
            target = self._finger_target(side)
            target += (CLASP_CURL - target) * clasp
            if ("fingers",) in params:
                target += (params[("fingers",)][0 if side == "L" else 1] - target) * w_action
            self.fingers[side] = _approach(self.fingers[side], target, FINGER_RATE, dt)
            pointing = params.get(("point",), (0.0, 0.0))[0 if side == "L" else 1] * w_action
            self._point[side] = _approach(self._point[side], _clamp(float(pointing), 0.0, 1.0), FINGER_RATE, dt)
            pose.curl_fingers(side, self.fingers[side], self._point[side])
        pose.compute_globals()

        def turn(name, axis, angle):
            if abs(angle) > 1e-5:
                pose.rotate_world(idx[name], quat_axis_angle(axis, angle))

        if self.limp > 1e-3:
            self._limp_pose(turn, walk)

        breath_period = 3.6 + 1.6 * sleep
        breath = math.sin(2 * math.pi * t / breath_period)
        # Gewicht verlagern: Oberkoerper wiegt langsam seitlich und dreht leicht mit (Beine bleiben stehen).
        shift = math.sin(2 * math.pi * t / 6.3)
        turn("Spine02", _Z, 0.035 * alive * shift)
        turn("Spine02", _Y, 0.04 * alive * math.sin(2 * math.pi * t / 8.1 + 0.8))
        turn("Spine01", _Z, -0.02 * alive * shift)
        turn("Spine01", _X, -0.012 * (1 + sleep) * breath)
        turn("Spine02", _X, 0.14 * sleep)
        arm_gesture = GESTURE_ARMS.get(gesture) if gesture else None
        if gesture == "haende_vorn" and not self._clasp:
            arm_gesture = CLASP_FALLBACK_ARMS
        self._relax_arms(walk * (1.0 - climb), arms_down, breath, shift * alive,
                         arm_gesture, envelope * alive if arm_gesture else 0.0)
        self._clasp_hands(clasp)
        if gesture == "kopf_schief":
            turn("neck", _Z, 0.07 * envelope * alive * self._gesture_side)
            turn("Head", _Z, 0.16 * envelope * alive * self._gesture_side)
        turn("LeftArm", _Z, 1.45 * fall)
        turn("RightArm", _Z, -1.45 * fall)
        turn("LeftUpLeg", _X, -0.50 * fall)
        turn("RightUpLeg", _X, -0.25 * fall)
        turn("LeftLeg", _X, 0.85 * fall)
        turn("RightLeg", _X, 0.50 * fall)
        if climb > 1e-3:
            reach = math.sin(2 * math.pi * self.walk_phase / max(self.walk_clip.duration, 1e-3))
            turn("LeftArm", _X, -climb * (2.2 + 0.3 * reach))
            turn("RightArm", _X, -climb * (2.2 - 0.3 * reach))
        turn("Head", _X, 0.38 * sleep)
        wag = envelope * alive if gesture == "wedeln" else 0.0
        self._tail_clock += dt * (1.0 + 1.9 * wag) * self.expr["tail_speed"]
        sway = (0.10 + 0.05 * walk - 0.06 * sleep + 0.16 * wag) * self.expr["tail"]
        for node, segment, name in self._tails:
            offset = 0.0 if ".L." in name else 1.7
            angle = sway * (0.6 + 0.4 * segment) * math.sin(2 * math.pi * self._tail_clock / 2.6 - 0.7 * segment + offset)
            if abs(angle) > 1e-5:
                pose.rotate_world(node, quat_axis_angle(_Y, angle))
        if self._prev_action is not None:
            self._apply_action(*self._prev_action[:2])
        if params and w_action > 1e-3:
            self._apply_action(params, w_action)
        # Alle Teile der Animation: was erst die naechste Phase bewegt, muss an der Naht schon bekannt sein.
        layers = [phase.tracks for phase in self._action["anim"].phases.values()] if self._action is not None else []
        layers += [self._prev_action[0]] if self._prev_action is not None else []
        moved = {pose.node(ch[1]) for layer in layers for ch in layer if ch[0] in ("turn", "aim")}
        self._smoother.step(moved - {-1}, dt, self._seam)
        self._seam = False
        if self._tails:
            self._hang_tails(dt)

    # -- Humpeln --
    def set_limp(self, amount):
        """0 = normal, 1 = deutlich humpeln (rechtes Bein). Blendet weich ueber."""
        self._limp_target = _clamp(float(amount), 0.0, 1.0)

    def _stance_phase(self, loaded, swinging):
        """Winkel (rad) im Lauf-Clip, an dem 'loaded' traegt -- dort ist der andere Fuss am hoechsten."""
        clip, foot = self.walk_clip, self.pose.node(swinging)
        if clip is None or clip.duration <= 0 or foot < 0 or self.pose.node(loaded) < 0:
            return 0.0
        best, best_y = 0.0, -1e9
        for k in range(24):
            at = clip.duration * k / 24
            self.pose.blend_clips([(clip, at, 1.0)])
            self.pose.compute_globals()
            y = self.pose.globals[foot][1, 3]
            if y > best_y:
                best, best_y = at, y
        self.pose.blend_clips([(None, 0.0, 1.0)])
        self.pose.compute_globals()
        return 2 * math.pi * best / clip.duration

    def _limp_load(self):
        """+1 = das kranke Bein traegt gerade, -1 = es schwingt durch."""
        if self.walk_clip is None or self.walk_clip.duration <= 0:
            return 0.0
        return math.cos(2 * math.pi * self.walk_phase / self.walk_clip.duration - self._limp_offset)

    def _limp_pose(self, turn, walk):
        pose, hips = self.pose, self._idx["Hips"]
        load = self._limp_load()
        dip = self.limp * walk * max(0.0, load)
        if hips >= 0 and dip > 1e-4:
            parent = pose.parent[hips]
            offset = np.array((0.0, -LIMP_DIP_M * dip, 0.0))
            if parent >= 0:
                offset = np.linalg.solve(pose.globals[parent][:3, :3], offset)
            pose.T[hips] = pose.T[hips] + offset
            pose.compute_globals(hips)
        turn("Spine01", _Z, LIMP_LEAN * dip)
        turn("RightLeg", _X, -LIMP_STIFF * self.limp * walk * max(0.0, -load))
        turn("Spine02", _X, LIMP_HUNCH * self.limp)
        turn("Head", _X, 0.6 * LIMP_HUNCH * self.limp)

    # -- Rennen --
    def set_run(self, on):
        """Statt Gehen den Clip "Running" (blendet weich ueber). Ohne den Clip passiert nichts."""
        self._run_target = 1.0 if on and self.run_clip is not None else 0.0

    @property
    def run_factor(self):
        """So viel schneller muss sie beim Rennen ueber den Bildschirm, damit die Fuesse nicht rutschen."""
        if self.run_clip is None:
            return 1.0
        return _clamp(self.run_speed / max(self.walk_speed, 1e-3), *RUN_FACTOR_RANGE)

    # -- Mod-Animationen (Phasen A/B/C) --
    def has_animation(self, anim_id):
        return anim_id in self.animations

    def animation_props(self, anim_id):
        """Feste Prop-ids einer Animation (ohne "$item"); leer, wenn es sie nicht gibt oder sie keine braucht."""
        anim = self.animations.get(anim_id)
        return [ref for ref in anim.props.values() if ref != actions.ITEM] if anim is not None else []

    def play(self, anim_id, item=None):
        """Startet eine Animation: A einmal, dann B als Schleife (bis finish), ohne B haelt sie das Ende von A.
        item = Prop-id fuer "$item" in "hold" (z. B. das gekaufte Essen)."""
        anim = self.animations.get(anim_id)
        if anim is None:
            return False
        for ref in anim.props.values():         # jetzt laden, nicht mitten in der Bewegung
            self._prop(item if ref == actions.ITEM else ref)
        first = next(p for p in actions.PHASES if p in anim.phases)
        if self._action is not None and self._action_weight > 0.02:
            # Laeuft noch eine: ihre aktuelle Pose festhalten und weich ausblenden, statt hart umzuspringen.
            params, _clip = self._action_sample()
            self._prev_action = [params, self._action_weight, 0.0] if params else None
            self._action_weight = self._action_speed = 0.0
        self._action = {"anim": anim, "phase": first, "t": 0.0, "finish": False, "end": False, "cut": False, "item": item}
        return True

    def finish(self, anim_id=None):
        """Weiter zu C (z. B. Landen). Gibt zurueck, wie lange es noch dauert (s); 0 = blendet nur aus."""
        act = self._action
        if act is None or (anim_id is not None and act["anim"].id != anim_id):
            return 0.0
        act["finish"] = True
        if "C" in act["anim"].phases and act["phase"] != "C":
            self._enter_phase("C")
            return self._phase_length(act["anim"].phases["C"]) + 1.0 / ACTION_RATE
        if act["phase"] != "C":
            act["end"] = True
        return max(0.0, self._phase_length(act["anim"].phases[act["phase"]]) - act["t"]) + 1.0 / ACTION_RATE

    def stop(self):
        """Sofort ausblenden (z. B. wenn sie mitten im Flug gegriffen wird)."""
        if self._action is not None:
            self._action["end"] = self._action["cut"] = True

    def phase_seconds(self, anim_id, phase):
        """Laenge einer Phase (s) oder None, wenn die Animation sie nicht hat."""
        anim = self.animations.get(anim_id)
        if anim is None or phase not in anim.phases:
            return None
        return self._phase_length(anim.phases[phase])

    @property
    def finishing(self):
        """True, sobald finish()/stop() fuer die laufende Animation kam."""
        act = self._action
        return act is not None and (act["finish"] or act["end"])

    @property
    def action(self):
        """id der laufenden Animation oder None."""
        return self._action["anim"].id if self._action is not None else None

    @property
    def phase(self):
        """Phase der laufenden Animation ("A", "B", "C") oder None."""
        return self._action["phase"] if self._action is not None else None

    def _action_anim(self):
        act = self._action
        return act["anim"] if act is not None and not act["end"] else None

    def _phase_length(self, phase):
        if phase.clip is not None and not phase.duration:
            clip = self.model.clips.get(phase.clip)
            return clip.duration / phase.speed if clip is not None else 0.0
        return phase.duration

    def _enter_phase(self, name):
        self._action["phase"], self._action["t"] = name, 0.0
        self._seam = True

    def _fade_action(self, target, dt):
        """Animation weich ein- oder ausblenden: sanfter Anlauf statt eines Rucks im ersten Bild."""
        self._action_weight, self._action_speed = _spring(self._action_weight, self._action_speed, target, ACTION_EASE, dt)

    def _advance_action(self, dt):
        if self._prev_action is not None:
            self._prev_action[1:] = _spring(*self._prev_action[1:], 0.0, ACTION_EASE, dt)
            if self._prev_action[1] < 0.01:
                self._prev_action = None
        act = self._action
        if act is None:
            return
        anim = act["anim"]
        if act["end"]:
            self._fade_action(0.0, dt)
            if self._action_weight < 0.01:
                self._action, self._action_weight, self._action_speed = None, 0.0, 0.0
            return
        self._fade_action(1.0, dt)
        phase = anim.phases[act["phase"]]
        act["t"] += dt
        if phase.loop and not (act["finish"] and act["phase"] == "B"):
            return
        if act["t"] < self._phase_length(phase):
            return
        if act["phase"] == "A" and "B" in anim.phases and not act["finish"]:
            self._enter_phase("B")
        elif act["phase"] != "C" and "C" in anim.phases and act["finish"]:
            self._enter_phase("C")
        elif act["phase"] == "C" or act["finish"]:
            act["end"] = True
            act["t"] = self._phase_length(phase)     # letzte Pose halten, waehrend sie ausblendet

    def _advance_size(self, dt):
        """Groesse der Figur aus "size". Gilt sofort (kein Einblenden) und haelt nach C den letzten Wert, bis die
        Animation weg ist: sonst waere Finja vor der Tuer bzw. nach dem Karton kurz in voller Groesse zu sehen."""
        act = self._action
        phase = act["anim"].phases[act["phase"]] if act is not None and not act["cut"] else None
        track = phase.tracks.get(("size",)) if phase is not None else None
        if track is None:
            self.action_size = _approach(self.action_size, 1.0, SIZE_RATE, dt)
        else:
            self.action_size = actions.sample_size(track, act["t"], self._phase_length(phase), phase.loop)

    def _action_sample(self):
        """(Kanalwerte, Clip-Ebene oder None) der laufenden Animation zur aktuellen Zeit."""
        act = self._action
        if act is None:
            return {}, None
        phase = act["anim"].phases[act["phase"]]
        if phase.clip is not None:
            clip = self.model.clips.get(phase.clip)
            if clip is None or clip.duration <= 0:
                return {}, None
            t = act["t"] * phase.speed
            t = t % clip.duration if phase.loop else min(t, clip.duration)
            return {}, (clip, t)
        length = self._phase_length(phase)
        params = {ch: actions.sample(tr, act["t"], length, phase.loop) for ch, tr in phase.tracks.items()}
        # Animationen sind fuer Blickrichtung rechts gebaut; nach links laufen sie gespiegelt.
        return (actions.mirror(params) if self.direction == -1 else params), None

    def _apply_action(self, params, weight):
        """Pose der Animation ueber die normale Haltung legen (weight blendet ein/aus)."""
        pose, hips = self.pose, self._idx["Hips"]
        body_q = np.array((0.0, 0.0, 0.0, 1.0))
        if hips >= 0 and ("hips",) in params:
            parent = pose.parent[hips]
            offset = np.asarray(params[("hips",)]) * weight
            if parent >= 0:
                offset = np.linalg.solve(pose.globals[parent][:3, :3], offset)
            pose.T[hips] = pose.T[hips] + offset
            pose.compute_globals(hips)
        if hips >= 0 and ("body",) in params:
            body_q = _euler(_wrap(params[("body",)]) * weight)
            pose.rotate_world(hips, body_q)
        body_inv = body_q * np.array((-1.0, -1.0, -1.0, 1.0))
        body_m = quat_to_mat3(body_q)
        moves = []
        for channel, value in params.items():
            if channel[0] in ("turn", "aim"):
                node = pose.node(channel[1])
                if node >= 0:
                    moves.append((channel[0] == "aim", self._depth[node], node, value))
        for is_aim, _depth, node, value in sorted(moves, key=lambda m: (m[0], m[1])):
            if is_aim:
                current = pose.globals[node][:3, :3] @ np.array(_Y)
                q = quat_between(current, body_m @ np.asarray(value))
                if weight < 1.0:
                    q = nlerp(np.array((0.0, 0.0, 0.0, 1.0)), q, weight)
            else:
                q = quat_mul(quat_mul(body_q, _euler(_wrap(value) * weight)), body_inv)
            pose.rotate_world(node, q)

    def grip(self, side, amount, seconds=None):
        """Hand schliessen/halten: side "L"/"R"/"both", amount 0..1 (1 = Faust), seconds = wie lange
        (None = bis release). Fuer Essen/Anfassen; ohne Finger-Bones im Modell passiert sichtbar nichts."""
        until = None if seconds is None else self.time + seconds
        for s in (("L", "R") if side == "both" else (side,)):
            self._grip[s] = (_clamp(amount, 0.0, 1.0), until)

    def release(self, side="both"):
        for s in (("L", "R") if side == "both" else (side,)):
            self._grip.pop(s, None)

    def _finger_target(self, side):
        held = self._grip.get(side)
        if held is not None:
            if held[1] is None or self.time < held[1]:
                return held[0]
            del self._grip[side]
        return FINGER_REST.get(self.mode, FINGER_REST["idle"])

    def _clasp_rig(self):
        """Ruhe-Werte fuer _clasp_hands: Armlaengen und je Hand Laengsrichtung/Handflaechen-Normale im
        Hand-Raum. None, wenn das Modell keine Finger-Bones hat (dann bleibt haende_vorn eine reine Armgeste)."""
        pose, rig = self.pose, {}
        for side, prefix in (("L", "Left"), ("R", "Right")):
            nodes = [self._idx[prefix + b] for b in ("Arm", "ForeArm", "Hand")]
            middle, index, little = (pose.node("%s.%s.01" % (f, side)) for f in ("Middle", "Index", "Little"))
            if min(nodes + [middle, index, little]) < 0:
                return None
            pos = [pose.rest_globals[n][:3, 3] for n in nodes + [middle, index, little]]
            hand = pose.rest_globals[nodes[2]][:3, :3]
            hand = hand / np.linalg.norm(hand, axis=0)
            along = pos[3] - pos[2]
            across = pos[5] - pos[4]                       # Zeigefinger -> kleiner Finger
            palm = np.cross(along, across) * (1.0 if side == "R" else -1.0)
            mid = (pos[0] + pos[2]) * 0.5
            if np.dot(palm, np.array((0.0, mid[1], mid[2])) - pos[2]) < 0:   # zur Koerpermitte
                palm = -palm
            rig[side] = {"nodes": nodes, "upper": float(np.linalg.norm(pos[1] - pos[0])),
                         "lower": float(np.linalg.norm(pos[2] - pos[1])),
                         "frame": _frame(hand.T @ along, hand.T @ palm)}
        return rig

    def _clasp_hands(self, weight):
        """haende_vorn: beide Handgelenke per Zwei-Knochen-IK vor den Bauch, Handflaechen aneinander,
        eine Hand eine halbe Fingerbreite versetzt -- mit CLASP_CURL greifen die Finger ineinander und
        legen sich auf den Handruecken der anderen Hand. weight blendet von der lockeren Haltung."""
        if weight <= 1e-3 or not self._clasp:
            return
        pose = self.pose
        nodes = [n for side in ("L", "R") for n in self._clasp[side]["nodes"]]
        relaxed = {n: pose.R[n].copy() for n in nodes}
        hips = pose.globals[self._idx["Hips"]][:3, 3]
        centre = hips + np.array(CLASP_CENTRE)
        for side, sign in (("L", 1.0), ("R", -1.0)):
            rig = self._clasp[side]
            arm, fore, hand = rig["nodes"]
            along = _unit(np.array(CLASP_HAND_DIR) * (sign, 1.0, 1.0))
            up = _unit(np.cross(along, (1.0, 0.0, 0.0)))     # senkrecht zur Hand, nach oben-hinten
            wrist = centre + np.array((sign * CLASP_GAP_M / 2, 0.0, 0.0)) +                 up * (CLASP_SHIFT_M / 2) * sign * self._gesture_side
            shoulder = pose.globals[arm][:3, 3]
            elbow = _elbow(shoulder, wrist, rig["upper"], rig["lower"],
                           np.array(CLASP_ELBOW_POLE) * (sign, 1.0, 1.0))
            self._aim_node(arm, elbow - shoulder)
            self._aim_node(fore, wrist - pose.globals[fore][:3, 3])
            # Hand drehen: Laengsachse -> CLASP_HAND_DIR, Handflaeche -> zur anderen Hand (-x mal Seite).
            current = pose.globals[hand][:3, :3]
            current = current / np.linalg.norm(current, axis=0)
            target = _frame(along, np.array((-sign, 0.0, 0.0))) @ rig["frame"].T
            pose.rotate_world(hand, mat3_to_quat(target @ current.T))
        for n in nodes:
            pose.R[n] = nlerp(relaxed[n], pose.R[n], weight)
        pose.compute_globals()

    def _aim_node(self, index, target):
        current = self.pose.globals[index][:3, :3] @ np.array(_Y)
        self.pose.rotate_world(index, quat_between(current, np.asarray(target, np.float64)))

    def _aim(self, name, target, weight):
        """Dreht einen Knochen (Laengsachse = lokales +Y) mit Gewicht auf eine Modellraum-Richtung."""
        index = self._idx[name]
        if index < 0 or weight <= 1e-3:
            return
        current = self.pose.globals[index][:3, :3] @ np.array(_Y)
        q = quat_between(current, np.asarray(target, np.float64))
        if weight < 1.0:
            q = nlerp(np.array((0.0, 0.0, 0.0, 1.0)), q, weight)
        self.pose.rotate_world(index, q)

    def _relax_arms(self, walk, idle, breath, shift=0.0, gesture=None, gesture_weight=0.0):
        """Ersetzt die steifen Arme der Ruhepose/des Lauf-Clips: locker haengend mit leicht
        gebeugtem Ellbogen und geradem Handgelenk; beim Gehen gegengleich zu den Beinen schwingend."""
        weight = min(1.0, walk + idle)
        if weight <= 1e-3:
            return
        share = walk / (walk + idle) if walk + idle > 1e-6 else 0.0
        hips_z = self.pose.globals[self._idx["Hips"]][2, 3]
        for side, prefix, opposite_foot in ((1.0, "Left", "RightFoot"), (-1.0, "Right", "LeftFoot")):
            foot_z = self.pose.globals[self._idx[opposite_foot]][2, 3] - hips_z
            swing = _clamp(foot_z / ARM_SWING_STRIDE_M, -1.0, 1.0) * share
            # Im Stand pendeln die Arme leicht mit Atem und Gewichtsverlagerung.
            sway = 0.015 * breath * side + 0.05 * shift * side * (1 - share)
            spread = ARM_SPREAD * (1 - share) + ARM_SPREAD_WALK * share
            targets = [
                (side * spread, -1.0, 0.03 + sway + ARM_SWING * swing),
                (side * (spread - 0.12), -1.0, 0.20 + sway * 1.4 + ARM_SWING * 1.3 * swing + 0.12 * share),
                (side * (spread - 0.20), -1.0, 0.26 + sway * 1.6 + ARM_SWING * 1.4 * swing + 0.12 * share),
            ]
            if gesture is not None and gesture_weight > 1e-3:
                targets = [_lerp_dir(base, (side * g[0], g[1], g[2]), gesture_weight)
                           for base, g in zip(targets, gesture)]
            for bone, target in zip(("Arm", "ForeArm", "Hand"), targets):
                self._aim(prefix + bone, target, weight)

    def _gesture_state(self, alive):
        """Laufende Idle-Geste und ihre Huellkurve (0..1). Startet neue Gesten nur im Stehen."""
        if self._gesture is None:
            if alive > 0.9 and self.time >= self._next_gesture and self._action is None:
                allowed = self._expression()["gestures"]
                choices = [g for g in GESTURES if allowed is None or g[0] in allowed]
                if choices:
                    name, (low, high) = self.rng.choice(choices)
                    self.start_gesture(name, self.rng.uniform(low, high))
                else:
                    self._next_gesture = self.time + self.rng.uniform(*GESTURE_GAP_S)
            return None, 0.0
        name, start, duration = self._gesture
        u = self.time - start
        if u >= duration or alive < 0.02:   # weiter unten ist das Gewicht ~0: kein Sprung
            self._gesture = None
            self._next_gesture = self.time + self.rng.uniform(*GESTURE_GAP_S)
            return None, 0.0
        fade = min(1.0, u / GESTURE_FADE_S, (duration - u) / GESTURE_FADE_S)
        return name, fade * fade * (3 - 2 * fade)

    def start_gesture(self, name, duration=3.5):
        """Startet eine Idle-Geste sofort (auch fuer das Testfenster)."""
        self._gesture = (name, self.time, duration)
        self._gesture_side = self.rng.choice((-1.0, 1.0))

    def _look(self, dt, cursor, model, width, height, ppm):
        action = self._action_anim()
        weight_target = LOOK_WEIGHT[self.mode] if action is None else action.look
        self.look_weight = _approach(self.look_weight, weight_target, 4.0, dt)
        if cursor is not None and self._last_cursor is not None and \
                abs(cursor[0] - self._last_cursor[0]) + abs(cursor[1] - self._last_cursor[1]) > 2:
            self._cursor_still = 0.0
        else:
            self._cursor_still += dt
        self._last_cursor = cursor
        if cursor is not None and self._head_px is not None and self._cursor_still < CURSOR_IDLE_S:
            d_world = np.array(((cursor[0] - self._head_px[0]) / ppm, -(cursor[1] - self._head_px[1]) / ppm, LOOK_DEPTH_M))
            d = model[:3, :3].T @ d_world
            yaw = math.atan2(d[0], d[2])
            pitch = math.atan2(d[1], math.hypot(d[0], d[2]))
            if abs(yaw) > 1.9:   # Zeiger hinter ihr: nicht den Kopf verrenken
                yaw, pitch = 0.0, 0.0
        else:
            if self.time >= self._glance_until:
                self._glance = (self.rng.uniform(-0.5, 0.5), self.rng.uniform(-0.15, 0.2))
                self._glance_until = self.time + self.rng.uniform(1.5, 4.0)
                if self.rng.random() < GLANCE_BLINK_CHANCE:
                    self.blink()
            yaw, pitch = self._glance
        w = self.look_weight
        head_yaw = _clamp(yaw * 0.75, -0.7, 0.7) * w
        head_pitch = _clamp(pitch * 0.75 + self.expr["head"], -0.45, 0.45) * w
        eye_yaw, eye_pitch = (yaw * w - head_yaw), (pitch * w - head_pitch)
        if self._action_eyes is not None:
            side, up = (_clamp(float(v), -1.0, 1.0) for v in self._action_eyes)
            goal = (side * EYE_YAW_MAX, up * (EYE_UP_MAX if up > 0 else EYE_DOWN_MAX))
            now = (_clamp(eye_yaw, -EYE_YAW_MAX, EYE_YAW_MAX), _clamp(eye_pitch, -EYE_DOWN_MAX, EYE_UP_MAX))
            eye_yaw, eye_pitch = (a + (b - a) * self._action_weight for a, b in zip(now, goal))
        if self.weights[3] > 0.5:  # schlaeft: Augen nach unten
            eye_yaw, eye_pitch = 0.0, -1.0
        for axis, goal in enumerate((head_yaw, head_pitch)):   # Kopf: weicher Anlauf statt Ruck
            self.head[axis], self._head_vel[axis] = _spring(self.head[axis], self._head_vel[axis], goal, 8.0, dt)
        self.eyes[0] = _approach(self.eyes[0], eye_yaw, 18.0, dt)
        self.eyes[1] = _approach(self.eyes[1], eye_pitch, 18.0, dt)
        self.pose.look(self.head[0], self.head[1], self.eyes[0], self.eyes[1])

    def blink(self):
        """Blinzelt sofort (laeuft ein Blinzeln schon, passiert nichts). Im Schlaf sind die Augen eh zu."""
        if self._blink_start is None and self.weights[3] < 0.5:
            self._blink_start = self.time

    def _blink_amount(self):
        if self._blink_start is None:
            if self.time < self._next_blink:
                return 0.0
            self.blink()
            if self._blink_start is None:   # schlaeft gerade
                self._next_blink = self.time + self.rng.uniform(*BLINK_GAP_S)
                return 0.0
        u = self.time - self._blink_start
        if u < BLINK_CLOSE_S:
            v = u / BLINK_CLOSE_S
            return v * v * (3 - 2 * v)
        u -= BLINK_CLOSE_S
        if u < BLINK_HOLD_S:
            return 1.0
        u -= BLINK_HOLD_S
        if u < BLINK_OPEN_S:
            v = u / BLINK_OPEN_S
            return 1.0 - v * v * (3 - 2 * v)
        self._blink_start = None
        if not self._double_blink and self.rng.random() < DOUBLE_BLINK_CHANCE:
            self._double_blink = True
            self._next_blink = self.time + self.rng.uniform(*DOUBLE_BLINK_GAP_S)
        else:
            self._double_blink = False
            self._next_blink = self.time + self.rng.uniform(*BLINK_GAP_S)
        return 0.0

    def _lids(self):
        """Blink-Key-Gewicht beider Augen: Schlaf, Blick nach unten, Animation und Blinzeln, abzueglich dessen,
        was Ausdrucks-Keys (Joy, Sleepy ...) schon selbst schliessen -- zusammen nie mehr als ganz zu."""
        sleep = _clamp((self.weights[3] - 0.15) / 0.6, 0.0, 1.0)
        sleep = sleep * sleep * (3 - 2 * sleep)
        droop = LID_DROOP * _clamp(-self.eyes[1] / LID_DROOP_PITCH, 0.0, 1.0)
        base = max(sleep, droop, self.expr["lids"] * (1.0 - sleep))
        left, right = self._eye_lids
        blink = self._blink_amount() * (1.0 - min(1.0, 2.0 * abs(left - right)))    # nicht ins Zwinkern blinzeln
        self._closing = max(sleep, self._action_lids, blink)
        cover = self._lid_cover(self._face_weights())
        closed = []
        for eye in self._eye_lids:
            wanted = 1.0 - (1.0 - max(base, eye, cover)) * (1.0 - blink)
            closed.append(max(0.0, min(wanted, self.lid_closed) - cover))
        return tuple(closed)

    def _lid_cover(self, face):
        """Wie weit die Ausdrucks-Keys die Lider schon schliessen (0..1)."""
        still_open = 1.0
        for key, value in face.items():
            share = self._lid_share.get(key, 0.0)
            if share > 0.0:
                still_open *= 1.0 - _clamp(share * value, 0.0, 1.0)
        return 1.0 - still_open

    def _lid_morphs(self):
        """Lidschluss -> Shape-Key-Gewichte. Blink nie zusammen mit Blink_L/_R (die addieren sich)."""
        if len(self._lid_keys) == 2:
            return dict(zip(self._lid_keys, self.lids))
        if self._lid_keys:
            return {self._lid_keys[0]: max(self.lids)}
        return {}

    @property
    def joy_amount(self):
        return self.face.get(JOY_KEY, 0.0)

    def set_mood(self, name):
        """Grundstimmung: einer der EXPRESSIONS-Namen (unbekannt = "normal"). Gleitet weich hinueber."""
        self.mood = name if name in EXPRESSIONS else "normal"

    def react(self, name, duration=1.6):
        """Kurze Reaktion ueber der Grundstimmung (z. B. "joy", "sad"). Dieselbe Reaktion wird verlaengert."""
        if name not in EXPRESSIONS or self.weights[3] >= 0.5:
            return
        if self._reaction is not None and self._reaction[0] == name and self.time < self._reaction[1]:
            duration = max(duration, self._reaction[1] - self.time)
        self._reaction = (name, self.time + duration)

    def joy(self, duration=1.6):
        """Kurz strahlen (^^, Laecheln, Schwanz wedelt)."""
        self.react("joy", duration)
        if self.weights[3] < 0.5 and self._gesture is None:
            self.start_gesture("wedeln", duration + 0.6)

    # -- Wange kneifen --
    def cheek_at(self, x, y, height):
        """Welche Wange ("L"/"R", Finjas Seite) liegt an diesem Bildpunkt (px, wie im letzten Bild)? Sonst None."""
        best, reach = None, PINCH_REACH_M * self.pixels_per_meter(height)
        for side, (px, py, visible) in self._cheek_px.items():
            dist = math.hypot(x - px, y - py)
            if visible and dist <= reach:
                best, reach = side, dist
        return best

    def pinch(self, side, x, y):
        """Wange festhalten. (x, y) = Griffpunkt im Bild; ab jetzt folgt sie dem cursor aus frame()."""
        if side not in self._cheek_px:
            return False
        px, py, _visible = self._cheek_px[side]
        self._pinch = (side, (x - px, y - py))
        self.pinch_strain = 0.0
        return True

    def release_pinch(self):
        """Loslassen: Die Wange flitscht zurueck und wackelt nach."""
        self._pinch = None
        self.pinch_strain = 0.0

    @property
    def pinched(self):
        """Die gerade festgehaltene Wange ("L"/"R") oder None."""
        return self._pinch[0] if self._pinch is not None else None

    def _advance_pinch(self, dt, cursor, model, width, height, ppm):
        if not self._cheeks:
            return
        head = self._idx["Head"]
        skin = self.pose.globals[head] @ np.linalg.inv(self.pose.rest_globals[head])
        turned = skin[:3, :3] / np.linalg.norm(skin[:3, :3], axis=0)
        for side, centre in self._cheeks.items():
            out = _unit((0.6 if side == "L" else -0.6, 0.0, 0.8))      # von der Wange nach aussen
            x, y = self._project((skin @ np.append(centre, 1.0))[:3], model, width, height)
            self._cheek_px[side] = (x, y, bool((model[:3, :3] @ turned @ out)[2] > 0.15 * np.linalg.norm(model[:3, 0])))
            if self._pinch is None or self._pinch[0] != side:
                self._snap_back(side, dt)
                continue
            if cursor is None:
                continue
            grab = self._pinch[1]
            want = np.array((cursor[0] - grab[0] - x, -(cursor[1] - grab[1] - y), 0.0)) / ppm
            self.pinch_strain = float(np.linalg.norm(want))
            free = PINCH_FREE * PINCH_MAX_M
            if self.pinch_strain > free:
                rest = PINCH_MAX_M - free
                want *= (free + rest * math.tanh((self.pinch_strain - free) / rest)) / self.pinch_strain
            pull = turned.T @ (model[:3, :3].T @ want)
            pull += out * max(0.0, PINCH_PUFF * float(np.linalg.norm(want)) - float(pull @ out))
            old = self._pull[side]
            self._pull[side] = _approach(old, pull, PINCH_RATE, dt)
            self._pull_vel[side] = np.zeros(3)

    def _snap_back(self, side, dt):
        """Gedaempfte Schwingung zurueck auf 0 (in kleinen Schritten, stabil auch bei wenigen Bildern/s)."""
        pull, speed = self._pull[side], self._pull_vel[side]
        if max(np.abs(pull).max(), np.abs(speed).max() / PINCH_SNAP[0]) < 1e-5:
            self._pull[side], self._pull_vel[side] = np.zeros(3), np.zeros(3)
            return
        omega, damping = PINCH_SNAP
        steps = max(1, math.ceil(dt * 240))
        for _ in range(steps):
            speed = speed - (omega * omega * pull + 2 * damping * omega * speed) * dt / steps
            pull = pull + speed * dt / steps
        self._pull[side], self._pull_vel[side] = pull, speed

    def _pinch_lean(self, dt):
        """Kopf und Oberkoerper geben zum Zug hin nach."""
        goal = np.zeros(2)
        if self._pinch is not None:
            goal = np.clip(self._pull[self._pinch[0]][:2] / PINCH_MAX_M, -1.0, 1.0)
        self._pull_lean = _approach(self._pull_lean, goal, PINCH_LEAN_RATE, dt)
        across, up = self._pull_lean * PINCH_LEAN
        if abs(across) + abs(up) < 1e-4:
            return
        for name, axis, angle in (("Spine02", _Z, -0.35 * across), ("neck", _Z, -0.35 * across),
                                  ("Head", _Z, -0.3 * across), ("Head", _Y, 0.5 * across), ("Head", _X, -0.5 * up)):
            if self._idx[name] >= 0:
                self.pose.rotate_world(self._idx[name], quat_axis_angle(axis, angle))

    def _expression(self):
        if self._pinch is not None:
            return EXPRESSIONS["pinched"]
        if self._reaction is not None and self.time < self._reaction[1]:
            return EXPRESSIONS[self._reaction[0]]
        self._reaction = None
        return EXPRESSIONS[self.mood]

    def _update_face(self, dt, mouth):
        sleep = _clamp(self.weights[3], 0.0, 1.0)
        if self._action_mouth > 1e-3:
            mouth = {**mouth, "A": max(float(mouth.get("A", 0.0)), self._action_mouth)}
        if self._action_pucker > 1e-3:
            mouth = {**mouth, "U": max(float(mouth.get("U", 0.0)), self._action_pucker)}
        talking = sum(_clamp(float(v), 0.0, 1.0) for v in mouth.values()) * (1.0 - sleep) > TALK_THRESHOLD
        self._talk = _approach(self._talk, 1.0 if talking else 0.0, TALK_ON_RATE if talking else TALK_OFF_RATE, dt)
        for key in self._mouth_keys:
            target = _clamp(float(mouth.get(key, 0.0)), 0.0, 1.0) * (1.0 - sleep)
            value = _approach(self.mouth.get(key, 0.0), target, MOUTH_RATE, dt)
            if value > 1e-3:
                self.mouth[key] = value
            else:
                self.mouth.pop(key, None)
        expression = self._expression()
        rate = REACTION_RATE if self._reaction is not None or self._pinch is not None else EXPRESSION_RATE
        for name in self.expr:
            self.expr[name] = _approach(self.expr[name], expression[name], rate, dt)
        wanted = {k: w * (1.0 - sleep) for k, w in expression["face"].items() if k in self._keys}
        fall = _clamp(self.weights[2], 0.0, 1.0)
        if fall > 0.05:
            rate = max(rate, REACTION_RATE)
            for key, weight in FALL_FACE.items():
                if key in self._keys:
                    wanted[key] = max(wanted.get(key, 0.0), weight * fall)
        for key in set(self.face) | set(wanted):
            value = _approach(self.face.get(key, 0.0), wanted.get(key, 0.0), rate, dt)
            if value > 1e-3:
                self.face[key] = value
            else:
                self.face.pop(key, None)

    def _face_weights(self):
        """Gesichts-Keys der Stimmung, wie sie gerendert werden (Joy weich, mund-oeffnende beim Sprechen weg).
        Sleepy und Blink zusammen schliessen die Augen nicht sauber: Beim Zugehen uebernimmt Blink allein."""
        weights = {}
        for key, value in self.face.items():
            if key == JOY_KEY:
                value = value * value * (3 - 2 * value)
            if key in self._mouth_open:
                value *= 1.0 - self._talk
            if key != JOY_KEY and self._lid_share.get(key, 0.0) > LID_SHARE_YIELD:
                value *= 1.0 - self._closing
            weights[key] = value
        return weights

    def _face_morphs(self):
        morphs = self._face_weights()
        morphs.update(self._lid_morphs())
        morphs.update(self.mouth)
        for side in self._cheeks:
            for axis, amount in enumerate(self._pull[side] / cheeks.PULL_UNIT_M):
                if abs(amount) > 1e-4:
                    morphs[cheeks.key(side, axis)] = float(amount)
        for side, keys in self._thigh_keys.items():
            bones = [self.pose.node(name) for name in ("Hips", *thigh_keys.BONES[side])]
            if min(bones) >= 0:
                morphs.update(thigh_keys.weights(keys, thigh_keys.angle(self.pose, *bones)))
        return morphs

    def _ear_pose(self):
        """Ohren haengen lassen (+) oder aufstellen (-) je nach Stimmung; nach den Federn, wie das Zucken."""
        angle = self.expr["ears"] * EAR_DROOP_MAX * (1.0 - _clamp(self.weights[3], 0.0, 1.0) * 0.5)
        if abs(angle) < 1e-3:
            return
        for name, side in (("Ear.L.01", 1.0), ("Ear.R.01", -1.0)):
            if self._idx[name] >= 0:
                self.pose.rotate_world(self._idx[name], quat_axis_angle(_Z, -side * angle))

    def _ear_twitch(self):
        if self._twitch is None and self.time >= self._next_twitch and self.weights[3] < 0.5:
            name = self.rng.choice(("Ear.L.01", "Ear.R.01"))
            self._twitch = (name, self.time, 1.0 if name == "Ear.L.01" else -1.0)
        if self._twitch is None:
            return
        name, start, side = self._twitch
        u = (self.time - start) / 0.3
        if u >= 1.0:
            self._twitch = None
            self._next_twitch = self.time + self.rng.uniform(3.0, 9.0)
            return
        self.pose.rotate_world(self._idx[name], quat_axis_angle(_Z, -side * 0.35 * math.sin(math.pi * u)))

    def _project(self, point, model, width, height):
        world = model @ np.append(point, 1.0)
        left, right, bottom, top = self.view_box(width, height)
        return ((world[0] - left) / (right - left) * width, (top - world[1]) / (top - bottom) * height)

    def close(self):
        self.renderer.close()
