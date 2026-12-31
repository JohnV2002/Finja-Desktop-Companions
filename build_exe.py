"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  build_exe
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Fertige Windows-Version bauen: ein Ordner mit "Finja Desktop Companions.exe", fuer itch.io, Steam und den Installer.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Fertige Windows-Version bauen: ein Ordner mit "Finja Desktop Companions.exe", fuer itch.io, Steam und den Installer.

    python build_exe.py                 # Programm + Stimme (TTS) + Zuhoeren (STT), Ausgabe im lokalen Build-Ordner
    python build_exe.py --no-stt        # ohne Zuhoeren
    python build_exe.py --no-tts        # nur das Programm
    python build_exe.py --out <ordner>  # anderer Ausgabeordner (muss LOKAL sein, exe auf Netzlaufwerken laufen nicht)
    python build_exe.py --installer     # danach das Web-Setup (klein, laedt Modelle; installer/finja_vpet.iss)
    python build_exe.py --offline-installer   # danach das Offline-Setup (alles drin, Teile zu ~2 GB)
    python build_exe.py --installer-only --installer   # nur das Setup aus dem schon gebauten Ordner

Ablauf: Dateiliste und Leck-Pruefung wie make_release.py -> PyInstaller (onedir, ohne Konsole, ohne private/) ->
Stimme/Zuhoeren nach runtime/ und models/ neben die exe kopieren -> pruefen, dass nichts Privates drin ist ->
Selbsttest der fertigen exe (--selftest, ohne Pet-Fenster). Die Quellen fuer Stimme und Zuhoeren kommen aus der
eigenen voice/.env bzw. den Standardpfaden (wie beim Starten aus dem Quellordner).

Layout des Ergebnisses:
    Finja Desktop Companions/
        Finja Desktop Companions.exe
        _internal/          Python, Qt, Code, Mods, Cache-Sprites, OCR-Modelle (v5 + v6), build_info.json
        runtime/tts/        tts-server.exe + ggml-*.dll (Vulkan, faellt ohne Vulkan auf CPU zurueck)
        models/tts/         Qwen3-TTS talker + codec (GGUF)
        runtime/stt/        crispasr.exe + DLLs
        models/stt/         kleines Zuhoer-Modell (Whisper large-v3-turbo q5_0), damit das Zip gleich zuhoeren kann
    extras/stt_small/, extras/stt_large/   die beiden Zuhoer-Modelle fuer die Auswahl im Setup
        (klein: Whisper, MIT; gross: Higgs-STT, Apache-2.0). Das Setup legt genau eines nach models/stt.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile

import app_info
import make_release
from exceptions import ApplicationStartupError, DependencyUnavailableError, report_error

APP_DIR = app_info.APP_DIR
EXE_NAME = app_info.APP_NAME                      # "Finja Desktop Companions" -> "Finja Desktop Companions.exe"
NEVER_BUNDLE = ("private", "tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtPdf")
PRIVATE_MARKERS = tuple(make_release.private_module_names()) + ("private.",)   # Namen aus private/, nicht im Code
TTS_FILES = ("tts-server.exe",)                    # dazu alle *.dll aus demselben Ordner
STT_FILES = ("crispasr.exe",)
NEUTRAL_REF_DIR = os.path.join(APP_DIR, "voice", "neutral_ref")   # mitgelieferte neutrale Stimme (nicht Finja)
# Kleines Zuhoer-Modell (Whisper large-v3-turbo q5_0), relativ: wird wie die .env-Pfade pro PC gesucht.
WHISPER_MODEL = os.path.join("lm studio", "ggerganov", "whisper.cpp", "ggml-large-v3-turbo-q5_0.bin")
MODELS_JSON = os.path.join(APP_DIR, "installer", "models.json")   # Download-Liste fuers Web-Setup
logger = logging.getLogger("build")


def _default_out():
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(base, app_info.PUBLISHER, "Finja Desktop Companions Build")


def _data_args(stage, files):
    """--add-data fuer alles aus der Release-Liste, was kein Python-Code ist (Code sammelt PyInstaller selbst)."""
    args = []
    for rel in [*files, "build_info.json"]:
        if rel.endswith(".py"):
            continue
        target = os.path.dirname(rel) or "."
        args += ["--add-data", f"{os.path.join(stage, rel)}{os.pathsep}{target}"]
    return args


def run_pyinstaller(out_dir):
    """Gebaut wird aus einer Kopie NUR der Release-Dateiliste (make_release.build): was nicht auf der Liste steht
    (private/, Werkzeuge, alte Dateien im Elternordner), kann gar nicht in die exe geraten."""
    import PyInstaller.__main__
    stage = os.path.join(out_dir, "stage")
    files = make_release.build(stage)          # schreibt auch build_info.json mit Version + Hash
    args = [
        os.path.join(stage, "vpet_app.py"),
        "--name", EXE_NAME, "--onedir", "--windowed", "--noconfirm", "--clean",
        "--icon", os.path.join(stage, "assets", "finja_vpet.ico"),
        "--distpath", os.path.join(out_dir, "dist"),
        "--workpath", os.path.join(out_dir, "work"),
        "--specpath", out_dir,
        "--paths", stage,
        "--collect-data", "rapidocr",          # Modelle v5/v6 + Konfiguration, sonst laedt rapidocr nach
        *_data_args(stage, files),
    ]
    for module in NEVER_BUNDLE:
        args += ["--exclude-module", module]
    PyInstaller.__main__.run(args)
    return os.path.join(out_dir, "dist", EXE_NAME)


def _copy_runtime(exe_path, model_paths, dist, part):
    """Server-exe + DLLs nach runtime/<part>, Modelle nach models/<part>. Fehlt etwas -> Fehler."""
    source = os.path.dirname(exe_path)
    target = os.path.join(dist, "runtime", part)
    os.makedirs(target, exist_ok=True)
    names = [os.path.basename(exe_path)] + sorted(n for n in os.listdir(source) if n.lower().endswith(".dll"))
    for name in names:
        shutil.copy2(os.path.join(source, name), target)
    models = os.path.join(dist, "models", part)
    os.makedirs(models, exist_ok=True)
    for path in model_paths:
        if not os.path.isfile(path):
            raise ApplicationStartupError(f"Modell fuer {part} fehlt.", module="build", file=os.path.basename(path))
        logger.info("  kopiere %s (%.0f MB)", os.path.basename(path), os.path.getsize(path) / 1e6)
        shutil.copy2(path, models)
    return names


def copy_tts(dist):
    from voice import tts_client
    if tts_client._BUNDLED:
        raise ApplicationStartupError("Quelle fuer die Stimme zeigt schon auf einen Build-Ordner.", module="build")
    names = _copy_runtime(tts_client._TTS_SERVER_EXE, (tts_client._TALKER, tts_client._CODEC), dist, "tts")
    # Stimm-Vorlagen: bewusst NICHT Finjas eigene Stimme (kommt spaeter per Update), sondern die neutrale
    # Stimme aus voice/neutral_ref (mit Qwen3-TTS VoiceDesign erzeugt). Die WAVs bleiben zum Anhoeren im Quellordner.
    ref_dir = os.path.join(dist, "runtime", "tts", "ref")
    os.makedirs(os.path.join(ref_dir, "precomputed"), exist_ok=True)
    for lang in ("de", "en"):
        for rel in (f"voice_ref_{lang}.txt", os.path.join("precomputed", f"voice_ref_{lang}.spk"),
                    os.path.join("precomputed", f"voice_ref_{lang}.rvq")):
            src = os.path.join(NEUTRAL_REF_DIR, rel)
            if not os.path.isfile(src):
                raise DependencyUnavailableError("Neutrale Stimm-Vorlage fehlt.", module="build",
                                                 missing=os.path.basename(src))
            shutil.copy2(src, os.path.join(ref_dir, rel))
            names.append(os.path.basename(src))
    return names


def stt_models():
    """Die beiden Zuhoer-Modelle fuer die Auswahl im Setup: klein (Whisper) und gross (Higgs-STT)."""
    from voice import stt_client
    from voice.env_loader import local_path
    small = local_path(os.environ.get("STT_WHISPER_MODEL_PATH", WHISPER_MODEL))
    return {"small": small, "large": stt_client._STT_MODEL}


def _link_or_copy(src, target_dir):
    """Grosse Modelle im selben Laufwerk nur verlinken (spart Zeit und Platz), sonst kopieren."""
    target = os.path.join(target_dir, os.path.basename(src))
    try:
        os.link(src, target)
    except OSError:
        shutil.copy2(src, target)


def copy_stt(dist, out_dir):
    """crispasr nach runtime/stt, das kleine Modell nach models/stt, beide Modelle nach extras/ fuer das Setup."""
    from voice import stt_client
    models = stt_models()
    if stt_client._BUNDLED_MODEL:
        raise ApplicationStartupError("Quelle fuer Zuhoeren zeigt schon auf einen Build-Ordner.", module="build")
    names = _copy_runtime(stt_client._CRISPASR_EXE, (models["small"],), dist, "stt")
    # Sprach-Erkenner fuer higgs-stt (Whisper tiny, MIT). Ohne ihn laedt crispasr ihn beim ersten Satz herunter.
    lid = stt_client._lid_model()
    if not lid:
        raise ApplicationStartupError("Sprach-Erkenner fuer Zuhoeren fehlt.", module="build",
                                      file=stt_client.LID_MODEL_NAME)
    shutil.copy2(lid, os.path.join(dist, "runtime", "stt", stt_client.LID_MODEL_NAME))
    names.append(stt_client.LID_MODEL_NAME)
    extras = os.path.join(out_dir, "extras")
    shutil.rmtree(extras, ignore_errors=True)
    for size, path in models.items():
        if not os.path.isfile(path):
            raise ApplicationStartupError(f"Zuhoer-Modell ({size}) fehlt.", module="build",
                                          file=os.path.basename(path))
        target = os.path.join(extras, f"stt_{size}")
        os.makedirs(target)
        _link_or_copy(path, target)
        names.append(f"{size}: {os.path.basename(path)}")
    return names


def bundled_distributions(out_dir):
    """Installierte Python-Pakete, deren Module PyInstaller wirklich eingepackt hat (aus der Analyse)."""
    from importlib import metadata
    work = os.path.join(out_dir, "work", EXE_NAME)
    modules = set()
    for name in ("PYZ-00.toc", "Analysis-00.toc"):
        path = os.path.join(work, name)
        if os.path.isfile(path):
            with open(path, encoding="utf-8", errors="replace") as handle:
                text = handle.read()
            modules.update(m.group(1).split(".")[0] for m in re.finditer(r"\('([A-Za-z0-9_.]+)',", text))
            modules.update(m.group(1) for m in re.finditer(r"\('([A-Za-z0-9_.-]+)[\\/]", text))
    owners = metadata.packages_distributions()
    return sorted({dist for module in modules for dist in owners.get(module, [])}, key=str.lower)


def collect_licenses(out_dir, dist):
    """NOTICE.md neben die exe, alle Lizenztexte nach licenses/ (eigene Liste + Python + jedes Paket).

    Bricht ab, wenn ein eingepacktes Paket in NOTICE.md fehlt -- die Liste dort darf nicht veralten."""
    from importlib import metadata
    shutil.copy2(os.path.join(APP_DIR, "NOTICE.md"), os.path.join(dist, "NOTICE.md"))
    target = os.path.join(dist, "licenses")
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(os.path.join(APP_DIR, "licenses"), target)
    shutil.copy2(os.path.join(sys.base_prefix, "LICENSE.txt"), os.path.join(target, "Python-LICENSE.txt"))
    with open(os.path.join(APP_DIR, "NOTICE.md"), encoding="utf-8") as handle:
        notice = handle.read().lower()
    missing, names = [], []
    for name in bundled_distributions(out_dir):
        meta = metadata.metadata(name)
        label = meta["Name"]
        if label.lower().split("_")[0] not in notice:      # PySide6_Essentials & Co. stehen als "PySide6"
            missing.append(label)
        files = [f for f in (metadata.files(name) or [])
                 if any(key in str(f).upper() for key in ("LICEN", "COPYING", "NOTICE"))]
        if files:
            folder = os.path.join(target, "python", label)
            os.makedirs(folder, exist_ok=True)
            for entry in files:
                source = entry.locate()
                if os.path.isfile(source):
                    shutil.copy2(source, os.path.join(folder, os.path.basename(str(entry))))
        names.append(label)
    if missing:
        raise ApplicationStartupError("Pakete fehlen in NOTICE.md: " + ", ".join(missing), module="build",
                                      findings=len(missing))
    return names


def trim_portaudio(dist):
    """sounddevice bringt PortAudio fuer alle Plattformen mit; gebraucht wird nur die 64-Bit-DLL ohne ASIO
    (ASIO braeuchte das Steinberg-SDK, dessen Lizenz wir nicht weitergeben wollen)."""
    folder = os.path.join(dist, "_internal", "_sounddevice_data", "portaudio-binaries")
    removed = []
    for name in os.listdir(folder) if os.path.isdir(folder) else ():
        if name not in ("libportaudio64bit.dll", "README.md"):
            os.remove(os.path.join(folder, name))
            removed.append(name)
    return removed


def check_private(out_dir, dist):
    """Nichts Privates in der exe: keine private Module in der Analyse, keine .env/Finja-Stimme im Ordner."""
    problems = []
    toc = os.path.join(out_dir, "work", EXE_NAME, "Analysis-00.toc")
    with open(toc, encoding="utf-8", errors="replace") as handle:
        analysis = handle.read()
    problems += [f"Modul {marker}" for marker in PRIVATE_MARKERS if f"'{marker}" in analysis]
    # Eigener Code darf nur aus der Kopie (stage) kommen, nie direkt aus dem Quellordner oder dessen Eltern.
    source_root = os.path.dirname(APP_DIR).replace("\\", "\\\\")
    if source_root in analysis:
        problems.append("Code ausserhalb der Release-Liste (Quellordner) eingebunden")
    walks = [os.walk(dist), os.walk(os.path.join(out_dir, "extras"))]   # extras gehen auch ins Setup
    for root, _dirs, names in (entry for walk in walks for entry in walk):
        for name in names:
            lowered = name.lower()
            path = os.path.join(root, name)
            if lowered == ".env" or lowered.startswith("finja_ref") or lowered.endswith(".key"):
                problems.append(os.path.relpath(path, dist))
            elif lowered.endswith(".pem"):      # oeffentliche Zertifikate (certifi) ja, private Schluessel nie
                with open(path, encoding="utf-8", errors="replace") as handle:
                    if "PRIVATE KEY" in handle.read():
                        problems.append(os.path.relpath(path, dist))
    return problems


def run_selftest(dist):
    exe = os.path.join(dist, f"{EXE_NAME}.exe")
    with tempfile.TemporaryDirectory(prefix="vpet_selftest_") as data_dir:
        report_path = os.path.join(data_dir, "report.json")
        env = {**os.environ, "FINJA_VPET_DATA_DIR": data_dir}
        for key in ("QWENTTS_ROOT", "CRISPASR_ROOT", "QWENTTS_MODEL_DIR", "STT_MODEL_PATH"):
            env.pop(key, None)     # die exe soll ihre mitgelieferten Teile finden, nicht die Entwickler-Pfade
        result = subprocess.run([exe, "--selftest", report_path], env=env, timeout=600, check=False)
        with open(report_path, encoding="utf-8") as handle:
            report = json.load(handle)
    return result.returncode, report


def _iscc():
    """Inno-Setup-Compiler: ISCC in der Umgebung oder an den ueblichen Installationsorten."""
    candidates = [os.environ.get("ISCC", "")]
    for base in (os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles(x86)", ""),
                 os.environ.get("ProgramFiles", "")):
        if base:
            candidates.append(os.path.join(base, "Programs", "Inno Setup 6", "ISCC.exe"))
            candidates.append(os.path.join(base, "Inno Setup 6", "ISCC.exe"))
    found = next((c for c in candidates if c and os.path.isfile(c)), None)
    if found is None:
        raise ApplicationStartupError("Inno Setup (ISCC.exe) nicht gefunden.", module="build")
    return found


def load_models():
    """installer/models.json: Modelle mit fester Hugging-Face-Version und SHA-256 (fuer Web- und Offline-Setup)."""
    with open(MODELS_JSON, encoding="utf-8") as handle:
        models = json.load(handle)["models"]
    from voice import tts_client
    expected = {"tts_talker": tts_client.TALKER_FILE, "tts_codec": tts_client.CODEC_FILE,
                "stt_small": os.path.basename(WHISPER_MODEL)}
    for model in models:
        if expected.get(model["id"], model["file"]) != model["file"]:
            raise ApplicationStartupError("models.json passt nicht zu den Dateinamen der App.", module="build",
                                          file=model["file"])
    return models


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _local_model(out_dir, dist, model):
    """Lokale Kopie eines Modells im Build (Stimme in dist/models/tts, Zuhoeren in extras/stt_<groesse>)."""
    if model["component"] == "tts":
        return os.path.join(dist, "models", "tts", model["file"])
    return os.path.join(out_dir, "extras", model["id"], model["file"])


def model_subdir(model):
    """Unterordner im Modell-Ordner ("tts", "stt"): models.json-"dest" ohne das fuehrende models\\."""
    parts = model["dest"].replace("/", "\\").split("\\")
    if len(parts) != 2 or parts[0] != "models" or not re.fullmatch(r"[a-z]+", parts[1]):
        raise ApplicationStartupError("models.json: dest muss models\\<teil> sein.", module="build",
                                      file=model["file"])
    return parts[1]


def write_models_include(out_dir, dist, models, web, with_stt):
    """[Files]/[InstallDelete] und [Code] (Aufraeumen, fuers Web-Setup die Download-Liste) fuer finja_vpet.iss."""
    files, downloads, deletes, subdirs = [], [], [], []
    for model in models:
        component = model["component"]
        if component.startswith("stt") and not with_stt:
            continue
        sub = model_subdir(model)
        dest = "{code:ModelDir}\\" + sub
        rel = sub + "\\" + model["file"]
        files.append(f'[InstallDelete]\nType: files; Name: "{{code:ModelDir}}\\{rel}"; Check: ComponentOff(\'{component}\')')
        deletes.append(f"  DeleteFile(AddBackslash(Dir) + '{rel}');")
        if sub not in subdirs:
            subdirs.append(sub)
        if web:
            files.append(f'[Files]\nSource: "{{tmp}}\\{model["file"]}"; DestDir: "{dest}"; Components: {component}; '
                         f'Flags: external ignoreversion skipifsourcedoesntexist; ExternalSize: {model["size"]}')
            url = f"https://huggingface.co/{model['repo']}/resolve/{model['rev']}/{model['file']}"
            downloads.append(f"  if WizardIsComponentSelected('{component}') and "
                             f"not ModelInstalled('{rel}', '{model['sha256']}') then begin\n"
                             f"    Page.Add('{url}', '{model['file']}', '{model['sha256']}');\n"
                             f"    Result := Result + 1;\n  end;")
        else:
            local = _local_model(out_dir, dist, model)
            if not os.path.isfile(local):
                raise ApplicationStartupError("Modell fuer das Offline-Setup fehlt.", module="build",
                                              file=model["file"])
            if _sha256(local) != model["sha256"]:
                raise ApplicationStartupError("Modell weicht von models.json ab (SHA-256).", module="build",
                                              file=model["file"])
            files.append(f'[Files]\nSource: "{local}"; DestDir: "{dest}"; Components: {component}; Flags: ignoreversion')
    variant = "web" if web else "offline"
    include = os.path.join(out_dir, "installer_work", f"models_{variant}.iss")
    os.makedirs(os.path.dirname(include), exist_ok=True)
    # Nur ASCII und ohne BOM: wird mitten ins Skript eingefuegt (ein BOM dort waere ein ungueltiger Abschnitt).
    with open(include, "w", encoding="ascii", newline="\r\n") as handle:
        handle.write("\n".join(files) + "\n")
    # Nur die bekannten Modell-Dateien und danach leere Ordner: der Modell-Ordner kann ein fremder Ordner sein.
    code = ["{ Modell-Dateien aus installer/models.json in Dir loeschen, danach leere Unterordner und Dir selbst. }",
            "procedure DeleteModelFiles(const Dir: String);", "begin", *deletes,
            *[f"  RemoveDir(AddBackslash(Dir) + '{sub}');" for sub in subdirs], "  RemoveDir(Dir);", "end;"]
    if web:
        code += ["", "{ Je gewaehlter Komponente die fehlenden Modelle in die Download-Liste; Ergebnis = Anzahl. }",
                 "function AddModelDownloads(Page: TDownloadWizardPage): Integer;", "begin", "  Result := 0;",
                 *downloads, "end;"]
    code_include = os.path.join(out_dir, "installer_work", f"models_{variant}_code.iss")
    with open(code_include, "w", encoding="ascii", newline="\r\n") as handle:
        handle.write("\n".join(code) + "\n")
    return include, code_include


def build_installer(out_dir, dist, web):
    """Web-Setup (klein, laedt Modelle) oder Offline-Setup (alles drin, Teile zu ~2 GB) nach <out>/installer."""
    target = os.path.join(out_dir, "installer")
    os.makedirs(target, exist_ok=True)
    with_stt = os.path.isdir(os.path.join(dist, "runtime", "stt"))
    include, code_include = write_models_include(out_dir, dist, load_models(), web, with_stt)
    script = os.path.join(APP_DIR, "installer", "finja_vpet.iss")
    command = [_iscc(), f"/DAppVersion={app_info.VERSION}", f"/DSourceDir={dist}", f"/DOutputDir={target}",
               f"/DModelsInclude={include}", f"/DModelsCode={code_include}"]
    if web:
        command.append("/DWebSetup")
    if with_stt:
        command.append("/DWithStt")
    command += ["/Qp", script]
    result = subprocess.run(command, check=False)
    if result.returncode != 0:
        raise ApplicationStartupError("Installer konnte nicht gebaut werden.", module="build",
                                      exit_code=result.returncode)
    return target


def folder_size(path):
    return sum(os.path.getsize(os.path.join(r, n)) for r, _d, names in os.walk(path) for n in names)


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description="Fertige Windows-Version bauen (Ordner mit exe, Web- und Offline-Setup).")
    parser.add_argument("--out", default=_default_out(), help="lokaler Ausgabeordner")
    parser.add_argument("--no-tts", action="store_true", help="Stimme nicht mitliefern")
    parser.add_argument("--no-stt", action="store_true", help="Zuhoeren nicht mitliefern")
    parser.add_argument("--skip-selftest", action="store_true")
    parser.add_argument("--installer", action="store_true",
                        help="danach das Web-Setup bauen (klein, laedt Stimme/Zuhoeren von Hugging Face)")
    parser.add_argument("--offline-installer", action="store_true",
                        help="danach das Offline-Setup bauen (alle Modelle drin, Teile zu ~2 GB)")
    parser.add_argument("--installer-only", action="store_true",
                        help="nur die Setups aus dem fertigen Ordner (mit --installer/--offline-installer)")
    args = parser.parse_args(argv)
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)
    variants = [web for web, wanted in ((True, args.installer), (False, args.offline_installer)) if wanted]
    if args.installer_only:
        return _installer_step(out_dir, os.path.join(out_dir, "dist", EXE_NAME), variants or [True])

    files = make_release.release_files()
    leaks = make_release.find_leaks(APP_DIR, files)
    if leaks:
        for rel, kind in leaks:
            logger.info("LECK  %s: %s", rel, kind)
        report_error(ApplicationStartupError("Build abgebrochen: private Daten in der Dateiliste.", module="build",
                                             findings=len(leaks)))
        return 1
    try:
        dist = run_pyinstaller(out_dir)
        if not args.no_tts:
            logger.info("Stimme: %s", ", ".join(copy_tts(dist)))
        if args.no_stt:
            shutil.rmtree(os.path.join(out_dir, "extras"), ignore_errors=True)
        else:
            logger.info("Zuhoeren: %s", ", ".join(copy_stt(dist, out_dir)))
        logger.info("PortAudio entfernt: %s", ", ".join(trim_portaudio(dist)) or "-")
        logger.info("Lizenzen: %d Pakete", len(collect_licenses(out_dir, dist)))
    except (OSError, ApplicationStartupError, SystemExit) as cause:
        error = cause if isinstance(cause, ApplicationStartupError) else ApplicationStartupError(
            "Build fehlgeschlagen.", module="build", cause=cause)
        report_error(error)
        return 1
    problems = check_private(out_dir, dist)
    if problems:
        for problem in problems:
            logger.info("PRIVAT  %s", problem)
        report_error(ApplicationStartupError("Build enthaelt Privates -- nicht veroeffentlichen.", module="build",
                                             findings=len(problems)))
        return 1
    sizes = {part: folder_size(os.path.join(dist, part)) / 1e6
             for part in ("_internal", "runtime", "models") if os.path.isdir(os.path.join(dist, part))}
    logger.info("Fertig: %s  (%s, gesamt %.0f MB)", dist,
                ", ".join(f"{k} {v:.0f} MB" for k, v in sizes.items()), folder_size(dist) / 1e6)
    if args.skip_selftest:
        return 0
    code, report = run_selftest(dist)
    for name, check in report["checks"].items():
        logger.info("  %-15s %s", name, "ok" if check.get("ok") else f"FEHLER {check.get('error')}")
    logger.info("Selbsttest: %s", "OK" if code == 0 else "FEHLGESCHLAGEN")
    with open(os.path.join(out_dir, "selftest.json"), "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    if code != 0 or not variants:
        return code
    return _installer_step(out_dir, dist, variants)


def _installer_step(out_dir, dist, variants):
    if not os.path.isfile(os.path.join(dist, f"{EXE_NAME}.exe")):
        report_error(ApplicationStartupError("Kein fertiger Build fuer den Installer.", module="build"))
        return 1
    target = os.path.join(out_dir, "installer")
    shutil.rmtree(target, ignore_errors=True)       # keine alten Setup-Teile neben den neuen
    for web in variants:
        try:
            build_installer(out_dir, dist, web)
        except (OSError, ApplicationStartupError) as cause:
            error = cause if isinstance(cause, ApplicationStartupError) else ApplicationStartupError(
                "Installer fehlgeschlagen.", module="build", cause=cause)
            report_error(error)
            return 1
    for name in sorted(os.listdir(target)):
        logger.info("Installer: %s (%.0f MB)", name, os.path.getsize(os.path.join(target, name)) / 1e6)
    return 0


if __name__ == "__main__":
    sys.exit(main())
