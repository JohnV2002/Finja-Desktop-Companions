"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_eating
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Essen mit echter Finja3D (Fake-Fenster, Echtzeit): passende Animation je Essen, Prop in der Hand, Ende in Idle.

  New in v0.10.0:
    - Laeuft auf der Test-Uhr (fake_clock) statt in Echtzeit.
    - Short Ribs: Bissstufen in der richtigen Reihenfolge, Mund geht auf, Knochen landen auf dem Teller.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Essen mit echter Finja3D (Fake-Fenster, Echtzeit): passende Animation je Essen, Prop in der Hand, Ende in Idle.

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

from PySide6.QtWidgets import QApplication
app = QApplication([])

import mod_loader
import vpet_app as V
from render3d import actions

H.fake_clock(V)

reg = mod_loader.load_mods()


class Stats:
    now_work = None


Window = H.window_class("_play_scene", "_advance_scene", "_end_scene", "_scene_slot_free", "_food_animation",
                        "_eat_scene")
f = Window()
f.brain_timer, f.action_timer, f.stats, f.logic = H.Timer(), H.Timer(), Stats(), H.Logic()
f.current_state = V.STATE_IDLE_SAFE_LOOP
f.current_walk_phase, f.is_walking_to_climb, f._peek_pending, f._scene = None, False, False, None
f._set_animation = lambda key: None
f._gait = "walk"
f.finja3d = fin = H.finja3d(reg)
f._prop_specs = reg.props()
fin.set_props(f._prop_specs)

foods = {food["id"]: food for food in reg.foods()}
want = {"wasser": "drink", "apfel": "eat", "kaffee": "drink", "sushi": "eat_sushi", "pan_fried_short_ribs": "eat_ribs",
        "mapo_tofu": "eat_bowl",
        "medizin": "drink"}
got = {fid: f._food_animation(foods[fid]) for fid in want if fid in foods}
check("Animation je Essen", got == want, got)
check("alle Essens-Animationen gibt es", all(f._food_animation(food) in reg.animations() for food in foods.values()))
check("Geschenk -> gift", f._food_animation({"type": "Gift", "prop": "gift"}) == "gift")
check("ohne Prop -> eat", f._food_animation({"type": "Meal"}) == "eat")
check("fehlende eigene Animation -> eat", f._food_animation({"type": "Food", "animation": "gibtsnicht", "prop": "apple"})
      == "eat")


def eat(food, seconds=16):
    f._eat_scene(food)
    if f._scene is None:
        return None, False
    shown = {"prop": False}

    def step(_i):
        if f._scene is not None and f.current_state == f._scene["state"]:
            f._advance_scene()
        fin.frame(1 / 30, "idle", 1, (120, 120))
        held = fin._held_props()
        shown["prop"] |= bool(held and held[0][1])
        return not (f._scene is None and f.current_state == V.STATE_IDLE_SAFE_LOOP and fin._action is None)

    done = H.realtime(int(seconds * 30), step)
    return (done / 30 if done < int(seconds * 30) else None), shown["prop"]


for fid in ("wasser", "sushi", "mapo_tofu", "pan_fried_short_ribs"):
    took, prop = eat(foods[fid])
    info(f"{foods[fid]['name']}: {'-' if took is None else round(took, 1)} s")
    check(f"{fid}: Szene endet in Idle, Brain an", took is not None and f.brain_timer.on, took)
    check(f"{fid}: Prop war in der Hand", prop)

# Short Ribs: jede Rippe wird sichtbar kleiner, der Mund geht dafuer auf, am Ende liegen drei Knochen da.
names = [part.name for part in fin.prop_model("short_ribs").parts]
for direction in (1, -1):
    fin.play("eat_ribs", "short_ribs")
    order, widest, before = [], 0.0, None
    total = fin.phase_seconds("eat_ribs", "A") + fin.phase_seconds("eat_ribs", "B") - V.FOOD_LOOP_TRIM_S
    for _ in range(int(total * 30)):
        fin.frame(1 / 30, "idle", direction, (64, 64))
        held = fin._held_props()
        placed = {names[index]: matrix[:3, 3] for index, matrix in held[0][1]} if held else {}
        widest = max(widest, fin.mouth.get("A", 0.0))
        bite = next((name for name in placed if name.startswith("bite_")), None)
        if bite != before:
            order.append(bite)
        before = bite
    side = "rechts" if direction == 1 else "links"
    check(f"Short Ribs {side}: Bissen fuer Bissen",
          [name for name in order if name] == ["bite_0", "bite_1", "bite_2", "bite_3"] + ["bite_0", "bite_2", "bite_3"] * 2,
          order)
    check(f"Short Ribs {side}: Mund geht zum Abbeissen auf", widest > 0.6, widest)
    check(f"Short Ribs {side}: am Ende nur Teller und Knochen", set(placed) == {"plate", "bone_1", "bone_2", "bone_3"},
          sorted(placed))
    fin.stop()
    for _ in range(60):
        fin.frame(1 / 30, "idle", 1, (64, 64))
check("Mund danach wieder zu", fin.mouth.get("A", 0.0) < 0.01, fin.mouth)


def mouth_ok(value):
    try:
        actions.parse({"id": "t", "phases": {"A": {"keys": [{"t": 0, "mouth": value}]}}})
    except ValueError:
        return False
    return True


check("mouth 0..1 gueltig, sonst abgelehnt", mouth_ok(0.9) and not mouth_ok(1.5) and not mouth_ok("auf"))

f.current_state = V.STATE_WALKING
f._eat_scene(foods["wasser"])
check("beim Laufen keine Ess-Szene", f._scene is None)
fin.close()
H.finish()
