"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_newyear
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Neujahr: Wunderkerze, Raketen, Feuerwerk, Bildrand, Datum und einmal pro Jahr.

  New in v0.10.0:
    - Neu.

----------------------------------------------------------------------

Neujahr: Wunderkerze, Raketen, Feuerwerk, Bildrand, Datum und einmal pro Jahr.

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

import datetime
import threading
from types import SimpleNamespace

import numpy as np
from PySide6.QtWidgets import QApplication
app = QApplication([])

import mod_loader
import pet_dialogue
import ui_text
import vpet_app as V
from pet_settings import DEFAULTS, PetSettings

H.fake_clock(V)
reg = mod_loader.load_mods()
ui_text.install(reg, "de")
fin = H.finja3d(reg, 256)
fin.set_props(reg.props())
fin.set_mood("happy")
ANIM = V.NEWYEAR_ANIMATION
STEP = 1 / 30
A, B, C = (fin.phase_seconds(ANIM, p) for p in "ABC")
COLOURS = ("pink", "gold", "blue")
(FIREWORK, firework), (ROCKET, _), (SPARKLER, sparkler) = ((fin._prop(n)[1], fin.prop_model(n))
                                                          for n in ("firework", "rocket", "sparkler"))
PARTS = {i: n for n, i in firework.names.items()}
SPARKS = {sparkler.names["spark_a"], sparkler.names["spark_b"]}


def tick(direction, size=64):
    return fin.frame(STEP, "idle", direction, (size, size))


def feet():
    return np.array([fin.pose.globals[fin.pose.node(side + "Foot")][:3, 3] for side in ("Left", "Right")])


for direction, label in ((1, "rechts"), (-1, "links")):
    fin.stop()
    for _ in range(60):
        tick(direction)
    fin.play(ANIM)
    start, slide, edge, early, burning = feet(), 0.0, 0, 0, []
    shots, flights, top = {}, [], []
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
        slide = max(slide, float(np.abs(feet() - start).max()))
        b = now + STEP - A
        for handle, parts in fin._held_props():
            inside = 0 <= b <= B
            if handle == FIREWORK:
                early += not inside
                visible = [PARTS[k] for k, _m in parts]
                x = (fin.model_matrix() @ parts[0][1])[0, 3] if parts else 0.0
                shots.setdefault((visible[0].split("_")[0], x > 0) if visible else None, []).append((b, visible))
            elif handle == ROCKET:
                early += not inside
                flights.append((b, (fin.model_matrix() @ parts[0][1])[1, 3]))
            elif handle == SPARKLER and inside:
                tip = next((m for k, m in parts if k in SPARKS), None)
                burning.append((b, tip is not None))
                if tip is not None:
                    top.append((fin.model_matrix() @ tip @ [0, 0.21, 0, 1])[1])
    shots.pop(None, None)
    info(f"{label}: Fuesse (mm)", round(slide * 1000, 1), "Rand", edge, "Funken (m)", round(min(top), 2), round(max(top), 2))
    check(f"Feuerwerk ({label}): drei Farben, links und rechts", {c for c, _ in shots} == set(COLOURS)
          and {side for _, side in shots} == {True, False}, list(shots))
    check(f"Feuerwerk ({label}): immer nur ein Bild je Rakete zu sehen",
          max(len(v) for seen in shots.values() for _, v in seen) == 1)
    check(f"Feuerwerk ({label}): geht von klein nach gross auf",
          all(seen[0][1][0].endswith("_1") for seen in shots.values()), {k: v[0][1] for k, v in shots.items()})
    rise = [y for t, y in flights if t < 4.2]
    first = min(t for seen in shots.values() for t, _ in seen)
    check(f"Raketen ({label}): steigen auf, dann knallt es", rise[-1] - rise[0] > 0.7 and min(np.diff(rise)) > -0.01
          and 0 <= first - max(t for t, _ in flights if t < 4.2) < 0.15, (rise[0], rise[-1], first))
    lit = [t for t, on in burning if on]
    check(f"Wunderkerze ({label}): brennt erst nach dem Anzuenden und geht am Ende aus",
          lit[0] > 0.1 and lit[-1] < B - 0.2 and len(lit) > 300, (lit[0], lit[-1], len(lit)))
    check(f"Wunderkerze ({label}): Funken bleiben oben, weg vom Rock", min(top) > 0.75, round(min(top), 2))
    check(f"Neujahr ({label}): Raketen und Feuerwerk nur in B", early == 0, early)
    check(f"Neujahr ({label}): Fuesse bleiben am Boden, auch beim Wippen", slide < 0.008, round(slide, 4))
    check(f"Neujahr ({label}): nichts wird am Rand abgeschnitten", edge < 40, edge)
    check(f"Neujahr ({label}): danach ist sie wieder frei", fin.action is None, fin.action)

# --- In der App: wann sie feiert ---
Window = H.window_class("_play_scene", "_advance_scene", "_end_scene", "_newyear_due", "_newyear_tick", "_play_newyear",
                        "_bubble_event", "_react_3d")


class Now(datetime.datetime):
    value = None

    @classmethod
    def now(cls, tz=None):
        return cls.value


V.datetime = SimpleNamespace(datetime=Now)


class WaitTimer(H.Timer):
    ms = None

    def start(self, *args):
        super().start(*args)
        self.ms = args[0]


def at(*when):
    Now.value = Now(*when)


said = []
f = Window()
f.brain_timer, f.action_timer, f.newyear_timer, f.logic = H.Timer(), H.Timer(), WaitTimer(), H.Logic()
f.finja3d = fin
f._set_animation = lambda key: None
f._current_voice_lang = lambda: "de"
f._overlay_anchor = lambda **k: SimpleNamespace(x=lambda: 0, y=lambda: 0)
f._bubble_ms = lambda text: 1000
f.bubble = SimpleNamespace(say=lambda text, *a, **k: said.append(text))
f.stats = SimpleNamespace(now_work=None)
f._tts_lock = threading.Lock()
f.settings = PetSettings()
f.settings.save = lambda *a, **k: None
f._scene, f.current_state = None, V.STATE_IDLE_SAFE_LOOP


def tick_at(*when):
    """Kalender-Uhr einmal klingeln lassen. Rueckgabe: hat sie gefeiert?"""
    at(*when)
    said.clear()
    f._newyear_tick()
    return bool(said)


def reset(state=V.STATE_IDLE_SAFE_LOOP):
    fin.stop()
    f._scene, f.current_state = None, state


check("Einstellung: neu ist 0, gilt als Zahl", DEFAULTS["newyear_seen"] == 0
      and PetSettings({"newyear_seen": 2027}).get("newyear_seen") == 2027)
check("Vorher im Dezember: nichts, naechster Blick in einer Stunde", not tick_at(2026, 12, 31, 15, 0)
      and f.newyear_timer.ms == V.NEWYEAR_CHECK_MS, f.newyear_timer.ms)
check("Silvester 23:59:30: wartet genau bis Mitternacht", not tick_at(2026, 12, 31, 23, 59, 30)
      and f.newyear_timer.ms == 30000, f.newyear_timer.ms)
f.stats.now_work = object()
check("Mitternacht, aber sie arbeitet: gleich noch mal", not tick_at(2027, 1, 1) and f.newyear_timer.ms == V.NEWYEAR_RETRY_MS)
f.stats.now_work = None
reset(V.STATE_SLEEP_LOOP)
check("Sie schlaeft: nicht wecken", not tick_at(2027, 1, 1, 4) and f.newyear_timer.ms == V.NEWYEAR_RETRY_MS)
reset()
with f._tts_lock:
    check("Sie redet gerade: nicht dazwischenplatzen", not tick_at(2027, 1, 1))
f._play_scene("sit", 5.0)
check("Mitternacht in einer Idle-Geste: sie feiert sofort", tick_at(2027, 1, 1) and f._scene["id"] == ANIM)
check("Der Gruss nennt das Jahr", "2027" in said[0], said)
check("Gemerkt, danach ist Ruhe", f.settings.get("newyear_seen") == 2027 and f.newyear_timer.ms == V.NEWYEAR_CHECK_MS)


def step(_i):
    f._advance_scene()
    tick(1)
    return f._scene is not None


ticks = H.realtime(int((A + B + C + 3) * 30), step)
check("Szene laeuft genau einmal ganz durch und endet im Idle", abs(ticks / 30 - (A + B + C)) < 0.4
      and f.current_state == V.STATE_IDLE_SAFE_LOOP, round(ticks / 30, 1))
check("Neustart am selben Tag: nicht noch mal", not tick_at(2027, 1, 1, 18))
f.settings.set("newyear_seen", 2026)
check("Erst am 3. Januar gestartet: wird nachgeholt", tick_at(2027, 1, 3, 20))
reset()
f.settings.set("newyear_seen", 2026)
check("Am 4. Januar ist es vorbei", not tick_at(2027, 1, 4))
f.finja3d = None
check("Ohne 3D: nur der Gruss", tick_at(2028, 1, 1) and f._scene is None and "2028" in said[0], said)
check("Sprueche gibt es auf Deutsch und Englisch, alle mit Jahr",
      len(pet_dialogue.LINES["newyear"]) == len(pet_dialogue.LINES_EN["newyear"])
      and all("{year}" in s for s in pet_dialogue.LINES["newyear"] + pet_dialogue.LINES_EN["newyear"]))
fin.close()
H.finish()
