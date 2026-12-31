"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_hug_knees
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Knie umarmen: Fuesse, Kuscheldecke, Haende, Schweife, Bildrand, Idle-Geste und Sprueche.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Knie umarmen: Fuesse, Kuscheldecke, Haende, Schweife, Bildrand, Idle-Geste und Sprueche.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import _harness as H
from _harness import check, info

import random
from types import SimpleNamespace

import numpy as np
from PySide6.QtWidgets import QApplication
app = QApplication([])

import mod_loader
import pet_dialogue
import ui_text
import vpet_app as V

H.fake_clock(V)
reg = mod_loader.load_mods()
ui_text.install(reg, "de")
fin = H.finja3d(reg, 256)
fin.set_props(reg.props())
ANIM = V.HUG_KNEES_ANIMATION
STEP = 1 / 30
A, B, C = (fin.phase_seconds(ANIM, p) for p in "ABC")
LIFT_S = (1.45, 1.8)             # dazwischen huepfen die Fuesse beim Hinplumpsen kurz hoch
NAMES = np.array([fin.model.nodes[n].name for n in fin.model.skin_joints])


def tick(direction, size=64):
    return fin.frame(STEP, "idle", direction, (size, size))


def skin(*bones):
    """Hautpunkte, die vor allem an diesen Knochen haengen: [(Gelenke, Gewichte, Punkte)]."""
    out = []
    for mesh in fin.model.meshes:
        for p in mesh:
            joints = p.joints.astype(int)
            owner = NAMES[joints[np.arange(len(joints)), p.weights.argmax(axis=1)]]
            keep = np.isin(owner, bones)
            if keep.any():
                out.append((joints[keep], p.weights[keep], np.c_[p.positions[keep], np.ones(keep.sum())]))
    return out


def posed(part):
    m = fin.pose.joint_matrices()
    return np.concatenate([sum(w[:, k, None] * np.einsum("nij,nj->ni", m[j[:, k]], x) for k in range(4))
                           for j, w, x in part])[:, :3]


def blanket():
    """Sichtbare Decken-Stufen: (Nummern, Ecken im Modellraum)."""
    names, points = [], []
    for _handle, parts in fin._held_props():
        for i, m in parts:
            names.append(i)
            points.append((np.c_[REST[i], np.ones(len(REST[i]))] @ m.T)[:, :3])
    return names, points


CLOTH = fin.prop_model("knee_blanket")
REST = {i: np.concatenate([p.positions for p in CLOTH.model.meshes[CLOTH.model.nodes[part.node].mesh]])
        for i, part in enumerate(CLOTH.parts)}
feet = {s: skin(s + "Foot", s + "ToeBase") for s in ("Left", "Right")}
thighs = skin("LeftUpLeg", "RightUpLeg")
tails = skin(*[n for n in NAMES if n.startswith("Schwanz")])

for direction, label in ((1, "rechts"), (-1, "links")):
    fin.stop()
    for _ in range(60):
        tick(direction)
    ground = min(posed(feet[s])[:, 1].min() for s in feet)
    fin.play(ANIM)
    sole, bare, many, hands, tail, lids, edge, last, pierced = [], [], 0, [], [], [], 0, None, []
    for i in range(int((A + B + C) / STEP) + 60):
        now = i * STEP
        if now >= A + B and not fin.finishing:
            fin.finish(ANIM)
        big = i % 6 == 0
        image = tick(direction, 200 if big else 64)
        t = now + STEP
        if big:
            raw = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
            alpha = raw[:, 3:4 * image.width():4]
            edge = max(edge, alpha[0].max(), alpha[:, 0].max(), alpha[:, -1].max())
        if fin.action != ANIM or t > A + B + C - 0.05:
            continue
        back = A + B + C - t                                 # C laeuft rueckwaerts
        quiet = A < t < A + B
        if quiet and i % 6:
            continue
        for s in feet:
            sole.append((t, posed(feet[s])[:, 1].min() - ground))
        names, points = blanket()
        many = max(many, len(names))
        # Sobald die Hueften sinken, muss die Decke die Oberschenkel nach vorn verdecken.
        hips = float(fin.pose.globals[fin.pose.node("Hips")][1, 3])
        if hips < 0.72:
            if not names:
                bare.append((round(t, 2), "keine Decke"))
                continue
            leg, cloth = posed(thighs), points[0]
            out = max(leg[:, 2].max() - cloth[:, 2].max(), leg[:, 1].max() - cloth[:, 1].max())
            if out > 0:
                bare.append((round(t, 2), round(float(out), 3)))
        if quiet and points:
            # Der Saum muss vorn ueber die Schuhe gehen: kein Stoff in Hoehe der Schuhe, wo ein Schuh ist
            shoe, cloth = np.concatenate([posed(feet[s]) for s in feet]), points[0]
            front = cloth[(cloth[:, 2] > shoe[:, 2].mean() - .02) & (np.abs(cloth[:, 0]) < np.abs(shoe[:, 0]).max() - .01)]
            if len(front) and front[:, 1].min() < shoe[shoe[:, 2] < front[:, 2].max() + .01][:, 1].max() - .012:
                pierced.append((round(t, 2), round(float(front[:, 1].min()), 3)))
        if quiet:
            lids.append(fin._action_lids)
            tail.append(posed(tails)[:, 1].min() - ground)
            hands.append([float(np.linalg.norm(points[0] - np.asarray(
                (fin.pose.globals[node] @ frame)[:3, 3]), axis=1).min()) for node, frame in fin._palms.values()])
    check(f"Schuhe ({label}): stechen nicht durch die Decke", not pierced, pierced[:4])
    stand = [y for t, y in sole if not LIFT_S[0] < t < LIFT_S[1] and not A + B + 0.7 < t < A + B + 1.2]
    hands = np.array(hands)
    info(f"{label}: Sohle (mm)", round(min(stand) * 1000), round(max(stand) * 1000),
         "Hand-Decke (mm)", round(hands.min() * 1000), round(hands.max() * 1000),
         "Schweif unter dem Boden (mm)", round(-min(tail) * 1000), "Rand", edge)
    check(f"Fuesse ({label}): bleiben beim Hinsetzen und Aufstehen auf dem Boden",
          min(stand) > -0.015 and max(stand) < 0.02, (round(float(min(stand)), 3), round(float(max(stand)), 3)))
    check(f"Decke ({label}): verdeckt Rock und Oberschenkel, solange sie nicht steht", not bare, bare[:5])
    check(f"Decke ({label}): immer nur eine Stufe zu sehen", many == 1, many)
    check(f"Umarmung ({label}): beide Haende liegen auf der Decke", hands.max() < 0.045, round(float(hands.max()), 3))
    check(f"Schweife ({label}): sinken im Sitzen nicht in den Boden", min(tail) > -0.022, round(float(min(tail)), 3))
    check(f"Kuscheln ({label}): zwischendurch macht sie die Augen zu", max(lids) > 0.95 and min(lids) < 0.05,
          (min(lids), max(lids)))
    check(f"Knie umarmen ({label}): nichts wird am Rand abgeschnitten", edge < 40, edge)
    check(f"Knie umarmen ({label}): danach ist sie wieder frei", fin.action is None, fin.action)

# --- In der App ---
Window = H.window_class("_play_scene", "_advance_scene", "_end_scene", "_try_idle_animation")
f = Window()
f.brain_timer, f.action_timer, f.logic = H.Timer(), H.Timer(), H.Logic()
f.finja3d = fin
f._set_animation = lambda key: None
f._react_3d = lambda *args: None
said = []
f._bubble_event = said.append
f.stats = SimpleNamespace(feeling=50, now_work=None)
mood = ["normal"]
f._mood_3d = lambda: mood[0]
V.IDLE_ANIM_CHANCE = 1.0
V.HUG_KNEES_LINE_CHANCE = 1.0
real, seen = random.choices, {}


def pick(name):
    """Idle-Geste bei dieser Laune starten; das Knieumarmen gewinnt immer. Rueckgabe: Anteil an allen Gewichten."""
    mood[0], f.current_state, f._scene = name, V.STATE_IDLE_SAFE_LOOP, None
    fin.stop()
    seen.clear()
    random.choices = lambda options, weights: (seen.update({o[0]: w for o, w in zip(options, weights)})
                                               or [o for o in options if o[0] == ANIM] or options[:1])
    try:
        f._try_idle_animation()
    finally:
        random.choices = real
    return seen.get(ANIM, 0.0) / sum(seen.values())


share = {name: pick(name) for name in ("happy", "normal", "bored", "tired", "ill", "sad")}
info("Anteil an den Idle-Gesten", {k: round(v, 2) for k, v in share.items()})
check("Idle: selten gluecklich, oefter traurig, muede oder krank",
      0 < share["happy"] < share["normal"] < min(share["sad"], share["tired"], share["ill"]), share)
check("Spruch dazu", said and set(said) == {"hug_knees"} and f._scene["id"] == ANIM, said)
check("Sprueche gibt es auf Deutsch und Englisch",
      pet_dialogue.LINES.get("hug_knees")
      and len(pet_dialogue.LINES["hug_knees"]) == len(pet_dialogue.LINES_EN["hug_knees"]))


def step(_i):
    f._advance_scene()
    tick(1)
    return f._scene is not None


ticks = H.realtime(int((A + B + C + 3) * 30), step)
check("Szene laeuft genau einmal ganz durch und endet im Idle", abs(ticks / 30 - (A + B + C)) < 0.4
      and f.current_state == V.STATE_IDLE_SAFE_LOOP, round(ticks / 30, 1))
fin.close()
H.finish()
