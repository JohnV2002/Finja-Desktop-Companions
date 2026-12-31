"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  render3d.pose
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Skelett-Pose fuer Finja: Clips abspielen, ueberblenden, Federn und Blick live rechnen.

  New in v0.10.0:
    - Der Zeigefinger kann gestreckt bleiben, waehrend die anderen gebeugt sind (zeigen).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Skelett-Pose fuer Finja: Clips abspielen, ueberblenden, Federn und Blick live rechnen.

Koordinaten: glTF-Modellraum (Meter, +Y oben, +Z = Finjas Blickrichtung, +X = ihre linke Seite).
Alle Quaternionen im glTF-Format (x, y, z, w).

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


# --- Quaternion-/Matrix-Helfer ---------------------------------------------------------

def quat_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return np.array((aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw,
                     aw * bw - ax * bx - ay * by - az * bz))


def quat_axis_angle(axis, angle):
    axis = np.asarray(axis, np.float64)
    norm = np.linalg.norm(axis)
    if norm < 1e-12 or abs(angle) < 1e-12:
        return np.array((0.0, 0.0, 0.0, 1.0))
    s = math.sin(angle / 2) / norm
    return np.array((axis[0] * s, axis[1] * s, axis[2] * s, math.cos(angle / 2)))


def quat_to_mat3(q):
    x, y, z, w = q / max(np.linalg.norm(q), 1e-12)
    return np.array((
        (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
        (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
        (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)),
    ))


def mat3_to_quat(m):
    trace = m[0, 0] + m[1, 1] + m[2, 2]
    if trace > 0:
        s = math.sqrt(trace + 1.0) * 2
        q = ((m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, 0.25 * s)
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        q = (0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s)
    elif m[1, 1] > m[2, 2]:
        s = math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        q = ((m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s)
    else:
        s = math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        q = ((m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s, (m[1, 0] - m[0, 1]) / s)
    q = np.array(q)
    return q / np.linalg.norm(q)


def quat_between(a, b):
    """Kuerzeste Drehung, die Richtung a auf Richtung b dreht."""
    a = a / max(np.linalg.norm(a), 1e-12)
    b = b / max(np.linalg.norm(b), 1e-12)
    d = float(np.dot(a, b))
    if d > 1 - 1e-9:
        return np.array((0.0, 0.0, 0.0, 1.0))
    if d < -1 + 1e-9:
        ortho = np.cross(a, (1, 0, 0)) if abs(a[0]) < 0.9 else np.cross(a, (0, 1, 0))
        return quat_axis_angle(ortho, math.pi)
    c = np.cross(a, b)
    q = np.array((c[0], c[1], c[2], 1 + d))
    return q / np.linalg.norm(q)


def nlerp(a, b, t):
    if np.dot(a, b) < 0:
        b = -b
    q = a * (1 - t) + b * t
    return q / max(np.linalg.norm(q), 1e-12)


def trs(t, q, s):
    m = np.eye(4)
    m[:3, :3] = quat_to_mat3(q) * s
    m[:3, 3] = t
    return m


def trs_batch(t, q, s):
    """Wie trs, fuer viele Knoten auf einmal: (n, 3), (n, 4), (n, 3) -> (n, 4, 4)."""
    q = q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-12)
    x, y, z, w = q[:, 0], q[:, 1], q[:, 2], q[:, 3]
    m = np.zeros((len(q), 4, 4))
    m[:, 0, 0], m[:, 0, 1], m[:, 0, 2] = 1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)
    m[:, 1, 0], m[:, 1, 1], m[:, 1, 2] = 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)
    m[:, 2, 0], m[:, 2, 1], m[:, 2, 2] = 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)
    m[:, :3, :3] *= s[:, None, :]
    m[:, :3, 3] = t
    m[:, 3, 3] = 1.0
    return m


# --- Clips ---------------------------------------------------------------------------

def _key(values, j, loop):
    last = len(values) - 1
    if loop:   # ueber die Naht weiter (letzter Key = erster Key)
        if j < 0:
            j += last
        elif j > last:
            j -= last
    return values[min(max(j, 0), last)].astype(np.float64)


def _sample(channel, t):
    """Kubisch (Catmull-Rom) zwischen den Keys statt linear: Die Clips sind mit 30 Bildern/s gebacken und
    laufen oft langsamer. Linear bliebe die Geschwindigkeit dann mehrere Bilder gleich und spraenge an
    jedem Key -- sichtbares Mikroruckeln des ganzen Koerpers (und der Federn, die daran haengen)."""
    times, values = channel.times, channel.values
    if t <= times[0] or len(times) == 1:
        return values[0]
    if t >= times[-1]:
        return values[-1]
    i = int(np.searchsorted(times, t, side="right")) - 1
    if channel.step:
        return values[i]
    u = (t - times[i]) / max(times[i + 1] - times[i], 1e-9)
    loop = channel.loop   # Schleife: ueber die Naht weiter interpolieren
    p0, p1, p2, p3 = (_key(values, j, loop) for j in (i - 1, i, i + 1, i + 2))
    if channel.path == "rotation":   # alle auf dieselbe Halbkugel wie p1
        p0, p2 = (p if np.dot(p, p1) >= 0 else -p for p in (p0, p2))
        p3 = p3 if np.dot(p3, p2) >= 0 else -p3
    u2, u3 = u * u, u * u * u
    value = 0.5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2 + (3 * p1 - p0 - 3 * p2 + p3) * u3)
    if channel.path == "rotation":
        return value / max(np.linalg.norm(value), 1e-12)
    return value


def sample_clip(clip, t, T, R, S, skip=()):
    for channel in clip.channels:
        if channel.node in skip:
            continue
        value = np.asarray(_sample(channel, t), np.float64)
        if channel.path == "translation":
            T[channel.node] = value
        elif channel.path == "rotation":
            R[channel.node] = value / max(np.linalg.norm(value), 1e-12)
        else:
            S[channel.node] = value


# --- Federketten (Werte aus Finja-Final/Physik-Bones.md) ------------------------------

def _b2g(v):
    """Blender-Weltkoordinate -> glTF-Modellraum."""
    return np.array((v[0], v[2], -v[1]), np.float64)


SPRING_CHAINS = (
    # Bones (oben -> unten), Steifheit, Daempfung, max. Winkel, Kollision (Bone, Punkt, Normale in Blender-Welt),
    # Schwerkraft: 0 = folgt nur dem Koerper, 1 = haengt immer so wie im Stehen (Krawatte faellt beim Vorbeugen
    # vom Koerper weg nach unten statt an der Brust zu kleben).
    (("Tie.L.01", "Tie.L.02"), 0.09, 0.40, 40, ("Spine01", (0, -0.104, 0), (0, -1, 0)), 0.85),
    (("Tie.R.01", "Tie.R.02"), 0.09, 0.40, 40, ("Spine01", (0, -0.104, 0), (0, -1, 0)), 0.85),
    (("Collar.Back",), 0.20, 0.55, 18, ("Spine", (0, 0.071, 0), (0, 1, 0)), 0.4),
    (("Ear.L.01", "Ear.L.02"), 0.35, 0.60, 12, None, 0.0),
    (("Ear.R.01", "Ear.R.02"), 0.35, 0.60, 12, None, 0.0),
)
# Haar: Ketten werden ueber den Namen gefunden -- Bones "Hair.<Gruppe>.<NN>" (NN = 01, 02 ... von der Wurzel
# zur Spitze), so bekommt auch ein Mod-Modell wippende Haare, ohne Code. Werte je Gruppe ueber den laengsten
# passenden Namensanfang, sonst HAIR_SPRING_DEFAULT. Pony vorn ("Front.C") darf nicht ins Gesicht schwingen.
HAIR_PREFIX = "Hair."
HAIR_SPRINGS = {
    "Front.C": (0.24, 0.55, 8, ("Head", (0, -0.106, 0), (0, -1, 0)), 0.3),
    "Front": (0.16, 0.45, 14, None, 0.45),
    "Side": (0.12, 0.40, 18, None, 0.5),
    "Back": (0.11, 0.40, 18, None, 0.5),
}
HAIR_SPRING_DEFAULT = (0.14, 0.45, 14, None, 0.45)
SPRING_HZ = 60.0
# Finger: Bones "<Finger>.<L|R>.<01-03>" (01 = Grundglied). Vertrag fuer Mod-Modelle: lokale +X-Drehung beugt
# den Finger zur Handflaeche (Roll entsprechend gesetzt). Volle Beugung je Glied in Grad bei amount = 1:
FINGERS = ("Thumb", "Index", "Middle", "Ring", "Little")
FINGER_CURL_DEG = {"Thumb": (15.0, 35.0, 50.0), "default": (70.0, 90.0, 65.0)}


class _SpringBone:
    __slots__ = ("node", "rest_dir", "length", "cur", "prev", "hang")

    def __init__(self, node, rest_dir, length, hang):
        self.node, self.rest_dir, self.length, self.hang = node, rest_dir, length, hang
        self.cur = self.prev = None


class _SpringChain:
    def __init__(self, bones, stiffness, drag, max_angle, collider, gravity=0.0):
        self.bones, self.stiffness, self.drag = bones, stiffness, drag
        self.max_angle = math.radians(max_angle)
        self.collider = collider  # (node, point_local, normal_local) oder None
        self.gravity = gravity    # 0..1: so stark zieht es den Bone in seine Haengerichtung aus dem Stehen


# --- Pose ---------------------------------------------------------------------------

EYE_YAW_MAX = math.radians(2.4)
EYE_UP_MAX = math.radians(1.5)
EYE_DOWN_MAX = math.radians(1.2)


class Pose:
    def __init__(self, model):
        self.model = model
        n = len(model.nodes)
        self.rest_T = np.array([node.translation for node in model.nodes])
        self.rest_R = np.array([node.rotation for node in model.nodes])
        self.rest_S = np.array([node.scale for node in model.nodes])
        self.T, self.R, self.S = self.rest_T.copy(), self.rest_R.copy(), self.rest_S.copy()
        self.order = []
        stack = list(reversed(model.roots))
        while stack:
            index = stack.pop()
            self.order.append(index)
            stack.extend(reversed(model.nodes[index].children))
        self.parent = np.array([node.parent for node in model.nodes])
        self.globals = np.tile(np.eye(4), (n, 1, 1))
        self.compute_globals()
        self.rest_globals = self.globals.copy()
        self.by_name = {node.name: i for i, node in enumerate(model.nodes)}
        self._build_springs()
        self.fingers = {side: [(self.node("%s.%s.%02d" % (f, side, k + 1)),
                                FINGER_CURL_DEG.get(f, FINGER_CURL_DEG["default"])[k], f == "Index")
                               for f in FINGERS for k in range(3) if self.node("%s.%s.%02d" % (f, side, k + 1)) >= 0]
                        for side in ("L", "R")}
        self.root_offset = np.zeros(3)
        self._spring_step = 1.0   # Laenge des letzten Feder-Teilschritts in 1/SPRING_HZ

    # -- Hierarchie --
    def compute_globals(self, start=None):
        nodes = self.order if start is None else self._subtree(start)
        locals_ = trs_batch(self.T[nodes], self.R[nodes], self.S[nodes])
        globals_, parents = self.globals, self.parent
        for local, index in zip(locals_, nodes):
            parent = parents[index]
            globals_[index] = local if parent < 0 else globals_[parent] @ local

    def _subtree(self, start):
        out, stack = [], [start]
        while stack:
            index = stack.pop()
            out.append(index)
            stack.extend(self.model.nodes[index].children)
        return out

    def node(self, name):
        return self.by_name.get(name, -1)

    def reset(self):
        self.T[:], self.R[:], self.S[:] = self.rest_T, self.rest_R, self.rest_S

    def rotate_world(self, index, q_world):
        """Dreht einen Knoten um Achsen des Modellraums (um seinen eigenen Ursprung)."""
        if index < 0:
            return
        parent = self.parent[index]
        if parent >= 0:
            pm = self.globals[parent][:3, :3]
            pm = pm / np.linalg.norm(pm, axis=0)
            pq = mat3_to_quat(pm)
            pq_inv = pq * np.array((-1, -1, -1, 1))
            q_local = quat_mul(quat_mul(pq_inv, q_world), pq)
        else:
            q_local = q_world
        self.R[index] = quat_mul(q_local, self.R[index])
        self.compute_globals(index)

    # -- Clips --
    def blend_clips(self, layers, skip=()):
        """layers: Liste (clip, zeit, gewicht); clip None = Ruhepose. Leere Liste = Ruhepose."""
        self.reset()
        total = sum(w for _, _, w in layers if w > 0)
        if total <= 0:
            return
        first = True
        acc_w = 0.0
        for clip, t, w in layers:
            if w <= 0:
                continue
            T, R, S = self.rest_T.copy(), self.rest_R.copy(), self.rest_S.copy()
            if clip is not None:
                sample_clip(clip, t, T, R, S, skip)
            if first:
                self.T, self.R, self.S = T, R, S
                acc_w, first = w, False
                continue
            acc_w += w
            u = w / acc_w
            self.T = self.T * (1 - u) + T * u
            self.S = self.S * (1 - u) + S * u
            for i in range(len(self.R)):
                self.R[i] = nlerp(self.R[i], R[i], u)

    def curl_fingers(self, side, amount, point=0.0):
        """Beugt alle Finger einer Hand (side "L"/"R"): 0 = gestreckt (Ruhepose), 1 = Faust.
        point 0..1 streckt den Zeigefinger wieder (1 = zeigt gerade, egal wie weit die anderen gebeugt sind).
        Nach blend_clips und vor compute_globals aufrufen; ohne Finger-Bones passiert nichts."""
        if amount <= 1e-4:
            return
        for node, degrees, index in self.fingers.get(side, ()):
            bend = amount * (1.0 - point) if index else amount
            q = quat_axis_angle((1.0, 0.0, 0.0), math.radians(degrees) * bend)
            self.R[node] = quat_mul(self.R[node], q)

    # -- Federn --
    def _hair_chains(self):
        """(Bone-Namen, Steifheit, Daempfung, max. Winkel, Kollision, Schwerkraft) fuer alle Hair.<Gruppe>.<NN>-Ketten."""
        groups = {}
        for name in self.by_name:
            if not name.startswith(HAIR_PREFIX):
                continue
            group, _, number = name[len(HAIR_PREFIX):].rpartition(".")
            if group and number.isdigit():
                groups.setdefault(group, []).append((int(number), name))
        chains = []
        for group, members in sorted(groups.items()):
            key = max((k for k in HAIR_SPRINGS if group == k or group.startswith(k + ".")), key=len, default=None)
            params = HAIR_SPRINGS[key] if key else HAIR_SPRING_DEFAULT
            chains.append((tuple(name for _, name in sorted(members)),) + params)
        return chains

    def _build_springs(self):
        self.springs = []
        self.spring_nodes = set()
        for names, stiffness, drag, max_angle, collider, gravity in SPRING_CHAINS + tuple(self._hair_chains()):
            bones = []
            for name in names:
                index = self.node(name)
                if index < 0:
                    bones = []
                    break
                children = self.model.nodes[index].children
                if children:
                    child_t = self.rest_T[children[0]]
                    length = float(np.linalg.norm(child_t))
                    rest_dir = child_t / max(length, 1e-9)
                else:
                    length, rest_dir = 0.05, np.array((0.0, 1.0, 0.0))
                hang = self.rest_globals[index][:3, :3] @ rest_dir     # Richtung im Stehen (Modellraum)
                hang = hang / max(float(np.linalg.norm(hang)), 1e-9)
                bones.append(_SpringBone(index, rest_dir, max(length, 0.01), hang))
            if not bones:
                continue
            col = None
            if collider is not None:
                cnode = self.node(collider[0])
                if cnode >= 0:
                    inv = np.linalg.inv(self.rest_globals[cnode])
                    p = inv @ np.append(_b2g(collider[1]), 1.0)
                    nrm = inv[:3, :3] @ _b2g(collider[2])
                    col = (cnode, p[:3], nrm / np.linalg.norm(nrm))
            self.springs.append(_SpringChain(bones, stiffness, drag, max_angle, col, gravity))
            self.spring_nodes.update(b.node for b in bones)
        # Ebenen: alle 1. Bones aller Ketten, dann alle 2. ... -- je Ebene wird gemeinsam (vektorisiert) gerechnet
        self._levels = []
        for k in range(max((len(c.bones) for c in self.springs), default=0)):
            items = [(c, c.bones[k]) for c in self.springs if len(c.bones) > k]
            self._levels.append(dict(
                items=items, nodes=np.array([b.node for _, b in items]),
                rest_dir=np.array([b.rest_dir for _, b in items], np.float64),
                length=np.array([b.length for _, b in items], np.float64),
                stiff=np.array([c.stiffness for c, _ in items], np.float64)[:, None],
                keep=np.array([1.0 - c.drag for c, _ in items], np.float64)[:, None],
                cos_max=np.cos([c.max_angle for c, _ in items])[:, None],
                sin_max=np.sin([c.max_angle for c, _ in items])[:, None],
                hang=np.array([b.hang for _, b in items], np.float64),
                grav=np.array([c.gravity for c, _ in items], np.float64)[:, None],
                planes=[i for i, (c, _) in enumerate(items) if c.collider is not None]))
        # Ketten mit Nicht-Feder-Knoten darunter: deren Globale nach dem Drehen nachrechnen
        self._spring_fixups = [c.bones[0].node for c in self.springs
                               if any(n not in self.spring_nodes for n in self._subtree(c.bones[0].node))]

    def turn_springs(self, angle):
        """Die Figur hat sich um angle (rad) um die Hochachse gedreht: Federn behalten ihre Lage im Raum,
        schwingen also nach (Haare beim Umdrehen)."""
        if not angle:
            return
        rot = quat_to_mat3(quat_axis_angle((0.0, 1.0, 0.0), -angle))
        for chain in self.springs:
            for bone in chain.bones:
                if bone.cur is not None:
                    bone.cur = rot @ (bone.cur - self.root_offset) + self.root_offset
                    bone.prev = rot @ (bone.prev - self.root_offset) + self.root_offset
        for lv in self._levels:
            if lv.get("last_head") is not None:
                lv["last_head"] = (lv["last_head"] - self.root_offset) @ rot.T + self.root_offset
                lv["last_dir"] = lv["last_dir"] @ rot.T

    def reset_springs(self):
        for chain in self.springs:
            for bone in chain.bones:
                bone.cur = bone.prev = None
        for lv in self._levels:
            lv["last_head"] = lv["last_dir"] = None

    def simulate_springs(self, dt):
        """Federn ab der aktuellen (animierten) Pose rechnen. Spring-Bones starten aus der Ruhelage.
        Alle Ketten werden ebenenweise zusammen gerechnet (Feder-Schritt wie in Physik-Bones.md, 60 Hz).

        Jedes Bild rechnet genau dt: n gleich lange Teilschritte (<= 1/60 s), Steifheit/Daempfung und
        Schwung auf die Teilschritt-Laenge umgerechnet (zeitkorrigiertes Verlet). Kopf und Zielrichtung
        gleiten dabei vom letzten zum jetzigen Bild, statt im ersten Teilschritt zu springen. So haengen
        die Federn am Ende genau an der aktuellen Pose -- kein Nachziehen und Zurueckschnappen beim Laufen."""
        for chain in self.springs:
            for bone in chain.bones:
                self.R[bone.node] = self.rest_R[bone.node]
        self.compute_globals()
        if dt <= 0:
            for start in self._spring_fixups:
                self.compute_globals(start)
            return
        steps = min(8, max(1, math.ceil(dt * SPRING_HZ - 1e-6)))
        step = dt * SPRING_HZ / steps                 # Teilschritt in 1/60 s (<= 1)
        carry0 = step / self._spring_step             # Schwung auf neue Schrittlaenge umrechnen
        self._spring_step = step
        for depth, lv in enumerate(self._levels):
            nodes, items = lv["nodes"], lv["items"]
            if depth:
                for n in nodes:   # Eltern (vorige Ebene) sind schon gedreht
                    self.globals[n] = self.globals[self.parent[n]] @ trs(self.T[n], self.R[n], self.S[n])
            G = self.globals[nodes]
            head = G[:, :3, 3] + self.root_offset
            posed = _norm_rows(np.einsum("kij,kj->ki", G[:, :3, :3], lv["rest_dir"]))
            tdir = posed
            if lv["grav"].any():
                # Ziel zur Haengerichtung aus dem Stehen ziehen: beugt sie sich vor, faellt die Krawatte nach unten
                pulled = posed + lv["grav"] * (lv["hang"] - posed)
                size = np.linalg.norm(pulled, axis=1, keepdims=True)
                tdir = np.where(size > 0.1, pulled / np.maximum(size, 1e-12), lv["hang"])
            length = lv["length"][:, None]
            carry = carry0
            last_head = head if lv.get("last_head") is None else lv["last_head"]
            last_dir = tdir if lv.get("last_dir") is None else lv["last_dir"]
            target = head + tdir * length
            cur = np.array([t if b.cur is None else b.cur for (_, b), t in zip(items, target)])
            prev = np.array([t if b.prev is None else b.prev for (_, b), t in zip(items, target)])
            keep = lv["keep"] ** step
            stiff = 1.0 - (1.0 - lv["stiff"]) ** step
            plane_p = plane_n = None
            if lv["planes"]:
                plane_p, plane_n = np.zeros_like(head), np.zeros_like(head)
                for i in lv["planes"]:
                    cnode, p_local, n_local = items[i][0].collider
                    g = self.globals[cnode]
                    plane_p[i] = (g @ np.append(p_local, 1.0))[:3] + self.root_offset
                    plane_n[i] = _norm(g[:3, :3] @ n_local)
                has_plane = np.zeros(len(items), bool); has_plane[lv["planes"]] = True
            for s in range(steps):
                u = (s + 1) / steps
                head_s = last_head + (head - last_head) * u
                dir_s = _norm_rows(last_dir + (tdir - last_dir) * u)
                target_s = head_s + dir_s * length
                nxt = cur + (cur - prev) * (keep * carry) + (target_s - cur) * stiff
                carry = 1.0
                d = _norm_rows(nxt - head_s)
                cos = np.clip(np.einsum("ki,ki->k", d, dir_s), -1.0, 1.0)[:, None]
                over = cos < lv["cos_max"]
                if over.any():   # auf max. Winkel um die Zielrichtung begrenzen
                    perp = d - dir_s * cos
                    size = np.linalg.norm(perp, axis=1, keepdims=True)
                    limited = np.where(size > 1e-9, dir_s * lv["cos_max"] + perp / np.maximum(size, 1e-12) * lv["sin_max"], dir_s)
                    d = np.where(over, limited, d)
                nxt = head_s + d * length
                if plane_p is not None:
                    plane_s = plane_p - (head - head_s)
                    depth_p = np.einsum("ki,ki->k", nxt - plane_s, plane_n)[:, None]
                    hit = has_plane[:, None] & (depth_p < 0)
                    if hit.any():
                        pushed = head_s + _norm_rows(nxt - plane_n * depth_p - head_s) * length
                        nxt = np.where(hit, pushed, nxt)
                prev, cur = cur, nxt
            lv["last_head"], lv["last_dir"] = head, tdir
            for i, (_, bone) in enumerate(items):
                bone.prev, bone.cur = prev[i].copy(), cur[i].copy()
            # Bone von der Ziel- auf die simulierte Richtung drehen (um den eigenen Ursprung)
            rot = _rotations_between(posed, cur - head)
            G[:, :3, :3] = rot @ G[:, :3, :3]
            self.globals[nodes] = G
            for i, n in enumerate(nodes):
                local = np.linalg.inv(self.globals[self.parent[n]][:3, :3]) @ G[i, :3, :3] / self.S[n]
                self.R[n] = mat3_to_quat(local)
        for start in self._spring_fixups:
            self.compute_globals(start)

    # -- Blick --
    def look(self, head_yaw, head_pitch, eye_yaw, eye_pitch):
        """Kopf und Augen drehen (Bogenmass, + yaw = zu ihrer Linken, + pitch = nach oben)."""
        for name, share in (("neck", 0.35), ("Head", 0.65)):
            index = self.node(name)
            if index >= 0 and (head_yaw or head_pitch):
                q = quat_mul(quat_axis_angle((0, 1, 0), head_yaw * share), quat_axis_angle((1, 0, 0), -head_pitch * share))
                self.rotate_world(index, q)
        eye_yaw = max(-EYE_YAW_MAX, min(EYE_YAW_MAX, eye_yaw))
        eye_pitch = max(-EYE_DOWN_MAX, min(EYE_UP_MAX, eye_pitch))
        for name in ("Eye.L", "Eye.R"):
            index = self.node(name)
            if index < 0:
                continue
            self.R[index] = self.rest_R[index]
            self.compute_globals(index)
            head = self.globals[self.node("Head")][:3, :3] if self.node("Head") >= 0 else np.eye(3)
            head = head / np.linalg.norm(head, axis=0)
            up, side = head @ np.array((0, 1, 0)), head @ np.array((1, 0, 0))
            q = quat_mul(quat_axis_angle(up, eye_yaw), quat_axis_angle(side, -eye_pitch))
            self.rotate_world(index, q)

    def joint_matrices(self):
        joints = self.model.skin_joints
        return np.einsum("nij,njk->nik", self.globals[joints], self.model.inverse_bind)


def _norm(v):
    return v / max(np.linalg.norm(v), 1e-12)


def _norm_rows(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)


def _rotations_between(a, b):
    """Drehmatrizen (k, 3, 3), die jede Richtung a[k] auf b[k] drehen (kuerzester Weg, wie quat_between)."""
    a, b = _norm_rows(a), _norm_rows(b)
    v = np.cross(a, b)
    c = np.einsum("ki,ki->k", a, b)
    vx = np.zeros((len(a), 3, 3))
    vx[:, 0, 1], vx[:, 0, 2], vx[:, 1, 2] = -v[:, 2], v[:, 1], -v[:, 0]
    vx[:, 1, 0], vx[:, 2, 0], vx[:, 2, 1] = v[:, 2], -v[:, 1], v[:, 0]
    rot = np.eye(3) + vx + vx @ vx / np.maximum(1.0 + c, 1e-9)[:, None, None]
    flip = c < -1.0 + 1e-9    # Gegenrichtung: 180 Grad um eine senkrechte Achse
    for k in np.nonzero(flip)[0]:
        rot[k] = quat_to_mat3(quat_between(a[k], b[k]))
    return rot


def _clamp_dir(d, ref, max_angle):
    cos = float(np.clip(np.dot(d, ref), -1, 1))
    angle = math.acos(cos)
    if angle <= max_angle:
        return d
    axis = np.cross(ref, d)
    if np.linalg.norm(axis) < 1e-9:
        return ref
    return quat_to_mat3(quat_axis_angle(axis, max_angle)) @ ref
