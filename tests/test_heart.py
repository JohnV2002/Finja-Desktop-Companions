"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_heart
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Herz malen: Linie am Zeigefinger, Zwinkern, Bildrand, Idle-Geste und Streicheln bei voller Stimmung.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Herz malen: Linie am Zeigefinger, Zwinkern, Bildrand, Idle-Geste und Streicheln bei voller Stimmung.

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
from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtWidgets import QApplication
app = QApplication([])

import mod_loader
import ui_text
import vpet_app as V
from render3d import actions

H.fake_clock(V)
reg = mod_loader.load_mods()
ui_text.install(reg, "de")
fin = H.finja3d(reg, 256)
fin.set_props(reg.props())
ANIM = V.HEART_ANIMATION
STEP = 1 / 30
A, B, C = (fin.phase_seconds(ANIM, p) for p in "ABC")
LINE = fin.prop_model("heart_line")
PIECES = sorted(name for name in LINE.names if name.startswith("line_"))


def tick(direction, size=64):
    return fin.frame(STEP, "idle", direction, (size, size))


def shown(prop_id):
    """[(Teilname, 4x4 -> Bild)] aller sichtbaren Teile dieses Props."""
    loaded = fin._prop(prop_id)
    return [(loaded[0].parts[index].name, fin.model_matrix() @ m)
            for handle, parts in fin._held_props() if handle is loaded[1] for index, m in parts]


def tip_local(side):
    """Spitze des Zeigefingers im Raum des letzten Fingerglieds."""
    bone = f"Index.{side}.03"
    slot = [fin.model.nodes[n].name for n in fin.model.skin_joints].index(bone)
    points = np.concatenate([p.positions[((p.joints.astype(int) == slot) * p.weights).sum(axis=1) > 0.6]
                             for mesh in fin.model.meshes for p in mesh])
    local = (np.linalg.inv(fin.pose.rest_globals[fin.pose.node(bone)]) @ np.c_[points, np.ones(len(points))].T).T[:, :3]
    return local[np.argsort(local[:, 1])[-12:]].mean(axis=0)


def bend(finger, side, pose=None):
    """Winkel zwischen erstem und letztem Fingerglied (Grad)."""
    a, b = ((fin.pose.globals if pose is None else pose)[fin.pose.node(f"{finger}.{side}.0{k}")][:3, 1] for k in (1, 3))
    return np.degrees(np.arccos(np.clip(a @ b / np.linalg.norm(a) / np.linalg.norm(b), -1, 1)))


for direction, label in ((1, "rechts"), (-1, "links")):
    hand = "L" if direction == 1 else "R"
    tip = tip_local(hand)
    fin.stop()
    for _ in range(40):
        tick(direction)
    fin.play(ANIM)
    order, gaps, edge, winks, both, beat = [], [], 0, [0, 0], 0, []
    late = None
    point_bend = None
    for i in range(int((A + B + C) / STEP) + 60):
        now = i * STEP
        if now >= A + B + 0.3 and not fin.finishing:      # App merkt es etwas spaeter: B darf nicht neu anfangen
            late = len(shown("heart_line")) + len(shown("heart"))
            fin.finish(ANIM)
        if 3.4 <= now - A <= 3.9 and fin._blink_start is None:
            fin._blink_start = fin.time                   # Blinzeln mitten im Zwinkern erzwingen
        big = i % 5 == 0
        image = tick(direction, 200 if big else 64)
        if big:
            raw = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
            alpha = raw[:, 3:4 * image.width():4]
            edge = max(edge, alpha[0].max(), alpha[:, 0].max(), alpha[:, -1].max())
        pieces = dict(shown("heart_line"))
        for name in sorted(set(pieces) - set(order)):
            order.append(name)
            point = (fin.model_matrix() @ fin.pose.globals[fin.pose.node(f"Index.{hand}.03")] @ np.append(tip, 1))[:2]
            where = np.append(LINE.part(name).center, 1)
            gaps.append(float(np.linalg.norm((pieces[name] @ where)[:2] - point)))
        if len(order) == 12 and point_bend is None:
            point_bend = (float(bend("Index", hand)), float(bend("Middle", hand)))
            rest = float(bend("Index", hand, fin.pose.rest_globals))
        left, right = fin.lids
        if abs(left - right) > 0.6:
            winks[0 if left > right else 1] += 1
        elif 3.5 <= now - A <= 3.85:
            both += 1
        for _name, m in shown("heart"):
            size = np.linalg.norm(m[:3, 0])
            if size > 0.9 and now - A < 4.2:
                beat.append(abs(m[0, 3]) - 0.117 * size)
    info(f"{label}: Finger -> Linie (mm)", round(max(gaps) * 1000), "Finger gebeugt (Grad)", np.round(point_bend).tolist())
    check(f"Linie ({label}): alle Stuecke, in der richtigen Reihenfolge", order == PIECES and len(order) == 24, order)
    check(f"Linie ({label}): entsteht am Zeigefinger", max(gaps) < 0.035, [round(g, 3) for g in gaps])
    check(f"Zeigefinger ({label}): gestreckt wie in der Ruhepose, die anderen gebeugt",
          abs(point_bend[0] - rest) < 5 and point_bend[1] > 90, (point_bend, rest))
    away = 1 if direction == 1 else 0                      # das Auge, das vom Herz weiter weg ist
    check(f"Zwinkern ({label}): ein Auge zu, das andere auf, auch beim Blinzeln", winks[away] >= 12
          and winks[1 - away] == 0 and both == 0, (winks, both))
    check(f"Herz ({label}): verdeckt das Gesicht nicht", min(beat) > 0.10, round(min(beat), 3))
    check(f"Herz ({label}): nichts wird am Rand abgeschnitten", edge < 40, edge)
    check(f"Herz ({label}): am Ende von B ist alles weg, B faengt nicht neu an", late == 0, late)
    check(f"Herz ({label}): danach ist sie wieder frei", fin.action is None and not fin._held_props(), fin.action)


def parses(**fields):
    try:
        actions.parse({"id": "t", "phases": {"A": {"keys": [{"t": 0, **fields}]}}})
    except ValueError:
        return False
    return True


check("lids und point: Zahl oder [links, rechts], sonst abgelehnt",
      parses(lids=0.5) and parses(lids=[0, 1]) and parses(point=1) and parses(point=[1, 0])
      and not parses(lids=[0, 1, 0]) and not parses(lids=[0, 2]) and not parses(point="links") and not parses(point=[1]))
both_eyes = actions.parse({"id": "t", "phases": {"A": {"keys": [{"t": 0, "lids": 0.7}]}}}).phases["A"].tracks[("lids",)]
check("lids als Zahl gilt fuer beide Augen", both_eyes.values.tolist() == [[0.7, 0.7]])

# --- In der App ---
Window = H.window_class("_play_scene", "_advance_scene", "_end_scene", "_pet_reaction", "_heart_on_pet",
                        "_try_idle_animation", "mouseReleaseEvent", "_end_pinch", "_is_pinched")
f = Window()
said = []
f.brain_timer, f.action_timer, f._raise_timer, f.logic = H.Timer(), H.Timer(), H.Timer(), H.Logic()
f.finja3d, f._pinch_held = fin, False
f.pet_label = SimpleNamespace(geometry=lambda: QRect(700, 500, 400, 400))
f._set_animation = lambda key: None
f._react_3d = lambda *args: None
f._bubble_event = said.append
f._say = lambda *args, **kwargs: said.append("text")
f._press_pos = QPointF(900, 560).toPoint()
mood = ["happy"]
f._mood_3d = lambda: mood[0]


def reset(feeling, name="happy", state=V.STATE_IDLE_SAFE_LOOP):
    mood[0] = name
    f.stats = SimpleNamespace(feeling=feeling, now_work=None, touch=lambda: feeling < V.FEELING_MAX)
    f.current_state, f._scene = state, None
    fin.stop()
    for _ in range(20):
        tick(1)
    said.clear()


def click():
    f.mouseReleaseEvent(SimpleNamespace(button=lambda: Qt.MouseButton.LeftButton, position=lambda: QPointF(900, 560),
                                        globalPosition=lambda: QPointF(900, 560), accept=lambda: None))
    return f._scene["id"] if f._scene is not None else None


V.HEART_PET_CHANCE = 1.0
reset(V.FEELING_MAX)
check("Streicheln bei voller Stimmung: Herz mit Spruch", click() == ANIM and said == ["heart"], said)
started = f._scene
check("nochmal klicken unterbricht das Malen nicht", click() == ANIM and f._scene is started and said == ["heart"], said)


def step(_i):
    f._advance_scene()
    tick(1)
    return f._scene is not None


ticks = H.realtime(int((A + B + C + 3) * 30), step)
check("Szene laeuft genau einmal ganz durch und endet im Idle", abs(ticks / 30 - (A + B + C)) < 0.4
      and f.current_state == V.STATE_IDLE_SAFE_LOOP, round(ticks / 30, 1))
reset(V.FEELING_MAX - 5)
check("Stimmung nicht voll: normales Streicheln", click() == V.PET_HEAD_ANIMATION and "text" in said)
reset(V.FEELING_MAX, "ill")
check("krank: kein Herz", click() == V.PET_HEAD_ANIMATION)
reset(V.FEELING_MAX, state=V.STATE_WALKING)
check("im Laufen: kein Herz", click() is None)
V.HEART_PET_CHANCE = 0.0
reset(V.FEELING_MAX)
check("nicht jedes Mal", click() == V.PET_HEAD_ANIMATION)

V.IDLE_ANIM_CHANCE = 1.0
real, seen = random.choices, {}


def weights_for(name):
    reset(50, name)
    random.choices = lambda options, weights: seen.update({o[0]: w for o, w in zip(options, weights)}) or options[:1]
    seen.clear()
    try:
        f._try_idle_animation()
    finally:
        random.choices = real
    return seen.get(ANIM, 0.0)


chance = {name: weights_for(name) for name in ("happy", "normal", "bored", "ill", "tired")}
check("Idle: vor allem, wenn sie gluecklich ist, nie gelangweilt, krank oder muede",
      chance["happy"] > 2 * chance["normal"] > 0 and not chance["bored"] and not chance["ill"] and not chance["tired"], chance)
fin.close()
H.finish()
