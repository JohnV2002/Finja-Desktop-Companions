"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  mod_loader
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Mods: alles, was Finja kann und hat, kommt aus Ordnern unter mods/ -- auch Finja selbst (0000_core).

  New in v0.10.0:
    - Animationen mit "stage" (Props auf dem Boden), Arbeiten mit "animation".
    - Figuren mit "lid_closed" (Lidschluss, der bei diesem Modell als "zu" gilt).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Mods: alles, was Finja kann und hat, kommt aus Ordnern unter mods/ -- auch Finja selbst (0000_core).

Eine Mod ist ein Ordner mit mod.json und Daten (JSON, GLB). Mods enthalten keinen Code: Wer modden will,
braucht kein Python, und eine fremde Mod kann nichts ausfuehren. Aufbau und Felder: mods/README.md.

Ablauf: Ordner nach (load_order, Ordnername) sortieren, je Mod alle Dateien lesen und pruefen, dann
uebernehmen. Eintraege gleicher id ueberschreiben sich -- nur die angegebenen Felder, "remove": true
nimmt den Eintrag heraus. Eine fehlerhafte Mod wird ganz uebersprungen (VPET-503, als Warnung); die App
laeuft mit dem Rest weiter. Nur Pfade innerhalb des Mod-Ordners sind erlaubt.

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
import math
import os
import re
from dataclasses import dataclass, field

from exceptions import ModLoadError, report_error
from render3d import actions, props3d

MODS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mods")
CORE_ID = "finja.core"          # laesst sich nicht abschalten
MANIFEST = "mod.json"
MAX_JSON_BYTES = 2_000_000
MAX_NUMBER = 1_000_000.0
DEFAULT_LOAD_ORDER = 100

ID_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
LANG_RE = re.compile(r"^(?!id$)[a-z]{2}$")  # Sprachcode in Texten: "de", "en", "fr" ... ("id" ist das Feld der id)
DEFAULT_LANG = "de"                      # fehlt ein Text in der gewaehlten Sprache, gilt dieser
MAX_UI_TEXT = 2000
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
MANIFEST_KEYS = {"id", "name", "version", "author", "description", "load_order", "content"}

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")
FOOD_TYPES = ("Meal", "Snack", "Drink", "Gift", "Drug", "Functional", "Food")
WORK_TYPES = ("Work", "Study", "Play")
# Je Inhaltsart: Pflichtfelder fuer neue Eintraege -> Pruefung. Zahlen: (min, max, ganzzahlig).
_TEXT = ("text", 1, 60)
_REF = ("ref",)                 # id eines anderen Eintrags (Prop, Animation); fehlt er, faellt die App weich zurueck
_LONG_TEXT = ("text", 0, 400)
SCHEMAS = {
    "characters": {
        "required": {"name": _TEXT, "model": ("glb",)},
        # lid_closed: so weit gehen die Lider (Shape Key Blink) bei "Augen zu"; 1 = ganz
        "optional": {"description": _LONG_TEXT, "lid_closed": ("number", 0.5, 1, False)},
    },
    "foods": {
        "required": {
            "name": _TEXT, "type": ("choice", FOOD_TYPES), "price": ("number", 0, MAX_NUMBER, False),
            **{k: ("number", -MAX_NUMBER, MAX_NUMBER, False)
               for k in ("exp", "strength", "food", "drink", "feeling", "health", "likability")},
        },
        # prop: Modell in der Hand und Shop-Bild; icon: eigenes Shop-Bild statt des gerenderten Props;
        # animation: eigene Ess-Animation (sonst nach Typ und Griff: drink / gift / eat_plate / eat)
        "optional": {"prop": _REF, "icon": ("image",), "animation": _REF},
    },
    "works": {
        "required": {
            "name": _TEXT, "type": ("choice", WORK_TYPES),
            "money_base": ("number", 0, MAX_NUMBER, False),
            "food": ("number", 0, MAX_NUMBER, False), "drink": ("number", 0, MAX_NUMBER, False),
            "feeling": ("number", -MAX_NUMBER, MAX_NUMBER, False),
            "time": ("number", 1, 24 * 60, True), "bonus": ("number", 0, 100, False),
            "level_limit": ("number", 0, 10_000, True),
        },
        # animation: laeuft, solange sie daran arbeitet (sonst steht sie nur da)
        "optional": {"animation": _REF},
    },
    # Props (Essen, Werkzeug): Aufbau und Griff in render3d/props3d.py, Griff geprueft mit props3d.parse_grip.
    "props": {
        "required": {"name": _TEXT, "model": ("glb",)},
        "optional": {"grip": ("json",)},
    },
    # Posen/Animationen (Phasen A/B/C): Aufbau in render3d/actions.py, geprueft mit actions.parse.
    "animations": {
        "required": {"phases": ("json",)},
        "optional": {"name": _TEXT, "facing": ("json",), "look": ("json",), "droop": ("json",), "hold": ("json",),
                     "stage": ("json",)},
    },
    # Oberflaechen-Texte (Menues, Einstellungen, Meldungen): {"id": "menu.feed", "de": "...", "en": "..."}.
    # Felder sind Sprachcodes (beliebig viele); geprueft in _apply. Platzhalter: {name} (ui_text.tr).
    "texts": {"required": {}, "optional": {}},
}
CONTENT_TYPES = tuple(SCHEMAS)


@dataclass
class ModInfo:
    folder: str
    id: str = ""
    name: str = ""
    version: str = ""
    author: str = ""
    description: str = ""
    load_order: int = DEFAULT_LOAD_ORDER
    state: str = "active"          # active | disabled | error
    error: str = ""


@dataclass(frozen=True)
class Character:
    id: str
    name: str
    model_path: str                # absolut, innerhalb eines Mod-Ordners
    mod: str
    description: str = ""
    lid_closed: float = 1.0        # Blink-Gewicht, bei dem die Augen dieses Modells zu sind


@dataclass
class ModRegistry:
    mods: list = field(default_factory=list)                         # ModInfo, in Ladereihenfolge
    content: dict = field(default_factory=lambda: {t: {} for t in CONTENT_TYPES})

    def foods(self):
        return [dict(v) for v in self.content["foods"].values()]

    def works(self):
        return [dict(v) for v in self.content["works"].values()]

    def props(self):
        """{id: (GLB-Pfad, props3d.Grip)} -- beim Laden schon geprueft."""
        return {k: (v["model"], props3d.parse_grip(v.get("grip"))) for k, v in self.content["props"].items()}

    def animations(self):
        """{id: render3d.actions.Animation} -- beim Laden schon geprueft."""
        return {k: actions.parse(v) for k, v in self.content["animations"].items()}

    def characters(self):
        return [self._character(v) for v in self.content["characters"].values()]

    def texts(self, lang=DEFAULT_LANG):
        """{Text-id: Text} in der Sprache lang; fehlt sie, DEFAULT_LANG, sonst irgendeine vorhandene."""
        out = {}
        for key, entry in self.content["texts"].items():
            langs = {k: v for k, v in entry.items() if LANG_RE.match(k)}
            text = langs.get(lang) or langs.get(DEFAULT_LANG) or next(iter(langs.values()), None)
            if text is not None:
                out[key] = text
        return out

    def languages(self):
        """Alle Sprachcodes, die irgendein Text hat (sortiert, DEFAULT_LANG zuerst)."""
        found = {k for entry in self.content["texts"].values() for k in entry if LANG_RE.match(k)}
        return sorted(found, key=lambda code: (code != DEFAULT_LANG, code))

    def character(self, wanted=None):
        """Gewaehlte Figur, sonst die erste vorhandene (meist Finja), sonst None."""
        chars = self.content["characters"]
        entry = chars.get(wanted) or next(iter(chars.values()), None)
        return self._character(entry) if entry is not None else None

    @staticmethod
    def _character(entry):
        return Character(entry["id"], entry["name"], entry["model"], entry["mod"], entry.get("description", ""),
                         float(entry.get("lid_closed", 1.0)))


def load_mods(root=MODS_DIR, disabled=()):
    """Liest alle Mods unter root. disabled: Mod-ids, die aus sind (die Core-Mod bleibt immer an)."""
    registry = ModRegistry()
    disabled = {d for d in disabled if d != CORE_ID}
    seen = set()
    for info, manifest, base in _manifests(root, registry):
        if info.id in seen:
            _fail(registry, info, ModLoadError(f"Mod-id '{info.id}' gibt es schon -- doppelte Mod uebersprungen.",
                                               mod=info.folder))
            continue
        seen.add(info.id)
        if info.id in disabled:
            info.state = "disabled"
            registry.mods.append(info)
            continue
        staged = {t: dict(entries) for t, entries in registry.content.items()}
        try:
            for kind, files in manifest.get("content", {}).items():
                for rel in files:
                    path = _inside(base, rel, info)
                    entries = _read_json(path, info)
                    if not isinstance(entries, list):
                        raise ModLoadError(f"{rel}: erwartet eine Liste von Eintraegen.", mod=info.id)
                    for k, entry in enumerate(entries):
                        _apply(staged[kind], kind, entry, info, base, os.path.dirname(path), f"{rel}[{k}]")
        except ModLoadError as error:
            _fail(registry, info, error)
            continue
        registry.content = staged
        registry.mods.append(info)
    return registry


def _manifests(root, registry):
    try:
        folders = sorted(e.name for e in os.scandir(root) if e.is_dir() and not e.name.startswith("."))
    except FileNotFoundError:
        report_error(ModLoadError("Kein mods-Ordner gefunden -- keine Figur, kein Shop.", path="mods"),
                     level=logging.WARNING)
        return []
    except OSError as error:
        report_error(ModLoadError("mods-Ordner nicht lesbar.", cause=error, path="mods"), level=logging.WARNING)
        return []
    found = []
    for folder in folders:
        info = ModInfo(folder=folder)
        base = os.path.realpath(os.path.join(root, folder))   # einmal aufloesen: Laufwerk vs. Netzpfad
        try:
            if not os.path.isfile(os.path.join(base, MANIFEST)):
                continue          # kein mod.json: kein Mod-Ordner (z. B. Vorlagen, Notizen)
            manifest = _read_json(os.path.join(base, MANIFEST), info)
            _check_manifest(manifest, info)
        except ModLoadError as error:
            _fail(registry, info, error)
            continue
        found.append((info, manifest, base))
    found.sort(key=lambda item: (item[0].load_order, item[0].folder))
    return found


def _check_manifest(manifest, info):
    if not isinstance(manifest, dict):
        raise ModLoadError("mod.json muss ein JSON-Objekt sein.", mod=info.folder)
    unknown = set(manifest) - MANIFEST_KEYS
    if unknown:
        raise ModLoadError(f"mod.json: unbekannte Felder {sorted(unknown)}.", mod=info.folder)
    mod_id = manifest.get("id")
    if not isinstance(mod_id, str) or not ID_RE.match(mod_id):
        raise ModLoadError("mod.json: 'id' fehlt oder ist ungueltig (klein, a-z 0-9 _ . -, z. B. 'lisa.snacks').",
                           mod=info.folder)
    info.id = mod_id
    info.name = _text(manifest.get("name", mod_id), "name", 1, 60, info)
    version = manifest.get("version")
    if not isinstance(version, str) or not VERSION_RE.match(version):
        raise ModLoadError("mod.json: 'version' muss wie '1.0.0' aussehen.", mod=mod_id)
    info.version = version
    info.author = _text(manifest.get("author", ""), "author", 0, 60, info)
    info.description = _text(manifest.get("description", ""), "description", 0, 400, info)
    order = manifest.get("load_order", DEFAULT_LOAD_ORDER)
    if type(order) is not int or not -10_000 <= order <= 10_000:
        raise ModLoadError("mod.json: 'load_order' muss eine ganze Zahl sein.", mod=mod_id)
    info.load_order = order
    content = manifest.get("content", {})
    if not isinstance(content, dict):
        raise ModLoadError("mod.json: 'content' muss ein Objekt sein.", mod=mod_id)
    for kind, files in content.items():
        if kind not in SCHEMAS:
            raise ModLoadError(f"mod.json: unbekannte Inhaltsart '{kind}' (moeglich: {', '.join(CONTENT_TYPES)}).",
                               mod=mod_id)
        if not isinstance(files, list) or not all(isinstance(f, str) for f in files):
            raise ModLoadError(f"mod.json: content.{kind} muss eine Liste von Dateipfaden sein.", mod=mod_id)


def _apply(entries, kind, entry, info, base, here, where):
    if not isinstance(entry, dict):
        raise ModLoadError(f"{where}: Eintrag muss ein JSON-Objekt sein.", mod=info.id)
    entry_id = entry.get("id")
    if not isinstance(entry_id, str) or not ID_RE.match(entry_id):
        raise ModLoadError(f"{where}: 'id' fehlt oder ist ungueltig.", mod=info.id)
    if entry.get("remove") is True:
        if len(entry) != 2:
            raise ModLoadError(f"{where}: bei 'remove' nur 'id' angeben.", mod=info.id)
        if entries.pop(entry_id, None) is None:
            raise ModLoadError(f"{where}: '{entry_id}' gibt es nicht -- nichts zu entfernen.", mod=info.id)
        return
    schema = SCHEMAS[kind]
    fields = {**schema["required"], **schema["optional"]}
    if kind == "texts":
        fields = {key: ("text", 1, MAX_UI_TEXT) for key in entry if LANG_RE.match(key)}
        if len(entry) == 1:
            raise ModLoadError(f"{where}: Text '{entry_id}' braucht mindestens eine Sprache, z. B. \"de\".",
                               mod=info.id)
    unknown = set(entry) - set(fields) - {"id"}
    if unknown:
        raise ModLoadError(f"{where}: unbekannte Felder {sorted(unknown)}.", mod=info.id)
    old = entries.get(entry_id)
    if old is None:
        missing = [k for k in schema["required"] if k not in entry]
        if missing:
            raise ModLoadError(f"{where}: neuer Eintrag '{entry_id}' braucht noch {missing}.", mod=info.id)
    merged = dict(old) if old is not None else {"id": entry_id}
    if kind == "characters" and "model" in entry:
        merged.pop("lid_closed", None)          # gehoert zum alten Modell, nicht zum neuen
    for key, value in entry.items():
        if key != "id":
            merged[key] = _value(value, fields[key], f"{where}.{key}", info, base, here)
    merged["mod"] = info.id
    try:
        if kind == "animations":
            actions.parse(merged)
        elif kind == "props":
            props3d.parse_grip(merged.get("grip"))
    except ValueError as error:
        raise ModLoadError(f"{where}: {error}", mod=info.id) from error
    entries[entry_id] = merged


def _value(value, rule, where, info, base, here):
    kind = rule[0]
    if kind == "text":
        return _text(value, where, rule[1], rule[2], info)
    if kind == "choice":
        if value not in rule[1]:
            raise ModLoadError(f"{where}: '{value}' -- erlaubt: {', '.join(rule[1])}.", mod=info.id)
        return value
    if kind == "number":
        low, high, whole = rule[1], rule[2], rule[3]
        if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high \
                or (whole and value != int(value)):
            raise ModLoadError(f"{where}: {'ganze ' if whole else ''}Zahl von {low:g} bis {high:g} erwartet.",
                               mod=info.id)
        return int(value) if whole else value
    if kind == "json":
        return json.loads(json.dumps(value))      # eigene Kopie (spaetere Overrides aendern nichts davor)
    if kind == "ref":
        if not isinstance(value, str) or not ID_RE.match(value):
            raise ModLoadError(f"{where}: id eines Eintrags erwartet (klein, a-z 0-9 _ . -).", mod=info.id)
        return value
    if kind == "image":
        if not isinstance(value, str) or not value.lower().endswith(IMAGE_EXTENSIONS):
            raise ModLoadError(f"{where}: Pfad zu einem Bild ({', '.join(IMAGE_EXTENSIONS)}) erwartet.", mod=info.id)
        path = _inside(base, value, info, start=here)
        if not os.path.isfile(path):
            raise ModLoadError(f"{where}: Datei '{value}' fehlt.", mod=info.id)
        return path
    if kind == "glb":
        if not isinstance(value, str) or not value.lower().endswith(".glb"):
            raise ModLoadError(f"{where}: Pfad zu einer .glb-Datei erwartet.", mod=info.id)
        path = _inside(base, value, info, start=here)
        if not os.path.isfile(path):
            raise ModLoadError(f"{where}: Datei '{value}' fehlt.", mod=info.id)
        return path
    raise ModLoadError(f"{where}: unbekannte Feldart {kind}.", mod=info.id)


def _text(value, where, low, high, info):
    if not isinstance(value, str) or not low <= len(value.strip()) <= high:
        raise ModLoadError(f"{where}: Text mit {low}-{high} Zeichen erwartet.", mod=info.id or info.folder)
    return value.strip()


def _inside(base, rel, info, start=None):
    """Pfad aus einer Mod -> absolut, relativ zu start (sonst zum Mod-Ordner). Nur Pfade innerhalb des
    Mod-Ordners (kein Ausbruch per .., keine absoluten Pfade oder Laufwerke)."""
    if not rel or os.path.isabs(rel) or os.path.splitdrive(rel)[0] or rel.startswith(("/", "\\")):
        raise ModLoadError(f"Pfad '{rel}' muss relativ zum Mod-Ordner sein.", mod=info.id or info.folder)
    root = os.path.realpath(base)
    path = os.path.realpath(os.path.join(start or root, rel))
    if os.path.commonpath((root, path)) != root:
        raise ModLoadError(f"Pfad '{rel}' zeigt aus dem Mod-Ordner heraus.", mod=info.id or info.folder)
    return path


def _read_json(path, info):
    name = os.path.basename(path)
    try:
        if os.path.getsize(path) > MAX_JSON_BYTES:
            raise ModLoadError(f"{name} ist groesser als {MAX_JSON_BYTES // 1_000_000} MB.", mod=info.id or info.folder)
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError as error:
        raise ModLoadError(f"Datei '{name}' fehlt.", mod=info.id or info.folder, cause=error) from error
    except (OSError, UnicodeDecodeError) as error:
        raise ModLoadError(f"{name} nicht lesbar.", mod=info.id or info.folder, cause=error) from error
    except json.JSONDecodeError as error:
        raise ModLoadError(f"{name}: kein gueltiges JSON (Zeile {error.lineno}, Spalte {error.colno}).",
                           mod=info.id or info.folder) from error


def _fail(registry, info, error):
    info.state, info.error = "error", str(error)
    registry.mods.append(info)
    report_error(error, level=logging.WARNING)
