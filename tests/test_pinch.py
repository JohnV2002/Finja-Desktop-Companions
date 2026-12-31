"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_pinch
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Wange kneifen: Dehnen, Zurueckflitschen, Wange reiben und die Bedienung mit der Maus.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Wange kneifen: Dehnen, Zurueckflitschen, Wange reiben und die Bedienung mit der Maus.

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

import math
from types import SimpleNamespace

import numpy as np
from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtWidgets import QApplication
app = QApplication([])

import mod_loader
import vpet_app as V
from render3d import cheeks

H.fake_clock(V)
reg = mod_loader.load_mods()
fin = H.finja3d(reg, 256)
SIZE = 400
PPM = fin.pixels_per_meter(SIZE)
STEP = 1 / 30


def frames(n, direction=1, cursor=None, dt=STEP, size=SIZE):
    for _ in range(n):
        image = fin.frame(dt, "idle", direction, (size, size), cursor=cursor)
    return image


def pixels(image):
    raw = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return raw[:, :4 * image.width()].reshape(image.height(), image.width(), 4).astype(int)


# --- Der dehnbare Bereich ---
check("Finja hat zwei Wangen", set(fin._cheeks) == {"L", "R"}, fin._cheeks)
moved = {"L": 0.0, "R": 0.0}
eye_low = min(p.positions[:, 1].min() for mesh in fin.model.meshes for p in mesh
              if fin.model.materials[p.material].name == "Finja_Gesicht")
worst_eye = worst_hair = 0.0
for prim in (p for mesh in fin.model.meshes for p in mesh if p.morph is not None):
    names = [fin.model.nodes[n].name for n in fin.model.skin_joints]
    hair = np.array([n.startswith("Hair") for n in names])
    share = (prim.weights * hair[prim.joints.astype(int)]).sum(axis=1)[prim.morph.rows]
    for side in cheeks.SIDES:
        delta = np.linalg.norm(prim.morph.positions[prim.morph.names.index(cheeks.key(side, 0))], axis=1) \
            if cheeks.key(side, 0) in prim.morph.names else np.zeros(len(prim.morph.rows))
        moved[side] = max(moved[side], delta.max())
        above = prim.positions[prim.morph.rows, 1] > eye_low + 0.015
        worst_eye = max(worst_eye, delta[above].max(initial=0.0))
        worst_hair = max(worst_hair, delta[share > 0.99].max(initial=0.0))
check("Wangenmitte geht voll mit", all(abs(v - cheeks.PULL_UNIT_M) < 0.002 for v in moved.values()), moved)
check("Augen bleiben stehen", worst_eye < 0.05 * cheeks.PULL_UNIT_M, round(worst_eye, 4))
check("Haare bleiben stehen", worst_hair < 0.02 * cheeks.PULL_UNIT_M, round(worst_hair, 4))
plain = SimpleNamespace(meshes=[[SimpleNamespace(morph=None)]], skin_joints=[], nodes=[])
check("Modell ohne Shape Keys: keine Wangen, kein Fehler", cheeks.soften(plain) == {})

# --- Ziehen und Zurueckflitschen, beide Wangen, beide Blickrichtungen ---
for direction in (1, -1):
    for side in ("L", "R"):
        label = f"{side}, schaut {'rechts' if direction == 1 else 'links'}"
        away = 1 if side == "L" else -1
        fin.stop()
        frames(60, direction, size=64)
        frames(1, direction)
        x, y, visible = fin._cheek_px[side]
        check(f"Wange zu greifen ({label})", visible and fin.cheek_at(x + 3, y - 2, SIZE) == side
              and fin.cheek_at(x, y - 60, SIZE) is None and fin.cheek_at(x, y + 120, SIZE) is None)
        fin.pinch(side, x, y)
        frames(20, direction, (x + away * 6, y + 2), size=SIZE)
        base = np.array(fin._cheek_px[side][:2])
        head = fin._idx["Head"]
        turned = (fin.pose.globals[head] @ np.linalg.inv(fin.pose.rest_globals[head]))[:3, :3]
        shift = fin.model_matrix()[:3, :3] @ turned @ fin._pull[side] * PPM
        tip = base + (shift[0], -shift[1])
        check(f"Wange folgt dem Zeiger ({label})", math.dist(tip, (x + away * 6, y + 2)) < 1.5,
              [round(float(v), 1) for v in tip - (x + away * 6, y + 2)])
        frames(20, direction, (x + away * 70, y))
        check(f"weit gezogen: Dehnung bleibt begrenzt ({label})",
              0.045 < np.linalg.norm(fin._pull[side]) < 0.075 and fin.pinch_strain > 0.10,     # der Kopf gibt ein Stueck nach
              (round(float(np.linalg.norm(fin._pull[side])), 3), round(fin.pinch_strain, 2)))
        start = fin._pull[side].copy()
        fin.release_pinch()
        track = []
        for _ in range(45):
            frames(1, direction, size=64)
            track.append(float(fin._pull[side] @ start) / float(start @ start))
        check(f"flitscht zurueck und wackelt nach ({label})", min(track) < -0.1 and abs(track[-1]) < 0.01,
              (round(min(track), 2), round(track[-1], 4)))
        # Danach reibt sie sich genau diese Wange.
        anim = V.PINCH_ANIMATIONS[side if direction == 1 else {"L": "R", "R": "L"}[side]]
        fin.play(anim)
        frames(20, direction, size=64)
        fin.finish(anim)
        near = {"left": 9.0, "right": 9.0}
        for _ in range(int(fin.phase_seconds(anim, "C") * 30)):
            frames(1, direction, size=64)
            skin = fin.pose.globals[head] @ np.linalg.inv(fin.pose.rest_globals[head])
            spot = (skin @ np.append(fin._cheeks[side], 1.0))[:3]
            for hand in near:
                node, palm = fin._palms[hand]
                near[hand] = min(near[hand], float(np.linalg.norm((fin.pose.globals[node] @ palm)[:3, 3] - spot)))
        mine, other = ("left", "right") if side == "L" else ("right", "left")
        check(f"reibt sich die richtige Wange ({label})", near[mine] < 0.04 < 0.2 < near[other],
              {k: round(v, 3) for k, v in near.items()})

# Wenige Bilder pro Sekunde: die Schwingung darf nicht explodieren.
fin.stop()
frames(40, size=64)
frames(1)
x, y, _v = fin._cheek_px["L"]
fin.pinch("L", x, y)
frames(10, cursor=(x + 40, y), dt=0.1)
fin.release_pinch()
frames(20, dt=0.1, size=64)
check("10 Bilder/s: kommt zur Ruhe", np.abs(fin._pull["L"]).max() < 1e-3, fin._pull["L"].tolist())

# Im Bild: nur das Gesicht rund um die Wange aendert sich.
fin.stop()
frames(60, size=64)
before = pixels(frames(1, dt=0.0))
fin._pull["L"] = np.array((0.05, 0.0, 0.0))
fin._snap_back = lambda side, dt: None
after = pixels(frames(1, dt=0.0))
del fin._snap_back
fin._pull["L"] = np.zeros(3)
rows, cols = np.nonzero(np.abs(after - before).max(axis=2) > 20)
x, y, _v = fin._cheek_px["L"]
check("im Bild aendert sich nur die Gegend der Wange", len(rows) > 40 and np.abs(rows - y).max() < 20
      and cols.min() > x - 20 and cols.max() < x + 32, (len(rows), rows.min() - y, rows.max() - y, cols.min() - x, cols.max() - x))

# --- Bedienung mit der Maus ---
LEFT, NONE = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
held = [NONE]
V.QApplication = SimpleNamespace(mouseButtons=lambda: held[0])
Window = H.window_class("_play_scene", "_heart_on_pet", "_advance_scene", "_end_scene", "_pet_reaction", "_cheek_under", "_pinch_animation",
                        "_begin_pinch", "_is_pinched", "_watch_pinch", "_end_pinch", "_on_raise_hold", "_can_raise",
                        "mousePressEvent", "mouseMoveEvent", "mouseReleaseEvent")
f = Window()
said, raised, windows, reacted = [], [], [], []
f.brain_timer, f.action_timer, f._raise_timer, f.logic = H.Timer(), H.Timer(), H.Timer(), H.Logic()
f.current_state, f._scene, f.finja3d = V.STATE_IDLE_SAFE_LOOP, None, fin
f._pinch_candidate, f._pinch_held, f._raise_candidate = None, False, False
f.pet_x, f.pet_y, f.pet_width, f.pet_height = 700.0, 500.0, SIZE, SIZE
f.pet_label = SimpleNamespace(geometry=lambda: QRect(700, 500, SIZE, SIZE))
f.settings = {"monitor": "x", "pickup_hold_ms": 280}
f.stats = SimpleNamespace(touch=lambda: True, feeling=1)
f._set_animation = lambda key: None
f._react_3d = lambda name, duration=1.6: (reacted.append(name), fin.react(name, duration))
f._bubble_event = said.append
f._say = lambda *args, **kwargs: said.append("text")
f._begin_raise = lambda pos: raised.append(pos)
f.frameGeometry = lambda: QRect(0, 0, 1920, 1080)
f.move = lambda pos: windows.append(pos)
mouse = QPointF(0, 0)


def event(kind, pos):
    global mouse
    mouse = QPointF(*pos)
    held[0] = NONE if kind == "Release" else LEFT
    getattr(f, f"mouse{kind}Event")(SimpleNamespace(
        button=lambda: NONE if kind == "Move" else LEFT, buttons=lambda: held[0], position=lambda: mouse,
        globalPosition=lambda: mouse, accept=lambda: None))


def run(n):
    for _ in range(n):
        H.clock.sleep(STEP)
        f._watch_pinch()
        frames(1, cursor=(mouse.x() - f.pet_x, mouse.y() - f.pet_y), size=SIZE)
        if f._scene is not None:
            f._advance_scene()


def cheek(side="L"):
    px, py, _visible = fin._cheek_px[side]
    return f.pet_x + px, f.pet_y + py


def reset(state=V.STATE_IDLE_SAFE_LOOP):
    held[0] = NONE
    f._pinch_candidate, f._pinch_held, f._scene, f.current_state = None, False, None, state
    fin.release_pinch()
    fin.stop()
    run(50)
    for log in (said, raised, windows, reacted):
        log.clear()


reset()
x, y = cheek()
event("Press", (x, y))
event("Move", (x + 3, y))
check("ganz kleine Bewegung kneift noch nicht", not f._is_pinched() and not raised)
event("Move", (x + 12, y))
run(45)
check("Wange ziehen: kneift statt hochzuheben", f._is_pinched() and f._scene["id"] == "pinch_left" and not raised
      and not windows and said == ["pinch"], (raised, windows, said))
check("sie zappelt, solange man festhaelt", fin.phase == "B")
event("Release", (x + 12, y))
run(3)
check("loslassen: Wange frei, sie schmollt", not f._is_pinched() and reacted == ["pout"] and fin.phase == "C"
      and "text" not in said, (reacted, fin.phase, said))
run(120)
check("danach wieder Idle", f._scene is None and f.current_state == V.STATE_IDLE_SAFE_LOOP and f.brain_timer.on)

reset()
f.settings["monitor"] = ""
x, y = cheek("R")
event("Press", (x, y))
event("Move", (x - 15, y))
event("Move", (x - 20, y))
check("frei verschiebbares Fenster: Wange ziehen verschiebt es nicht", f._is_pinched() and not windows)
event("Release", (x - 20, y))
f.settings["monitor"] = "x"

reset()
x, y = cheek()
event("Press", (x, y))
f._on_raise_hold()
check("nur festhalten kneift auch", f._is_pinched() and not raised)
event("Move", (x + 150, y))
run(3)
check("zu weit gezogen: rutscht ab", not f._is_pinched() and reacted == ["pout"])
event("Move", (x + 170, y))
check("abgerutscht: die Maus tut nichts mehr, bis man loslaesst", not raised and not windows and not f._is_pinched())
event("Release", (x + 170, y))
check("abgerutscht loslassen zaehlt nicht als Streicheln", "text" not in said)

reset()
x, y = cheek()
event("Press", (x, y))
event("Release", (x + 1, y))
check("kurzer Klick auf die Wange streichelt wie bisher", f._scene is not None
      and f._scene["id"] == V.PET_HEAD_ANIMATION and "text" in said)

reset()
x, y = cheek()
event("Press", (x, y - 60))
event("Move", (x + 12, y - 60))
check("an der Stirn ziehen hebt sie hoch wie bisher", len(raised) == 1 and not f._is_pinched())

reset()
x, y = cheek()
event("Press", (x, y))
event("Move", (x + 12, y))
run(5)
f._scene, f.current_state = None, V.STATE_FALLING
run(1)
check("faellt sie dabei, ist die Wange frei", not f._is_pinched())
reset(V.STATE_WALKING)
check("im Laufen kneift man nicht", f._cheek_under(QPointF(*cheek())) is None)
reset()
stored, fin.animations = fin.animations, {k: v for k, v in fin.animations.items() if k != "pinch_right"}
check("fehlt die Animation, bleibt alles wie frueher", f._cheek_under(QPointF(*cheek())) is None)
fin.animations = stored
info("Zug am Ende:", {k: v.round(4).tolist() for k, v in fin._pull.items()})
fin.close()
H.finish()
