"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_eating
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.9.0
  Description: Essen mit echter Finja3D (Fake-Fenster, Echtzeit): passende Animation je Essen, Prop in der Hand, Ende in Idle.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.
    - Laeuft auf der Test-Uhr (fake_clock) statt in Echtzeit.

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


for fid in ("wasser", "sushi", "pan_fried_short_ribs"):
    took, prop = eat(foods[fid])
    info(f"{foods[fid]['name']}: {'-' if took is None else round(took, 1)} s")
    check(f"{fid}: Szene endet in Idle, Brain an", took is not None and f.brain_timer.on, took)
    check(f"{fid}: Prop war in der Hand", prop)

f.current_state = V.STATE_WALKING
f._eat_scene(foods["wasser"])
check("beim Laufen keine Ess-Szene", f._scene is None)
fin.close()
H.finish()
