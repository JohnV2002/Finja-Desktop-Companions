"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_work_art
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Arbeiten mit Pinsel und Putzhandschuh (Kalligraphie, Malen lernen, Bildschirm putzen): Spitze und Handschuh treffen, nichts steckt ineinander.

  New in v0.10.0:
    - Kalligraphie (work_calligraphy): Pinselspitze auf dem Papier und im Tuschestein, Zeichen wandern mit.
    - Malen lernen (work_paint): Pinsel an der Leinwand und in der Palette, das Bild waechst Schicht fuer Schicht.
    - Bildschirm putzen (work_clean): Pfotenabdruecke entstehen unter der Hand und verschwinden unter dem Handschuh.

----------------------------------------------------------------------

Arbeiten mit Pinsel und Putzhandschuh (Kalligraphie, Malen lernen, Bildschirm putzen): Spitze und Handschuh treffen, nichts steckt ineinander.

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

H.fake_clock(V)
reg = mod_loader.load_mods()
works, animations = {work["id"]: work for work in reg.works()}, reg.animations()
os.environ.setdefault("FINJA_TEST_DRAW_EVERY", "30")     # hier zaehlen Haltungen, nicht Pixel
fin = H.finja3d(reg)
fin.set_props(reg.props())
TIPS = [i for i in (fin.pose.node(f"{finger}.{side}.03") for finger in ("Index", "Middle", "Ring", "Little")
                    for side in "LR") if i >= 0]

# Kalligraphie: Die Pinselspitze schreibt auf dem Papier (nicht darunter oder in der Luft) und holt Tusche.
CALLI_ANIM = works["kalligraphie"].get("animation")
BRUSH = fin.prop_model("brush")
BRUSH_TIP = np.linalg.inv(BRUSH.parts[0].rest) @ np.array((0.0, float(BRUSH.high[1]), 0.0, 1.0))
PAPER_Y = 0.003
# Finjas linker Arm ist nicht genau das Spiegelbild des rechten (Knochen bis 1 cm daneben): Der Pinsel liegt
# deshalb in der Mitte, rechts etwas hoeher und links etwas tiefer. Mehr als das ist ein Fehler.
for direction in (1, -1):
    where = "rechts" if direction == 1 else "links"
    fin.play(CALLI_ANIM)
    H.realtime(int(fin.phase_seconds(CALLI_ANIM, "A") * 30) + 1,
               lambda i: fin.frame(1 / 30, "idle", direction, (16, 16)))
    names = list(animations[CALLI_ANIM].props)
    heights, deep, dips, glyphs = [], [], 0, set()
    for i in range(int(fin.phase_seconds(CALLI_ANIM, "B") * 30)):
        fin.frame(1 / 30, "idle", direction, (16, 16))
        placed = dict(zip(names, (m for _handle, m in fin._held_props())))
        tip = placed["right"][0][1] @ BRUSH_TIP
        x, y, z = (np.linalg.inv(placed["scroll"][0][1]) @ tip)[:3]
        if abs(x) < 0.08 and -0.29 < z < -0.17 and y < PAPER_Y + 0.02:
            heights.append(float(y) - PAPER_Y)
        ink = (np.linalg.inv(placed["inkstone"][0][1]) @ tip)[:3]
        dips += abs(ink[0]) < 0.05 and abs(ink[2]) < 0.036 and 0.0 < ink[1] < 0.02
        for node in TIPS:
            q = (np.linalg.inv(placed["scroll"][0][1]) @ fin.pose.globals[node] @ np.array((0, 0.018, 0, 1.0)))[:3]
            if -0.43 < q[2] < 0.0 and q[1] < -0.004:
                deep.append((round(i / 30, 2), round(float(q[1]), 3)))
        glyphs.add(len(placed["scroll"]) - 1)
    check(f"Kalligraphie: Pinselspitze schreibt auf dem Papier ({where})",
          len(heights) > 60 and min(heights) > -0.018 and abs(np.mean(heights)) < 0.007,
          (len(heights), round(min(heights, default=9), 4), round(float(np.mean(heights or [9])), 4)))
    check(f"Kalligraphie: sie holt Tusche ({where})", dips >= 3, dips)
    check(f"Kalligraphie: keine Finger im Tisch ({where})", not deep, deep[:4])
    check(f"Kalligraphie: zwei oder drei Zeichen auf der Rolle ({where})", glyphs == {2, 3}, glyphs)
    fin.stop()
    H.realtime(40, lambda i: fin.frame(1 / 30, "idle", direction, (16, 16)))
# Malen lernen: Das Bild waechst Schicht fuer Schicht, waehrend der Pinsel an der Leinwand ist; am Ende ist es leer.
PAINT_ANIM = works["malen_lernen"].get("animation")
EASEL, BRISTLES, PALETTE = (fin.prop_model(name) for name in ("easel", "paint_brush", "palette"))
CANVAS_Z = 0.0535
for direction in (1, -1):
    where = "rechts" if direction == 1 else "links"
    fin.play(PAINT_ANIM)
    H.realtime(int(fin.phase_seconds(PAINT_ANIM, "A") * 30) + 1,
               lambda i: fin.frame(1 / 30, "idle", direction, (16, 16)))
    layers, gaps, dips, deep = [], [], 0, 0
    for i in range(int(fin.phase_seconds(PAINT_ANIM, "B") * 30)):
        fin.frame(1 / 30, "idle", direction, (16, 16))
        brush, palette, easel = (m for _handle, m in fin._held_props())      # "whirl" ersetzt "easel" beim Wirbeln
        layers.append(len(easel) - 2)
        to_easel = np.linalg.inv(easel[0][1] @ np.linalg.inv(EASEL.parts[0].rest))
        tip = brush[0][1] @ np.linalg.inv(BRISTLES.parts[0].rest) @ np.array((0, float(BRISTLES.high[1]), 0, 1.0))
        x, y, z = (to_easel @ tip)[:3]
        if len(layers) > 1 and layers[-1] > layers[-2]:
            gaps.append(round(float(z - CANVAS_Z), 3) if abs(x) < 0.3 and 0.45 < y < 1.2 else 9.0)
        spot = (np.linalg.inv(palette[0][1] @ np.linalg.inv(PALETTE.parts[0].rest)) @ tip)[:3]
        dips += abs(spot[0]) < 0.1 and abs(spot[2]) < 0.07 and 0.0 < spot[1] < 0.045
        for node in TIPS:
            fx, fy, fz = (to_easel @ fin.pose.globals[node] @ np.array((0, 0.018, 0, 1.0)))[:3]
            deep += abs(fx) < 0.3 and 0.45 < fy < 1.19 and -0.02 < fz < 0.045
    check(f"Malen: sieben Schichten nacheinander, dann ein leeres Blatt ({where})",
          max(layers) == 7 and layers[0] == layers[-1] == 0 and len(gaps) == 7, (max(layers), layers[-1], gaps))
    check(f"Malen: bei jeder neuen Schicht ist der Pinsel an der Leinwand ({where})",
          gaps and max(abs(gap) for gap in gaps) < 0.045, gaps)
    check(f"Malen: sie tunkt den Pinsel ein ({where})", dips >= 12, dips)
    check(f"Malen: keine Finger in der Leinwand ({where})", deep <= 2, deep)
    fin.stop()
    H.realtime(40, lambda i: fin.frame(1 / 30, "idle", direction, (16, 16)))
# Bildschirm putzen: Jeder Pfotenabdruck entsteht unter der freien Hand und verschwindet unter dem Schwamm.
CLEAN_ANIM = works["bildschirm_putzen"].get("animation")
GLOVE = fin.prop_model("sponge")
PAW, STAR = (fin._prop(name)[1] for name in ("paw_print", "sparkle"))
for direction in (1, -1):
    where = "rechts" if direction == 1 else "links"
    gloved, bare = ("right", "left") if direction == 1 else ("left", "right")
    tips = [fin.pose.node(f"{finger}.{gloved[0].upper()}.03") for finger in ("Index", "Middle", "Ring", "Little")]
    fin.play(CLEAN_ANIM)
    H.realtime(int(fin.phase_seconds(CLEAN_ANIM, "A") * 30) + 1,
               lambda i: fin.frame(1 / 30, "idle", direction, (16, 16)))
    before, taps, wipes, stars, outside, most = {}, [], [], set(), [], 0
    for i in range(int(fin.phase_seconds(CLEAN_ANIM, "B") * 30)):
        fin.frame(1 / 30, "idle", direction, (16, 16))
        paws, glove = {}, None
        for handle, parts in fin._held_props():
            spot = parts[0][1][:3, 3]
            if handle is PAW:
                paws[tuple(np.round(spot[:2], 2))] = spot
            elif handle is STAR:
                stars.add(tuple(np.round(spot[:2], 2)))
            else:
                glove = parts[0][1] @ np.linalg.inv(GLOVE.parts[0].rest)
        palms = {side: fin.pose.globals[fin._palms[side][0]] @ fin._palms[side][1] for side in (gloved, bare)}
        taps += [round(float(np.linalg.norm(paws[k][:2] - palms[bare][:2, 3])), 3) for k in paws if k not in before]
        middle = (glove @ np.append((GLOVE.low + GLOVE.high) / 2, 1.0))[:2]
        wipes += [round(float(np.linalg.norm(before[k][:2] - middle)), 3) for k in before if k not in paws]
        before, most = paws, max(most, len(paws))
        for node in tips:
            q = (np.linalg.inv(glove) @ fin.pose.globals[node] @ np.array((0, 0.018, 0, 1.0)))[:3]
            if np.linalg.norm(np.maximum(0, np.abs(q - (GLOVE.low + GLOVE.high) / 2) - (GLOVE.high - GLOVE.low) / 2)) > 0.035:
                outside.append((round(i / 30, 2), np.round(q, 3).tolist()))
    check(f"Putzen: drei Pfotenabdruecke, am Ende ist die Scheibe sauber ({where})",
          most == len(taps) == len(wipes) == 3 and not before, (most, taps, wipes))
    check(f"Putzen: jeder Abdruck entsteht unter der freien Hand ({where})", taps and max(taps) < 0.05, taps)
    check(f"Putzen: jeder Abdruck verschwindet unter dem Schwamm ({where})", wipes and max(wipes) < 0.09, wipes)
    check(f"Putzen: es funkelt an allen drei Stellen ({where})", len(stars) == 3, stars)
    check(f"Putzen: die Finger liegen am Schwamm ({where})", not outside, outside[:3])
    fin.stop()
    H.realtime(40, lambda i: fin.frame(1 / 30, "idle", direction, (16, 16)))
check("nach stop() ist alles weggeraeumt", not fin._held_props())
fin.close()
H.finish()
