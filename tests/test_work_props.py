"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_work_props
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Props auf dem Boden (stage) und die Arbeits-Animationen: Moebel stehen richtig, Haende an der Tastatur, nichts steckt ineinander.

  New in v0.10.0:
    - Kalligraphie, Malen lernen und Bildschirm putzen prueft test_work_art, Seilspringen test_work_rope, Zocken test_work_game.
    - Bugs fixen (work_bugfix), Finger im Laptop-Deckel.
    - Forschen (work_research): Finger nicht im Buch, Seite blaettert um.
    - Lernen (work_study): Haende am Buch, sie nickt ein und wacht wieder auf ("lids").
    - Neu: "animation" bei Arbeiten und "stage" (Props auf dem Boden) bei Animationen.

----------------------------------------------------------------------

Props auf dem Boden (stage) und die Arbeits-Animationen: Moebel stehen richtig, Haende an der Tastatur, nichts steckt ineinander.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import _harness as H
from _harness import check

import os

import numpy as np
from PySide6.QtWidgets import QApplication
app = QApplication([])

import mod_loader
import vpet_app as V
from render3d import actions

H.fake_clock(V)

# -- 1) Aufbau von "stage" pruefen --
KEY = {"t": 0, "hips": [0, 0, 0]}


def problem(**fields):
    """Fehlertext von actions.parse oder None, wenn die Animation gueltig ist."""
    key = dict(KEY, **({"props": fields.pop("props")} if "props" in fields else {}))
    try:
        actions.parse({"id": "x", "phases": {"A": {"keys": [key]}}, **fields})
    except ValueError as error:
        return str(error)
    return None


def problem_key(**fields):
    """Wie problem(), aber fuer Felder eines Keys."""
    try:
        actions.parse({"id": "x", "phases": {"A": {"keys": [dict(KEY, **fields)]}}})
    except ValueError as error:
        return str(error)
    return None


STAGE = {"tisch": "desk"}
check("stage mit move/turn/scale gueltig",
      problem(stage=STAGE, props={"tisch": {"move": [0, 0, 0.3], "turn": [0, 180, 0], "scale": 0.8}}) is None)
check("stage-Name darf keine Hand sein", problem(stage={"left": "desk"}) is not None)
check("stage braucht Prop-ids", problem(stage={"tisch": 3}) is not None)
check("hoechstens 8 Props auf dem Boden", problem(stage={f"p{i}": "desk" for i in range(9)}) is not None)
check("Key fuer ein Prop, das es nicht gibt", problem(stage=STAGE, props={"stuhl": {"show": 1}}) is not None)
check("lids 0..1 gueltig, sonst abgelehnt", problem_key(lids=0.9) is None and problem_key(lids=1.5) is not None)
check("negative Groesse abgelehnt", problem(stage=STAGE, props={"tisch": {"scale": -1}}) is not None)

# -- 2) die mitgelieferten Daten passen zusammen --
reg = mod_loader.load_mods()
animations, props = reg.animations(), reg.props()
works = {w["id"]: w for w in reg.works()}
missing = [w["id"] for w in works.values() if "animation" in w and w["animation"] not in animations]
check("jede Arbeits-Animation gibt es", not missing, missing)
WORK_ANIM = works["texten"].get("animation")
BUG_ANIM = works["bugs_fixen"].get("animation")
check("Texten, Bugs fixen, Streamen, Forschen, Lernen, Kalligraphie, Malen lernen, Putzen und Seilspringen haben eine Animation",
      all(works[w].get("animation") for w in ("texten", "bugs_fixen", "streamen", "forschen", "lernen",
                                              "kalligraphie", "malen_lernen", "bildschirm_putzen", "seilspringen")))
stages = {ref for w in works.values() if "animation" in w for ref in animations[w["animation"]].stage.values()}
check("ihre Props gibt es", stages <= set(props), stages - set(props))

# -- 3) am Tisch: Laptop steht auf der Platte, Haende ueber der Tastatur (auch gespiegelt) --
os.environ.setdefault("FINJA_TEST_DRAW_EVERY", "30")     # hier zaehlen Haltungen, nicht Pixel
fin = H.finja3d(reg)
fin.set_props(props)


def world(prop_id, matrices):
    """(unten, oben) des Props im Modellraum, aus seinen Eckpunkten."""
    prop = fin.prop_model(prop_id)
    low, high = np.minimum(prop.low, prop.high), np.maximum(prop.low, prop.high)
    corners = np.array([(x, y, z, 1.0) for x in (low[0], high[0]) for y in (low[1], high[1])
                        for z in (low[2], high[2])])
    base = matrices[0][1] @ np.linalg.inv(prop.parts[0].rest)
    points = (base @ corners.T).T[:, :3]
    return points.min(axis=0), points.max(axis=0), base


# Was auf dem Tisch steht: wo die Haende hingehoeren (Prop-Raum) und wie weit sie davon weg sein duerfen.
WORKTOP = {"laptop": ((0.0, 0.023, -0.038), 0.12), "monitor_keyboard": ((0.0, 0.031, 0.16), 0.12),
           "book_red": ((0.0, 0.047, -0.07), 0.15), "book_green": ((0.0, 0.03, -0.1), 0.15)}     # steht: Unterkante
STUDY_ANIM = works["lernen"].get("animation")
RESEARCH_ANIM = works["forschen"].get("animation")
STREAM_ANIM = works["streamen"].get("animation")
for anim_id, direction in ((a, d) for a in (WORK_ANIM, STREAM_ANIM, RESEARCH_ANIM, STUDY_ANIM) for d in (1, -1)):
    fin.play(anim_id)
    H.realtime(int(fin.phase_seconds(anim_id, "A") * 30),      # A endet mit den Haenden am Geraet
               lambda i: fin.frame(1 / 30, "idle", direction, (16, 16)))
    stage = animations[anim_id].stage
    placed = {stage[name]: m for name, (_handle, m) in zip(stage, fin._held_props())}
    where = f"{anim_id}, {'rechts' if direction == 1 else 'links'}"
    tool = next(iter(set(placed) & set(WORKTOP)), None)
    check(f"Stuhl, Tisch und Geraet stehen da ({where})", {"chair", "desk"} <= set(placed) and tool is not None, set(placed))
    desk_low, desk_high, _ = world("desk", placed["desk"])
    tool_low, _high, tool_space = world(tool, placed[tool])
    check(f"Tisch steht auf dem Boden ({where})", abs(desk_low[1]) < 0.01, desk_low[1])
    check(f"{tool} steht auf dem Tisch ({where})", abs(tool_low[1] - desk_high[1]) < 0.02, (tool_low[1], desk_high[1]))
    spot, reach = WORKTOP[tool]
    target = (tool_space @ np.array((*spot, 1.0)))[:3]
    for hand, (node, frame) in fin._palms.items():
        off = (fin.pose.globals[node] @ frame)[:3, 3] - target
        check(f"Hand {hand} am Geraet ({where})", np.linalg.norm(off) < reach and off[1] > 0, off.round(3).tolist())
    fin.stop()
    H.realtime(40, lambda i: fin.frame(1 / 30, "idle", direction, (16, 16)))
check("nach stop() ist alles weggeraeumt", not fin._held_props())

# Eine ganze Schleife: keine Fingerspitze kommt hinten aus dem Laptop-Deckel; beim Bugfixen rauft sie sich die Haare.
TIPS = [i for i in (fin.pose.node(f"{finger}.{side}.03") for finger in ("Index", "Middle", "Ring", "Little")
                    for side in "LR") if i >= 0]
HEAD = fin.pose.node("Head")
for anim_id in (WORK_ANIM, BUG_ANIM):
    fin.play(anim_id)
    H.realtime(int(fin.phase_seconds(anim_id, "A") * 30) + 1, lambda i: fin.frame(1 / 30, "idle", 1, (16, 16)))
    names = list(animations[anim_id].stage)
    poked, hair = [], 0
    for i in range(int(fin.phase_seconds(anim_id, "B") * 30)):
        fin.frame(1 / 30, "idle", 1, (16, 16))
        placed = dict(zip(names, (m for _handle, m in fin._held_props())))
        to_laptop = np.linalg.inv(world("laptop", placed["laptop"])[2])
        for node in TIPS:
            x, y, z = (to_laptop @ fin.pose.globals[node] @ np.array((0.0, 0.018, 0.0, 1.0)))[:3]
            back = -0.084 - (y - 0.033) * 0.23          # Rueckseite des schraegen Deckels
            if abs(x) < 0.16 and 0.0 < y < 0.21 and -0.17 < z < back:
                poked.append((round(i / 30, 2), round(float(back - z), 3)))
        hair += all((fin.pose.globals[node] @ frame)[1, 3] > fin.pose.globals[HEAD][1, 3] + 0.08
                    for node, frame in fin._palms.values())
    check(f"{anim_id}: keine Finger durch den Deckel", not poked, poked[:4])
    if anim_id == BUG_ANIM:
        check("Bugs fixen: beide Haende am Kopf (Haare raufen, Jubel)", hair > 45, hair)
    fin.stop()
    H.realtime(40, lambda i: fin.frame(1 / 30, "idle", 1, (16, 16)))

# Forschen: keine Fingerspitze steckt im Buch, und die lose Seite wandert von rechts nach links.
# Eine Idle-Geste laeuft gerade: Sie darf die Haende der Animation nicht verdrehen.
fin.start_gesture("haende_vorn", 20.0)
H.realtime(30, lambda i: fin.frame(1 / 30, "idle", 1, (16, 16)))
fin.play(RESEARCH_ANIM)
H.realtime(int(fin.phase_seconds(RESEARCH_ANIM, "A") * 30) + 1, lambda i: fin.frame(1 / 30, "idle", 1, (16, 16)))
names, frames = list(animations[RESEARCH_ANIM].stage), int(fin.phase_seconds(RESEARCH_ANIM, "B") * 30)
poked, turns = [], []
for i in range(frames):
    fin.frame(1 / 30, "idle", 1, (16, 16))
    parts = dict(zip(names, (m for _handle, m in fin._held_props())))["book"]
    to_book = np.linalg.inv(world("book_red", parts)[2])
    for node in TIPS:
        x, y, z = (to_book @ fin.pose.globals[node] @ np.array((0.0, 0.018, 0.0, 1.0)))[:3]
        if abs(x) < 0.105 and abs(z) < 0.145 and y < 0.047 - 0.004:
            poked.append((round(i / 30, 2), round(float(0.047 - y), 3)))
    if len(parts) > 1:                              # Seite ist sichtbar: wohin zeigt ihre freie Kante?
        side = float((to_book @ parts[1][1])[0, 0])
        if not turns or i > turns[-1][0] + 1:
            turns.append([i, side, side])
        turns[-1][0], turns[-1][2] = i, side
check("Forschen: keine Finger im Buch, auch mit laufender Idle-Geste", not poked, poked[:4])
check("Forschen: Seite blaettert dreimal von rechts nach links",
      len(turns) == 3 and all(first < -0.9 and last > 0.9 for _i, first, last in turns), turns)
fin.stop()
H.realtime(40, lambda i: fin.frame(1 / 30, "idle", 1, (16, 16)))

# Lernen: Sie nickt ein (Augen laenger zu als beim Blinzeln, Kopf sinkt) und ist am Ende wieder wach.
fin.play(STUDY_ANIM)
H.realtime(int(fin.phase_seconds(STUDY_ANIM, "A") * 30) + 1, lambda i: fin.frame(1 / 30, "idle", 1, (16, 16)))
asleep, awake_y, asleep_y = 0, [], []
for i in range(int(fin.phase_seconds(STUDY_ANIM, "B") * 30)):
    fin.frame(1 / 30, "idle", 1, (16, 16))
    top = float((fin.pose.globals[HEAD] @ np.linalg.inv(fin.pose.rest_globals[HEAD]) @ np.array((0, 1.25, 0.1, 1)))[1])
    closed = fin._action_lids > 0.85
    asleep += closed
    (asleep_y if closed else awake_y).append(top)
check("Lernen: sie nickt ein", asleep > 30, asleep)
check("Lernen: dabei sinkt der Kopf", asleep_y and np.mean(asleep_y) < np.mean(awake_y) - 0.03)
check("Lernen: am Ende ist sie wieder wach", fin._action_lids < 0.05, fin._action_lids)
fin.stop()
H.realtime(40, lambda i: fin.frame(1 / 30, "idle", 1, (16, 16)))
check("nach der Animation sind die Augen wieder frei", fin._action_lids < 0.01, fin._action_lids)

# Augen zu: beim Blinzeln, im Schlaf und mit "lids" 1 bleibt der Lidschluss bei dem Wert der Figur (Wimpern sichtbar).
limit = reg.character("finja").lid_closed
check("Finja hat einen eigenen Lidschluss", 0.8 < limit < 1.0, limit)
for mood in ("normal", "tired", "ill"):         # Sleepy bewegt die Lider auch: Beim Blinzeln muss es weichen
    fin.set_mood(mood)
    for _ in range(120):
        fin.frame(1 / 30, "idle", 1, (16, 16))
    fin._blink_start = None
    fin.blink()
    peak, sleepy = 0.0, 1.0
    for _ in range(20):
        fin.frame(1 / 60, "idle", 1, (16, 16))
        if max(fin.lids) > peak:
            peak, sleepy = max(fin.lids), fin._face_weights().get("Sleepy", 0.0)
    check(f"Blinzeln schliesst bis zum Wert der Figur ({mood})", abs(peak - limit) < 0.02 and sleepy < 0.02,
          (peak, sleepy))
fin.set_mood("normal")
for _ in range(120):
    fin.frame(1 / 30, "sleep", 1, (16, 16))
check("Schlaf: Augen zu, Wimpern bleiben", all(abs(lid - limit) < 1e-6 for lid in fin.lids), fin.lids)
fin.close()
H.finish()
