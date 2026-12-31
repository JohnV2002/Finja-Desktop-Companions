"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_release
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Release-Pruefung ohne Bauen: Dateiliste ohne Lecks und ohne Privates, wichtige Dateien dabei, models.json gueltig.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Release-Pruefung ohne Bauen: Dateiliste ohne Lecks und ohne Privates, wichtige Dateien dabei, models.json gueltig.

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

import re

import build_exe
import make_release

files = make_release.release_files()
leaks = make_release.find_leaks(H.ROOT, files)
info(f"{len(files)} Dateien in der Release-Liste")
check("keine Lecks (Pfade, Schluessel, private Daten)", not leaks, leaks)
norm = [f.replace("\\", "/") for f in files]
check("nichts aus private/", not [f for f in norm if f.startswith("private/")])
check("keine .env-Datei", not [f for f in norm if f.rsplit("/", 1)[-1] == ".env"])
check("keine Spielstaende, Logs oder Datenbanken",
      not [f for f in norm if re.search(r"(finja_save|finja_settings|\.log$|\.db$|diary)", f)])
must = ["vpet_app.py", "NOTICE.md", "assets/finja_vpet.ico", "mods/0000_core/props.json",
        "mods/0000_core/props/j_apps_capsule.glb", "mods/0000_core/texts/ui.json"]
check("wichtige Dateien dabei", all(m in norm for m in must), [m for m in must if m not in norm])

models = build_exe.load_models()
check("models.json passt zu den Dateinamen der App", len(models) >= 3)
bad = [m["id"] for m in models
       if not (re.fullmatch(r"[0-9a-f]{64}", m.get("sha256", "")) and re.fullmatch(r"[0-9a-f]{40}", m.get("rev", ""))
               and m.get("size", 0) > 0 and m.get("license") and m.get("repo") and m.get("dest"))]
check("jedes Modell mit fester Version, SHA-256, Groesse und Lizenz", not bad, bad)
with open("NOTICE.md", encoding="utf-8") as fh:
    notice = fh.read()
check("NOTICE nennt jede Modell-Lizenz", all(m["license"] in notice for m in models),
      [m["license"] for m in models if m["license"] not in notice])

# -- Modell-Ordner: im Setup waehlbar, die App liest ihn aus models_location.txt neben der exe --
import os
import tempfile

import app_paths

runtime = tempfile.mkdtemp(prefix="finja_runtime_")
location = os.path.join(runtime, app_paths.MODELS_LOCATION_FILE)
default = os.path.join(runtime, "models")
check("ohne Setup-Eintrag: models/ neben der exe", app_paths.models_dir(runtime) == default)
elsewhere = os.path.join(tempfile.gettempdir(), "KI Modelle", "Füchse")
with open(location, "w", encoding="utf-8-sig") as fh:      # wie das Setup, auch mit BOM und Umlauten
    fh.write(elsewhere + os.sep + "\r\n")
check("gewaehlter Ordner (UTF-8 mit BOM, Umlaute)", app_paths.models_dir(runtime) == os.path.normpath(elsewhere),
      app_paths.models_dir(runtime))
with open(location, "w", encoding="utf-8") as fh:
    fh.write(os.path.join("models", "woanders") + "\n")
check("relativer Eintrag wird ignoriert", app_paths.models_dir(runtime) == default)
with open(location, "w", encoding="utf-8") as fh:
    fh.write("\n")
check("leerer Eintrag wird ignoriert", app_paths.models_dir(runtime) == default)
with open(location, "wb") as fh:
    fh.write(b"\xff\xfe\x00kaputt")
check("kaputte Datei: Standard statt Absturz", app_paths.models_dir(runtime) == default)
check("Quellordner ohne Eintrag: wie bisher", app_paths.models_dir() == os.path.join(app_paths.RUNTIME_DIR, "models")
      or os.path.isfile(os.path.join(app_paths.RUNTIME_DIR, app_paths.MODELS_LOCATION_FILE)))

out = tempfile.mkdtemp(prefix="finja_build_")
include, code = build_exe.write_models_include(out, os.path.join(out, "dist"), models, web=True, with_stt=True)
with open(include, encoding="ascii") as fh:
    entries = fh.read()
with open(code, encoding="ascii") as fh:
    pascal = fh.read()
check("Setup legt Modelle in den gewaehlten Ordner", "{code:ModelDir}\\tts" in entries and "{app}" not in entries,
      entries[:200])
deleted = re.findall(r"DeleteFile\(AddBackslash\(Dir\) \+ '([^']+)'\)", pascal)
check("Aufraeumen loescht genau die Modell-Dateien",
      sorted(deleted) == sorted(build_exe.model_subdir(m) + "\\" + m["file"] for m in models), deleted)
check("Aufraeumen loescht nie ganze Ordner", "DelTree" not in pascal and "filesandordirs" not in entries)
with open(os.path.join("installer", "finja_vpet.iss"), encoding="utf-8") as fh:
    iss = fh.read()
check("Setup-Seite fuer den Modell-Ordner und Merker", all(s in iss for s in (
    "CreateInputDirPage", "SetPreviousData(PreviousDataKey, 'ModelDir'", "{#ModelsLocationFile}")))
H.finish()
