"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_bubbles
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Seifenblasen: Umgreifen, Entstehen am Ring, Durchsichtigkeit und Idle-Geste.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Seifenblasen: Umgreifen, Entstehen am Ring, Durchsichtigkeit und Idle-Geste.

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
import vpet_app as V
from render3d import actions, props3d

H.fake_clock(V)
reg = mod_loader.load_mods()
fin = H.finja3d(reg, 256)
fin.set_props(reg.props())
ANIM = "bubbles"
WAND = fin.prop_model("bubble_wand")
BOTTLE = fin.prop_model("bubble_bottle")
RING = (0.0, 0.098, 0.0)      # Mitte des Rings (Teil-Raum); der Ursprung von Stab und Flasche liegt in der Faust
BUBBLE = fin.prop_model("bubble")
A, B, C = (fin.phase_seconds(ANIM, p) for p in "ABC")
STEP = 1 / 30


def pixels(image):
    raw = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return raw[:, :4 * image.width()].reshape(image.height(), image.width(), 4).astype(int)


def tick(direction, dt=STEP, size=64):
    return fin.frame(dt, "idle", direction, (size, size))


def placed(prop, model, part):
    """4x4 Teil -> Modellraum oder None."""
    for handle, parts in fin._held_props():
        if handle is fin._prop(prop)[1]:
            return dict(parts).get(model.names[part])
    return None


def in_fist(matrix, hand, direction):
    """Abstand der Mitte zwischen Fingern und Handballen vom Griffpunkt des Props (m)."""
    side = hand if direction == 1 else {"left": "right", "right": "left"}[hand]
    letter = side[0].upper()
    joints = [fin.pose.globals[fin.pose.node(f"{f}.{letter}.{n}")][:3, 3]
              for f in ("Index", "Middle", "Ring", "Little") for n in ("01", "03")]
    return float(np.linalg.norm(np.mean(joints, axis=0) - matrix[:3, 3]))


def bubbles():
    """Sichtbare, noch heile Blasen: [4x4 Blase -> Modellraum]."""
    return [m for handle, parts in fin._held_props() if handle is fin._prop("bubble")[1]
            for index, m in parts if BUBBLE.parts[index].name == "bubble"]


def at(matrix, point):
    return (matrix @ np.array([*point, 1.0]))[:3]


def run(direction):
    """Ganze Animation einmal durchspielen (A, B einmal, C)."""
    fin.stop()
    for _ in range(40):
        tick(direction)
    fin.play(ANIM)
    out = SimpleNamespace(grip=[], dips=[], dipped=False, births=[], outside=0, border=[], most=0)
    before = 0
    for i in range(int((A + B + C) / STEP) + 4):
        if i == int((A + B) / STEP):
            fin.finish(ANIM)
        tick(direction)
        act = fin._action
        if act is None or act["end"]:
            break
        phase, t = act["phase"], act["t"]
        now, jar = placed("bubble_wand", WAND, "wand"), placed("bubble_bottle", BOTTLE, "bottle")
        if now is not None and jar is not None and fin._action_weight > 0.99:
            for matrix, hand in ((now, "right"), (jar, "left")):
                out.grip.append(in_fist(matrix, hand, direction))
            x, y, z = (np.linalg.inv(jar) @ np.append(at(now, RING), 1.0))[:3]
            inside = y < 0.03 and np.hypot(x, z) < 0.022      # die Oeffnung ist 2,5 cm weit
            if inside and not out.dipped:
                out.dips.append(round(i * STEP, 1))
            out.dipped = inside
        found = bubbles()
        out.most = max(out.most, len(found))
        if len(found) > before:
            # Im Bild gemessen (x, y): neue Blase innerhalb des Rings (Radius 3,5 cm)
            ring = at(fin.model_matrix() @ now, RING)[:2]
            out.births.append(min(np.linalg.norm((fin.model_matrix() @ m)[:2, 3] - ring) for m in found))
        before = len(found)
        if phase != "B" or t < 0.3 or t > B - 0.5:
            out.border.append(len(found))
        for m in found:
            x, y = (fin.model_matrix() @ m)[:2, 3]
            radius = 0.05 * np.linalg.norm(m[:3, 0])
            out.outside += abs(x) + radius > 0.73 or y + radius > 1.438
    return out


for direction, side in ((1, "rechts"), (-1, "links")):
    r = run(direction)
    info(f"{side}: Griff (mm)", round(max(r.grip) * 1000), "eingetunkt bei (s)", r.dips,
         "Abstand Ring -> neue Blase (mm)", [round(b * 1000) for b in r.births])
    check(f"Griff ({side}): Stab und Flasche stecken in der Faust", max(r.grip) < 0.045, round(max(r.grip), 3))
    check(f"Eintunken ({side}): der Ring geht vor jedem Pusten in die Flasche",
          len(r.dips) >= 2 and r.dips[0] < A < r.dips[-1] < A + 6.4, r.dips)
    check(f"Blasen ({side}): jede entsteht am Ring", len(r.births) == 5 and max(r.births) < 0.035,
          [round(b, 3) for b in r.births])
    check(f"Blasen ({side}): mehrere gleichzeitig, alle im Bild", r.most >= 3 and r.outside == 0, (r.most, r.outside))
    check(f"Blasen ({side}): am Anfang und Ende der Schleife ist keine unterwegs", max(r.border) == 0, max(r.border))
    check(f"Seifenblasen ({side}): danach ist alles weg", not fin._held_props())

# Durchsichtig: Blase allein, vor Finja und hinter Finja
fin.stop()
for _ in range(40):
    tick(1)
NOTHING = np.diag((0.0, 0.0, 0.0, 1.0))


def with_bubble(x, y, z, scale=2.0):
    matrix = props3d.affine(translation=(x, y, z)) @ props3d.affine(scale=scale)
    fin.set_free_props([("bubble", matrix, {"pop": NOTHING})])
    image = pixels(tick(1, 0.0, 400))
    fin.set_free_props([])
    return image


def spot(image, x, y, reach=3):
    """Ausschnitt (reach Pixel um den Punkt) an der Stelle x, y (m)."""
    ppm = fin.pixels_per_meter(400)
    col, row = int(200 + x * ppm), int(400 - (y + 0.0219) * ppm)
    return image[row - reach:row + reach, col - reach:col + reach]


plain = pixels(tick(1, 0.0, 400))
alone = with_bubble(0.55, 0.5, 0.3)
centre = spot(alone, 0.55, 0.5 - 0.02)
check("Blase: in der Mitte durchsichtig", 5 < centre[..., 3].mean() < 90, round(centre[..., 3].mean()))
check("Blase: am Rand gut zu sehen", alone[:, 330:, 3].max() > 180, alone[:, 330:, 3].max())
check("Blase: Farben passen zum Alpha (vormultipliziert)", (alone[..., :3] <= alone[..., 3:] + 1).all())
front, back = with_bubble(0.0, 0.62, 0.6), with_bubble(0.0, 0.62, -1.0)
body = spot(plain, 0.0, 0.6)
check("Blase vor Finja: man sieht Finja durch, das Bild bleibt deckend",
      0 < np.abs(spot(front, 0.0, 0.6) - body).max() < 110 and spot(front, 0.0, 0.6)[..., 3].min() == 255,
      np.abs(spot(front, 0.0, 0.6) - body).max())
check("Blase hinter Finja: verdeckt", np.abs(spot(back, 0.0, 0.6) - body).max() <= 2)
bottle = props3d.affine(translation=(0.55, 0.5, 0.3)) @ props3d.affine(scale=2.0)
fin.set_free_props([("water", bottle, {})])
check("Wasserflasche bleibt deckend", spot(pixels(tick(1, 0.0, 400)), 0.55, 0.56)[..., 3].min() == 255)
fin.set_free_props([])


def parses(**fields):
    try:
        actions.parse({"id": "t", "phases": {"A": {"keys": [{"t": 0, **fields}]}}})
    except ValueError:
        return False
    return True


check("pucker 0..1 gueltig, sonst abgelehnt", parses(pucker=0.8) and not parses(pucker=1.2) and not parses(pucker="u"))

# Idle-Geste in der App: B laeuft genau einmal ganz durch
Window = H.window_class("_play_scene", "_advance_scene", "_end_scene", "_try_idle_animation")
f = Window()
f.brain_timer, f.action_timer, f.logic = H.Timer(), H.Timer(), H.Logic()
f.stats = SimpleNamespace(now_work=None)
f.current_state, f._scene, f.finja3d = V.STATE_IDLE_SAFE_LOOP, None, fin
f._mood_3d = lambda: "bored"
f._set_animation = lambda key: None
f._react_3d = lambda *args: None
V.IDLE_ANIM_CHANCE = 1.0
real, picked = random.choices, []
random.choices = lambda options, weights: picked.append(options) or [o for o in options if o[0] == ANIM]
try:
    started = f._try_idle_animation()
finally:
    random.choices = real
check("Idle-Geste: Seifenblasen stehen zur Wahl", started and f._scene["id"] == ANIM)
left, wraps, last = [], 0, 0.0


def step(_i):
    global wraps, last
    f._advance_scene()
    tick(1)
    act = fin._action
    if act is not None and act["phase"] == "B":
        now = act["t"] % B
        wraps += now < last
        last = now
    if fin.finishing and not left:
        left.append(len(bubbles()))
    return f._scene is not None


ticks = H.realtime(int((A + B + C + 3) * 30), step)
check("Idle-Geste: hoert nicht mitten in der Schleife auf", left == [0] and wraps <= 1 and
      abs(ticks / 30 - (A + B + C)) < 0.4, (left, wraps, round(ticks / 30, 1)))
sick = {o[0] for o in picked[0]}
f._mood_3d = lambda: "ill"
random.choices = lambda options, weights: picked.append(options) or options[:1]
try:
    f._try_idle_animation()
finally:
    random.choices = real
check("krank: keine Seifenblasen", ANIM in sick and ANIM not in {o[0] for o in picked[-1]})
fin.close()
H.finish()
