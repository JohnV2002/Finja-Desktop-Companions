"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  selftest
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Selbsttest der fertigen exe: prueft, ob alles Mitgelieferte da ist und laedt -- ohne Pet-Fenster, ohne Netz.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Selbsttest der fertigen exe: prueft, ob alles Mitgelieferte da ist und laedt -- ohne Pet-Fenster, ohne Netz.

    Finja Desktop Companions.exe --selftest [bericht.json]

Startet keine Server, speichert keine Einstellungen und sendet nichts. Schreibt einen JSON-Bericht (Standard:
selftest.json im Datenordner) und endet mit 0 (alles da) oder 1 (etwas Wichtiges fehlt). Gedacht fuer den Build
(build_exe.py ruft ihn auf) und fuer Fehlerberichte von Nutzern.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import time

import app_info
import app_paths
from exceptions import ApplicationStartupError, report_error



def _check_data_dir(app):
    app_paths.ensure_data_dir()
    with tempfile.NamedTemporaryFile(dir=app_paths.DATA_DIR, prefix="selftest_", delete=True) as handle:
        handle.write(b"ok")
    return {"data_dir_writable": True}


def _check_settings_and_texts(app):
    import mod_loader
    import ui_text
    from pet_settings import PetSettings
    settings = PetSettings()      # nur Standards, die Datei des Nutzers bleibt unberuehrt
    mods = mod_loader.load_mods()
    ui_text.install(mods, settings.get("ui_language"))
    missing = [key for key in ("settings.title", "menu.settings", "loading.start") if not ui_text.has(key)]
    if missing:
        raise ApplicationStartupError("Oberflaechen-Texte fehlen.", module="selftest", missing=missing)
    return {"mods": [m.id for m in mods.mods], "language": ui_text.language(), "characters": len(mods.characters())}


def _check_manifest(app):
    with open(app.selftest_manifest[0], encoding="utf-8") as handle:
        manifest = json.load(handle)
    problems = app.selftest_manifest[1](manifest)
    return {"animations": len(manifest), "problems": len(problems)}


def _check_3d(app):
    import mod_loader
    from render3d.finja3d import Finja3D
    mods = mod_loader.load_mods()
    character = mods.character("finja")
    started = time.perf_counter()
    figure = Finja3D(character.model_path, max_texture=256, animations=mods.animations())
    try:
        image = figure.frame(1 / 30, "idle", 1, (128, 128))
    finally:
        figure.close()
    return {"frame": [image.width(), image.height()], "seconds": round(time.perf_counter() - started, 2)}


def _check_ocr(app):
    from PIL import Image, ImageDraw
    from voice import omni_ocr
    result = {}
    for model in omni_ocr.MODELS:
        omni_ocr.configure(model)
        image = Image.new("RGB", (480, 90), "white")
        ImageDraw.Draw(image).text((20, 30), "Hello Finja 123", fill="black", font_size=32)
        started = time.perf_counter()
        text = omni_ocr.read_text(image, downscale=False)
        result[model] = {"text": text, "seconds": round(time.perf_counter() - started, 2)}
    omni_ocr.configure(omni_ocr.DEFAULT_MODEL)
    return result


def _check_brain(app):
    from voice import brain
    # Provider aus dem privaten Plugin-Paket duerfen in einer oeffentlichen exe nie auftauchen.
    leaked = [p for p, plugin in brain.PLUGINS.items()
              if type(plugin).__module__.split(".")[0] == brain.PLUGIN_PACKAGE]
    if leaked and app_paths.FROZEN:
        raise ApplicationStartupError("Private Provider in der oeffentlichen exe.", module="selftest", leaked=leaked)
    return {"providers": brain.provider_ids(), "default": brain.DEFAULT_PROVIDER}


def _check_keyring(app):
    import secrets_store
    if not secrets_store.available():
        return {"keyring": None}
    import keyring
    return {"keyring": type(keyring.get_keyring()).__name__}


def _check_voice(app):
    from voice import stt_client, tts_client
    return {
        "tts_server": os.path.isfile(tts_client._TTS_SERVER_EXE),
        "tts_model": os.path.isfile(tts_client._TALKER) and os.path.isfile(tts_client._CODEC),
        "tts_bundled": tts_client._BUNDLED,
        "tts_refs": all(os.path.isfile(os.path.join(base, f"{tts_client._REF_PREFIX}_{lang}{ext}"))
                        for lang in tts_client._VOICES
                        for base, ext in ((tts_client._REF_DIR, ".txt"), (tts_client._PRECOMPUTED_DIR, ".spk"),
                                          (tts_client._PRECOMPUTED_DIR, ".rvq"))),
        "stt_server": os.path.isfile(stt_client._CRISPASR_EXE),
        "stt_model": os.path.isfile(stt_client._STT_MODEL),
        "models_custom": os.path.isfile(app_paths.runtime_path(app_paths.MODELS_LOCATION_FILE)),
    }


def _check_analytics(app):
    import analytics
    return {"status": analytics.status()}


# (Name, Pruefung, Pflicht). Optionale Teile (Stimme) duerfen fehlen, landen aber im Bericht.
CHECKS = (
    ("data_dir", _check_data_dir, True),
    ("settings_texts", _check_settings_and_texts, True),
    ("manifest", _check_manifest, True),
    ("render3d", _check_3d, True),
    ("ocr", _check_ocr, True),
    ("brain", _check_brain, True),
    ("keyring", _check_keyring, False),
    ("voice", _check_voice, False),
    ("analytics", _check_analytics, True),
)


def run(argv, manifest_file, validate_manifest):
    """Alle Pruefungen; Rueckgabe = Exit-Code. manifest_file/validate_manifest kommen aus vpet_app (das als
    Startskript in der exe nicht noch einmal importiert werden kann)."""
    from PySide6.QtWidgets import QApplication
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    app = QApplication.instance() or QApplication(argv[:1])
    app.selftest_manifest = (manifest_file, validate_manifest)
    index = argv.index("--selftest")
    out = argv[index + 1] if len(argv) > index + 1 else os.path.join(app_paths.DATA_DIR, "selftest.json")
    report = {"version": app_info.VERSION, "build": app_info.build_hash(), "frozen": app_paths.FROZEN,
              "checks": {}}
    failed = []
    for name, check, required in CHECKS:
        started = time.perf_counter()
        try:
            details = check(app)
            report["checks"][name] = {"ok": True, **(details or {})}
        except Exception as cause:   # jede Pruefung einzeln: ein Fehler soll die anderen nicht verdecken
            error = cause if isinstance(cause, ApplicationStartupError) else ApplicationStartupError(
                f"Selbsttest '{name}' fehlgeschlagen ({type(cause).__name__}).", module="selftest", cause=cause)
            report_error(error, level=logging.ERROR if required else logging.WARNING)
            report["checks"][name] = {"ok": False, "required": required, "error": f"{type(cause).__name__}: {cause}"}
            if required:
                failed.append(name)
        report["checks"][name]["seconds"] = round(time.perf_counter() - started, 2)
    report["ok"] = not failed
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    return 0 if not failed else 1


