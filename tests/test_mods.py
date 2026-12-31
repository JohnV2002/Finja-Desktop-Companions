"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_mods
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: mod_loader: echte Mods laden, kaputte Mods ueberspringen, Overrides/Remove/Skin/Abschalten, Pfad-Ausbrueche.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

mod_loader: echte Mods laden, kaputte Mods ueberspringen, Overrides/Remove/Skin/Abschalten, Pfad-Ausbrueche.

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

import json
import os
import shutil
import tempfile

import mod_loader as M

# -- 1) die echten Mods --
reg = M.load_mods()
states = {m.id: m.state for m in reg.mods}
check("Core-Mod aktiv", states.get("finja.core") == "active", states)
check("keine Mod mit Fehler", all(s != "error" for s in states.values()), states)
food_ids = {f["id"] for f in reg.foods()}
check("Essen da (Wasser, Apfel, Sushi, Short Ribs)",
      {"wasser", "apfel", "sushi", "pan_fried_short_ribs"} <= food_ids, sorted(food_ids))
check("10 Arbeiten", len(reg.works()) == 10, len(reg.works()))
character = reg.character("finja")
check("Finja-Modell vorhanden", character is not None and os.path.isfile(character.model_path))
check("unbekannter Charakter -> Finja", reg.character("gibtsnicht").id == "finja")
props = reg.props()
check("Intro-Ball ist ein Prop", "j_apps_capsule" in props)
check("alle Props haben ihr Modell", all(os.path.isfile(path) for path, _grip in props.values()),
      [i for i, (path, _g) in props.items() if not os.path.isfile(path)])

# -- 2) Spielwiese mit kaputten und gueltigen Mods --
root = tempfile.mkdtemp(prefix="finja_mods_")
try:
    shutil.copytree("mods/0000_core", os.path.join(root, "0000_core"))

    def mod(folder, manifest, files):
        d = os.path.join(root, folder)
        os.makedirs(d, exist_ok=True)
        if manifest is not None:
            text = manifest if isinstance(manifest, str) else json.dumps(manifest)
            with open(os.path.join(d, "mod.json"), "w", encoding="utf-8") as fh:
                fh.write(text)
        for rel, data in files.items():
            p = os.path.join(d, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            if not isinstance(data, bytes):
                data = (data if isinstance(data, str) else json.dumps(data)).encode("utf-8")
            with open(p, "wb") as fh:
                fh.write(data)

    def base(mod_id, **content):
        return {"id": mod_id, "name": mod_id, "version": "1.0.0", "content": content}

    pizza = {"id": "pizza", "name": "Pizza", "type": "Meal", "price": 20, "exp": 1, "strength": 1, "food": 30,
             "drink": 0, "feeling": 5, "health": 0, "likability": 0}
    mod("snacks", base("lisa.snacks", foods=["f.json"]),
        {"f.json": [pizza, {"id": "apfel", "price": 99}, {"id": "medizin", "remove": True}]})
    mod("kaputt_json", base("x.json", foods=["f.json"]), {"f.json": "[{oops"})
    mod("ausbruch", base("x.escape", foods=["../0000_core/shop/foods.json"]), {})
    absolute = os.path.join(os.path.abspath(os.sep), "Windows", "win.ini")   # ein absoluter Pfad auf diesem PC
    mod("absolut", base("x.abs", foods=[absolute]), {})
    mod("tippfehler", base("x.typo", foods=["f.json"]), {"f.json": [dict(pizza, id="p2", prize=3)]})
    mod("unvollstaendig", base("x.part", foods=["f.json"]), {"f.json": [{"id": "neu", "name": "Neu", "price": 1}]})
    mod("halbgut", base("x.half", foods=["f.json"]),
        {"f.json": [dict(pizza, id="gut"), dict(pizza, id="schlecht", price=-5)]})
    mod("zz_doppelt", base("lisa.snacks", foods=[]), {})
    mod("aus", base("x.off", foods=["f.json"]), {"f.json": [dict(pizza, id="off_pizza")]})
    mod("model_weg", base("x.model", characters=["c.json"]), {"c.json": [{"id": "bob", "name": "Bob", "model": "bob.glb"}]})
    mod("model_raus", base("x.model2", characters=["c/c.json"]),
        {"c/c.json": [{"id": "eve", "name": "Eve", "model": "../../0000_core/characters/finja/Finja-Final.glb"}]})
    mod("skin", base("x.skin", characters=["c/c.json"]), {"c/c.json": [{"id": "finja", "model": "neu.glb"}], "c/neu.glb": b"y"})
    mod("keine_version", {"id": "x.nover", "name": "n"}, {})
    mod("notizen", None, {"liesmich.txt": "kein mod"})
    mod("zahl_nan", base("x.nan", works=["w.json"]), {"w.json": '[{"id":"lernen","time":NaN}]'})

    reg = M.load_mods(root, disabled=["x.off", "finja.core"])
    state = {m.folder: m.state for m in reg.mods}
    expect = {"0000_core": "active", "snacks": "active", "kaputt_json": "error", "ausbruch": "error", "absolut": "error",
              "tippfehler": "error", "unvollstaendig": "error", "halbgut": "error", "zz_doppelt": "error",
              "aus": "disabled", "model_weg": "error", "model_raus": "error", "skin": "active",
              "keine_version": "error", "zahl_nan": "error"}
    check("jede Spielwiesen-Mod im richtigen Zustand", state == expect,
          {k: (state.get(k), v) for k, v in expect.items() if state.get(k) != v})
    check("Core laesst sich nicht abschalten", state.get("0000_core") == "active")
    foods = {f["id"]: f for f in reg.foods()}
    check("neue Pizza, Apfel-Override behaelt Namen", "pizza" in foods and foods["apfel"]["price"] == 99
          and foods["apfel"]["name"] == "Apfel")
    check("remove, halb kaputte und abgeschaltete Mods wirken nicht",
          "medizin" not in foods and "gut" not in foods and "off_pizza" not in foods)
    check("Skin ersetzt nur das Modell", reg.character("finja").model_path.endswith("neu.glb")
          and reg.character("finja").name == "Finja")
    check("Skin erbt den Lidschluss des alten Modells nicht", reg.character("finja").lid_closed == 1.0,
          reg.character("finja").lid_closed)
    check("Arbeiten unveraendert", len(reg.works()) == 10)
finally:
    shutil.rmtree(root, ignore_errors=True)

empty = M.load_mods(os.path.join(H.ROOT, "gibtsnicht"))   # meldet VPET-503
check("ohne mods-Ordner: kein Absturz, keine Figur, kein Shop", empty.character() is None and not empty.foods())
H.finish()
