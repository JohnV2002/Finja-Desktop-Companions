"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_bored
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Langeweile: Seufzen, Kicken, Steinchen, Bildrand, Idle-Geste und Sprueche.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Langeweile: Seufzen, Kicken, Steinchen, Bildrand, Idle-Geste und Sprueche.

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
fin.set_mood("bored")
ANIM = V.BORED_ANIMATION
STEP = 1 / 30
A, B, C = (fin.phase_seconds(ANIM, p) for p in "ABC")
KICK_S = 6.48                    # in B: ab hier rollt das Steinchen


def tick(direction, size=64):
    return fin.frame(STEP, "idle", direction, (size, size))


def shoe(side):
    """(Punkte, Gelenk je Punkt) des Schuhs dieser Seite in der Ruhepose."""
    names = [fin.model.nodes[n].name for n in fin.model.skin_joints]
    joints = [names.index(side + bone) for bone in ("Foot", "ToeBase")]
    points, owner = [], []
    for mesh in fin.model.meshes:
        for p in mesh:
            keep = (np.isin(p.joints.astype(int), joints) * p.weights).sum(axis=1) > 0.9
            points.append(p.positions[keep])
            owner.append(p.joints[keep].astype(int)[np.arange(keep.sum()), p.weights[keep].argmax(axis=1)])
    points = np.concatenate(points)
    return np.c_[points, np.ones(len(points))], np.concatenate(owner)


def posed(part):
    points, owner = part
    return np.einsum("nij,nj->ni", fin.pose.joint_matrices()[owner], points)[:, :3]


def head_pitch():
    """Wie tief der Kopf haengt (Grad, + = nach unten)."""
    head = fin.pose.node("Head")
    front = (fin.pose.globals[head] @ np.linalg.inv(fin.pose.rest_globals[head]))[:3, 2]
    return float(np.degrees(np.arcsin(-front[1] / np.linalg.norm(front))))


for direction, label in ((1, "rechts"), (-1, "links")):
    kick, stand = (shoe("Left"), shoe("Right")) if direction == 1 else (shoe("Right"), shoe("Left"))
    fin.stop()
    for _ in range(60):
        tick(direction)
    fin.play(ANIM)
    standing, low, pitch, stone, gap, edge, puffs, early = [], [], [], [], [], 0, [], 0
    for i in range(int((A + B + C) / STEP) + 60):
        now = i * STEP
        if now >= A + B + 0.3 and not fin.finishing:
            fin.finish(ANIM)
        big = i % 5 == 0
        image = tick(direction, 200 if big else 64)
        if big:
            raw = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
            alpha = raw[:, 3:4 * image.width():4]
            edge = max(edge, alpha[0].max(), alpha[-1].max(), alpha[:, 0].max(), alpha[:, -1].max())
        b = now + STEP - A
        if not 0 <= b <= B:
            early += bool(fin._held_props())
            continue
        standing.append(posed(stand).mean(axis=0))
        moving = posed(kick)
        low.append(moving[:, 1].min())
        pitch.append((b, head_pitch()))
        puffs.append((b, fin._action_pucker))
        for _handle, parts in fin._held_props():
            m = parts[0][1]
            stone.append((b, (fin.model_matrix() @ m)[0, 3] * direction))
            if KICK_S - 0.15 < b < KICK_S + 0.12:
                gap.append(np.linalg.norm(moving - m[:3, 3], axis=1).min())
    slide = float(np.ptp(np.array(standing), axis=0).max())
    up = min(p for t, p in pitch if t < 1.0)
    down = max(p for t, p in pitch if 1.4 < t < 2.4)
    info(f"{label}: Standfuss (mm)", round(slide * 1000, 1), "Schuh unter dem Boden (mm)", round(-min(low) * 1000, 1),
         "Kopf (Grad)", round(up), round(down), "Schuh-Steinchen (mm)", round(min(gap) * 1000))
    check(f"Seufzen ({label}): erst Luft holen, dann sackt sie zusammen", up < -8 and down > 20, (up, down))
    check(f"Seufzen ({label}): pustet dabei zweimal", max(p for t, p in puffs if t < 3) > 0.6
          and max(p for t, p in puffs if t > 8.5) > 0.6 and max(p for t, p in puffs if 3 < t < 8.5) < 0.05)
    check(f"Kicken ({label}): der andere Fuss bleibt stehen", slide < 0.005, round(slide, 4))
    check(f"Kicken ({label}): Schuh taucht nicht in den Boden", min(low) > -0.015, round(float(min(low)), 3))
    before = [x for t, x in stone if t < KICK_S - 0.05]
    after = [x for t, x in stone if t > KICK_S]
    check(f"Steinchen ({label}): liegt still, bis der Fuss es trifft", np.ptp(before) < 0.005 and min(gap) < 0.035,
          (np.ptp(before), min(gap)))
    check(f"Steinchen ({label}): rollt in Blickrichtung weg", after[-1] - after[0] > 0.4
          and min(np.diff(after)) > -0.004, (after[0], after[-1]))
    check(f"Steinchen ({label}): ist nur in B zu sehen", early == 0 and stone[-1][0] < B - 1, (early, stone[-1][0]))
    check(f"Langeweile ({label}): nichts wird am Rand abgeschnitten", edge < 40, edge)
    check(f"Langeweile ({label}): danach ist sie wieder frei", fin.action is None, fin.action)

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
V.BORED_LINE_CHANCE = 1.0
real, seen = random.choices, {}


def pick(name):
    """Idle-Geste bei dieser Laune starten; Langeweile gewinnt, wenn sie zur Wahl steht. Rueckgabe: Gewichte."""
    mood[0], f.current_state, f._scene = name, V.STATE_IDLE_SAFE_LOOP, None
    fin.stop()
    seen.clear()
    said.clear()
    random.choices = lambda options, weights: (seen.update({o[0]: w for o, w in zip(options, weights)})
                                               or [o for o in options if o[0] == ANIM] or options[:1])
    try:
        f._try_idle_animation()
    finally:
        random.choices = real
    return dict(seen)


weights = {name: pick(name) for name in ("happy", "ill", "tired", "normal")}
check("nicht gelangweilt: kein Spruch", not said, said)
weights["bored"] = pick("bored")
chance = {name: w.get(ANIM, 0.0) for name, w in weights.items()}
check("Idle: vor allem bei Langeweile, nie gluecklich, krank oder muede",
      chance["bored"] > 3 * chance["normal"] > 0 and not chance["happy"] and not chance["ill"] and not chance["tired"], chance)
check("bei Langeweile die haeufigste Geste oder gleichauf", chance["bored"] == max(weights["bored"].values()), weights["bored"])
check("gelangweilt: Spruch dazu", said == ["bored"] and f._scene["id"] == ANIM, said)
check("Sprueche gibt es auf Deutsch und Englisch",
      pet_dialogue.LINES.get("bored") and len(pet_dialogue.LINES["bored"]) == len(pet_dialogue.LINES_EN["bored"]))


def step(_i):
    f._advance_scene()
    tick(1)
    return f._scene is not None


ticks = H.realtime(int((A + B + C + 3) * 30), step)
check("Szene laeuft genau einmal ganz durch und endet im Idle", abs(ticks / 30 - (A + B + C)) < 0.4
      and f.current_state == V.STATE_IDLE_SAFE_LOOP, round(ticks / 30, 1))
fin.close()
H.finish()
