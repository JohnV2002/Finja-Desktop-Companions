"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_scenes
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Szenen mit echter Finja3D (Fake-Fenster, Echtzeit): Start, Idle-Geste, Streicheln, Schlaf, Beenden.

  New in v0.10.0:
    - Laeuft auf der Test-Uhr (fake_clock) statt in Echtzeit.
    - Schlaf: erst hinlegen, dann rollt sich die Decke aus und verdeckt Becken und Beine; vorher bleiben die
      Beine gestreckt, damit der Rock unten bleibt (beide Blickrichtungen).
    - Start durch die Tuer und Beenden in den Karton: nie in voller Groesse zu frueh oder zu spaet zu sehen.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Szenen mit echter Finja3D (Fake-Fenster, Echtzeit): Start, Idle-Geste, Streicheln, Schlaf, Beenden.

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

import numpy as np
from PySide6.QtCore import QPointF, QRect
from PySide6.QtWidgets import QApplication
app = QApplication([])

import mod_loader
import vpet_app as V

H.fake_clock(V)

reg = mod_loader.load_mods()


class Stats:
    now_work = None


class Label:
    def geometry(self):
        return QRect(800, 680, 400, 400)


Window = H.window_class("_play_scene", "_advance_scene", "_end_scene", "_pet_reaction", "_sync_sleep_3d",
                        "_try_idle_animation", "_react_3d", "_play_startup")
f = Window()
f.brain_timer, f.action_timer = H.Timer(), H.Timer()
f.stats, f.pet_label, f.logic = Stats(), Label(), H.Logic()
f.current_state = V.STATE_IDLE_SAFE_LOOP
f.current_walk_phase, f.is_walking_to_climb, f._peek_pending, f._scene = None, False, False, None
f._mood_3d = lambda: "normal"
f._set_animation = lambda key: None
f.finja3d = H.finja3d(reg)
fin = f.finja3d


def step(_i):
    if f._scene is not None and f.current_state == f._scene["state"]:
        f._advance_scene()
    allowed = V.ANIMATION_STATES.get(fin.action, (V.STATE_ANIM_3D,))
    if fin.action is not None and f.current_state not in allowed:
        fin.stop()
    f._sync_sleep_3d()
    fin.frame(1 / 30, V.STATE_3D_MODES.get(f.current_state, "idle"), 1, (200, 200))


def until_idle(seconds):
    """Laufen lassen, bis Szene und Animation vorbei sind. Liefert die Sekunden oder None."""
    done = H.realtime(int(seconds * 30), lambda i: (step(i), not (f._scene is None and fin.action is None
                                                                  and f.current_state == V.STATE_IDLE_SAFE_LOOP))[1])
    return done / 30 if done < int(seconds * 30) else None


f._play_startup()
check("Start-Szene ohne Tuer-Modell: sie winkt nur", f._scene["id"] == V.STARTUP_ANIMATION, f._scene["id"])
f._end_scene()
fin.stop()
H.realtime(30, step)
fin.set_props(reg.props())
check("Start-Szene startet", f._play_startup() and f._scene["id"] == V.STARTUP_DOOR_ANIMATION)
check("Brain waehrend der Szene aus", not f.brain_timer.on)
t = until_idle(10)
check("Start-Szene endet in Idle, Brain wieder an", t is not None and f.brain_timer.on, t)
f._play_startup()
H.clock.sleep(6.0)              # Programm laedt nach dem Start der Szene noch 6 s weiter
phases = []
H.realtime(240, lambda i: (step(i), phases.append(fin.phase), fin.action is not None)[-1])
check("langsamer Start: sie kommt trotzdem ganz heraus und winkt",
      phases.count("A") >= 100 and phases.count("B") >= 10 and "C" in phases, [phases.count(p) for p in "ABC"])
until_idle(5)

V.IDLE_ANIM_CHANCE = 1.0
random.seed(4)
check("Idle-Geste startet", f._try_idle_animation())
info("Idle-Geste:", f._scene["id"])
f._scene["finish_at"] = V.time.monotonic() + 1.0
check("Idle-Geste endet", until_idle(8) is not None)

f._pet_reaction(QPointF(1000, 700))
check("Kopf streicheln -> pet_head", f._scene is not None and f._scene["id"] == "pet_head")
H.realtime(30, step)
f._pet_reaction(QPointF(1000, 720))
check("nochmal streicheln bleibt pet_head", f._scene is not None and f._scene["id"] == "pet_head")
check("Streicheln endet", until_idle(8) is not None)
f._pet_reaction(QPointF(1000, 950))
check("Koerper streicheln -> pet_body", f._scene is not None and f._scene["id"] == "pet_body")
check("pet_body endet", until_idle(8) is not None)

f.current_state = V.STATE_SLEEP_START
H.realtime(40, step)
check("Einschlafen spielt sleep", fin.action == "sleep")
f.current_state = V.STATE_SLEEP_LOOP
H.realtime(60, step)
check("Schlafschleife bleibt sleep", fin.action == "sleep")
f.current_state = V.STATE_SLEEP_END
H.realtime(5, step)
check("Aufwachen laeuft aus", fin.finishing)
H.realtime(180, step)
check("nach dem Aufstehen keine Animation mehr", fin.action is None, fin.action)
f.current_state = V.STATE_IDLE_SAFE_LOOP

# Kissen und Decke: erst hinlegen, dann rollt sich die Decke ueber sie. Solange sie nicht zugedeckt ist, bleiben die
# Oberschenkel in Verlaengerung des Koerpers (sonst rutscht der Rock hoch); im Schlaf liegt alles unter der Decke.
blanket = fin.prop_model("blanket")
meshes = [blanket.model.meshes[blanket.model.nodes[part.node].mesh] for part in blanket.parts]
strips = [np.vstack([np.c_[np.asarray(p.positions), np.ones(len(p.positions))] for p in mesh]) for mesh in meshes]
JOINTS = ("Hips", "LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg", "LeftFoot", "RightFoot")


def place(name):
    return fin.pose.globals[fin.pose.node(name)][:3, 3].copy()


def shown(name):
    """Sichtbare Teile eines Props als [(Teil, Matrix)]."""
    wanted = fin._prop(name)[1]
    return [part for h, parts in fin._held_props() if h is wanted for part in parts]


def uncovered():
    """Gelenke, die nicht hinter der Decke liegen (Blick von vorn)."""
    cloth = np.vstack([(strips[i] @ m.T)[:, :3] for i, m in shown("blanket")] or [np.full((1, 3), 9.0)])
    out = []
    for name in JOINTS:
        joint = place(name)
        near = np.linalg.norm(cloth[:, :2] - joint[:2], axis=1) < 0.05
        if not near.any() or cloth[near, 2].max() <= joint[2]:
            out.append(name)
    return out


def thigh_angle():
    """Groesster Winkel (Grad) zwischen Rumpf und Oberschenkel, 0 = gestreckt."""
    body = place("Hips") - place("Spine02")
    angles = []
    for side in ("Left", "Right"):
        thigh = place(side + "Leg") - place(side + "UpLeg")
        cos = body @ thigh / (np.linalg.norm(body) * np.linalg.norm(thigh))
        angles.append(np.degrees(np.arccos(np.clip(cos, -1, 1))))
    return max(angles)


for direction in (1, -1):
    fin.stop()
    for _ in range(40):
        fin.frame(1 / 30, "idle", direction, (64, 64))
    stand = place("Hips")[1]
    fin.play("sleep")
    asleep_at = int((fin.phase_seconds("sleep", "A") + 0.2) * 30)
    bend, early, counts, bare, head, props = 0.0, 0, [], set(), None, None
    for i in range(asleep_at + 60 + 130):
        if i == asleep_at + 60:
            head, props = place("Head"), (len(shown("pillow")), len(shown("blanket")), len(shown("blanket_roll")))
            fin.finish("sleep")
        fin.frame(1 / 30, "sleep", direction, (64, 64))
        if fin.action != "sleep":
            continue
        cover = len(shown("blanket"))
        if asleep_at <= i < asleep_at + 60:
            bare.update(uncovered())
        elif i < asleep_at:
            counts.append(cover)
            early += cover > 0 and place("Hips")[1] > stand * 0.5
        if cover < len(strips) and place("Hips")[1] < stand * 0.5:
            bend = max(bend, thigh_angle())
    side = "rechts" if direction == 1 else "links"
    check(f"Schlaf ({side}): Decke kommt erst im Liegen", early == 0, early)
    check(f"Schlaf ({side}): Decke rollt sich nach und nach aus",
          counts == sorted(counts) and len(set(counts)) > 15 and counts[-1] == len(strips), sorted(set(counts)))
    check(f"Schlaf ({side}): Kissen und Decke da, Rolle weg", props == (1, len(strips), 0), props)
    check(f"Schlaf ({side}): Kopf liegt auf der Seite des Kissens", head[0] * direction < -0.15 and head[1] < 0.35,
          head.round(2).tolist())
    check(f"Schlaf ({side}): Decke verdeckt Becken und Beine", not bare, bare)
    check(f"Schlaf ({side}): Beine gestreckt, solange die Decke fehlt", 0 < bend < 35, round(bend, 1))
    check(f"Schlaf ({side}): danach ist alles weg", fin.action is None and not fin._held_props(), fin.action)



def corners(matrix, low, high):
    """Kasten low..high (Teil-Raum) nach matrix verschoben: (min, max) in Metern."""
    box = np.array([[x, y, z, 1.0] for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])])
    out = (box @ matrix.T)[:, :3]
    return out.min(axis=0), out.max(axis=0)


def body_box():
    """Kasten um Finjas Knochen (mit Ohren und Schweifen), im Bildraum (m)."""
    points = np.array([fin.pose.globals[j][:3, 3] for j in fin.model.skin_joints])
    points = (np.c_[points, np.ones(len(points))] @ fin.model_matrix().T)[:, :3]
    return points.min(axis=0), points.max(axis=0)


def feet_box():
    """Kasten um Beine und Fuesse im Bildraum (m)."""
    points = np.array([fin.pose.globals[fin.pose.node(s + b)][:3, 3] for s in ("Left", "Right")
                       for b in ("Leg", "Foot", "ToeBase")])
    points = (np.c_[points, np.ones(len(points))] @ fin.model_matrix().T)[:, :3]
    return points.min(axis=0), points.max(axis=0)


def prop_box(name, *wanted):
    """Kasten um die sichtbaren Teile eines Props (nur die genannten) im Bildraum (m) oder None."""
    model, low, high = fin.prop_model(name), [], []
    for index, matrix in shown(name):
        part = model.parts[index]
        if part.name in wanted:
            a, b = corners(fin.model_matrix() @ matrix, part.center - part.half, part.center + part.half)
            low.append(a)
            high.append(b)
    return (np.min(low, axis=0), np.max(high, axis=0)) if low else None


def hidden(direction):
    """True, wenn von Finja kein Pixel zu sehen ist: das aktuelle Bild mit und ohne sie gezeichnet."""
    def pixels(image):
        raw = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
        return raw[:, :4 * image.width()].astype(int)

    render, without = fin.renderer.render, []

    def twice(*args, **kwargs):
        without.append(pixels(render(*args, **{**kwargs, "draw_model": False})))
        return render(*args, **kwargs)

    fin.renderer.render = twice
    try:
        image = fin.frame(0.0, "idle", direction, (300, 300))
    finally:
        fin.renderer.render = render
    return bool(np.abs(pixels(image) - without[0]).max() <= 40)


def tick(direction):
    fin.frame(1 / 30, "idle", direction, (64, 64))


for direction, side in ((1, "rechts"), (-1, "links")):
    fin.stop()
    for _ in range(40):
        tick(direction)
    fin.play(V.STARTUP_DOOR_ANIMATION)
    closed, sizes, through, seen = [], [], [], False
    for i in range(int(fin.phase_seconds(V.STARTUP_DOOR_ANIMATION, "A") * 30) + 5):
        tick(direction)
        sizes.append(fin.action_size)
        if i < 0.9 * 30:
            closed.append(hidden(direction))
        elif fin.action_size < 0.75:        # noch hinter der Tuer: passt sie durch den Rahmen?
            frame, body = prop_box("door", "door_frame"), body_box()
            seen = seen or not hidden(direction)
            through.append(bool(frame[0][0] < body[0][0] and body[1][0] < frame[1][0] and body[1][1] < frame[1][1]))
    check(f"Tuer ({side}): solange sie zu ist, sieht man Finja nicht", all(closed), closed.count(False))
    check(f"Tuer ({side}): offen sieht man sie (Gegenprobe)", seen)
    check(f"Tuer ({side}): Finja passt durch den Rahmen", len(through) > 20 and all(through), through.count(False))
    check(f"Tuer ({side}): draussen ist sie normal gross", abs(sizes[-1] - 1) < 1e-6 and max(sizes) < 1.06, max(sizes))
    fin.finish()
    for _ in range(60):
        tick(direction)
    check(f"Tuer ({side}): danach ist alles weg", fin.action is None and not fin._held_props() and fin.action_size == 1)

    fin.play(V.STARTUP_DOOR_ANIMATION)
    for _ in range(45):
        tick(direction)
    small = fin.action_size
    fin.stop()
    jumps = []
    for _ in range(40):
        before = fin.action_size
        tick(direction)
        jumps.append(fin.action_size - before)
    check(f"Tuer ({side}): abgebrochen waechst sie weich zurueck",
          small < 0.7 and max(jumps) < 0.12 and abs(fin.action_size - 1) < 0.01, (round(small, 2), round(max(jumps), 3)))

    fin.play(V.SHUTDOWN_ANIMATION)
    for _ in range(40):
        tick(direction)
    fin.finish()
    length = fin.phase_seconds(V.SHUTDOWN_ANIMATION, "C")
    feet, ducked, gone, beside, over = [], [], [], [], []
    for i in range(int((length + 0.2) * 30)):
        tick(direction)
        t = (i + 1) / 30
        if 0.5 < t < 1.0:                   # sie steht neben dem Karton: Beine frei zu sehen
            box, body = prop_box("box", "box_body"), feet_box()
            beside.append(max(box[0][0] - body[1][0], body[0][0] - box[1][0]))
        if 1.1 < t < 1.8:                   # ueber der vorderen Wand: Fuesse hoeher als der Rand
            box, body = prop_box("box", "box_body"), feet_box()
            wall = min(box[0][0], box[1][0], key=abs)
            if body[0][0] < wall < body[1][0]:
                over.append(body[0][1] - box[1][1])
        if 1.8 < t < 3.0:                   # sie steht im Karton: nichts darf unten herausgucken
            feet.append(body_box()[0][1] - prop_box("box", "box_body")[0][1])
        if 2.75 < t < 3.0:
            ducked.append(hidden(direction))
        if t > 3.15:
            gone.append(fin.action_size)
    check(f"Karton ({side}): er steht neben ihr, ihre Beine sind zu sehen", min(beside) > 0.03, round(min(beside), 3))
    check(f"Karton ({side}): sie springt von oben hinein", over and min(over) > 0, round(min(over), 3))
    check(f"Karton ({side}): Fuesse bleiben im Karton", min(feet) > 0, round(min(feet), 3))
    check(f"Karton ({side}): beim Zuklappen ist sie ganz drin", ducked and all(ducked), ducked.count(False))
    check(f"Karton ({side}): sie taucht bis zum Schluss nicht wieder auf", max(gone) < 0.02 and not fin._held_props(),
          max(gone))
    fin.stop()
    for _ in range(40):
        tick(direction)
check("Beenden bleibt unter der Notbremse", fin.phase_seconds(V.SHUTDOWN_ANIMATION, "A") + V.SHUTDOWN_WAVE_S + length + 1
      < V.SHUTDOWN_MAX_MS / 1000)

quit_called = []
check("Beenden-Szene startet", f._play_scene(V.SHUTDOWN_ANIMATION, V.SHUTDOWN_WAVE_S, state=V.STATE_SHUTDOWN_ANIM,
                                             on_end=lambda: quit_called.append(1)))
H.realtime(210, lambda i: (step(i), not quit_called)[1])
check("Beenden ruft quit", bool(quit_called))
check("Beenden: bei quit ist Finja nicht mehr zu sehen", fin.action_size < 0.02, fin.action_size)
fin.close()
H.finish()
