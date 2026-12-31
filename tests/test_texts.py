"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_texts
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Oberflaechen-Texte: jeder Schluessel im Code steht in ui.json (de und en), Platzhalter passen zusammen.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Oberflaechen-Texte: jeder Schluessel im Code steht in ui.json (de und en), Platzhalter passen zusammen.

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

import glob
import json
import os
import re
import string

UI_JSON = os.path.join("mods", "0000_core", "texts", "ui.json")
LANGS = ("de", "en")
PREFIXES = ("settings", "menu", "loading", "msg", "unit", "work", "shop", "about", "toolbar", "debug", "mic",
            "startup", "pet", "common", "window", "stat", "intro")
DYNAMIC = {   # Schluessel, die im Code zusammengesetzt werden: Stamm -> moegliche Enden
    "settings.analytics_status.{status}": ["off", "no_server", "active"],
    "settings.omni.status.{status}": ["starting", "active", "stopping", "restarting"],
    "settings.provider.{value}": ["ollama", "lmstudio", "openrouter"],
    "settings.provider_hint.{provider}": ["ollama", "lmstudio", "openrouter"],
    "settings.api_key_status.{source}": ["store", "env", "none"],
    "settings.omni.ocr_{value}": ["v5", "v6"],
    "settings.model_status.{result.status}": ["ok", "no_key", "bad_key", "no_credit", "not_found", "rate_limit",
                                              "unreachable", "timeout", "no_test", "failed"],
    "work.col.{k}": ["name", "type", "time", "effect", "unlock", "action"],
    "work.reward.{work_type.lower()}": ["work", "study", "play"],
    "work.type.{work_type.lower()}": ["work", "study", "play"],
    "stat.": ["food", "drink", "feeling", "strength", "health", "exp", "likability"],
}

with open(UI_JSON, encoding="utf-8") as fh:
    entries = json.load(fh)
texts = {e["id"]: e for e in entries}
check("keine doppelten ids", len(texts) == len(entries))
check("jeder Text auf Deutsch und Englisch", all(e.get(lang) for e in entries for lang in LANGS),
      [e["id"] for e in entries if not all(e.get(lang) for lang in LANGS)])

used, unknown_dynamic = set(), []
tr_call = re.compile(r"""\btr\(\s*(f?)(["'])([^"']+)\2""")
# Schluessel als String-Literal (Listen, Konstanten); module="..." sind Fehler-Module, keine Texte.
literal = re.compile(r"""(?<!module=)["']((?:%s)\.[a-z0-9_.]+)["']""" % "|".join(PREFIXES))
for path in glob.glob("*.py") + glob.glob(os.path.join("voice", "*.py")):
    if os.path.basename(path) == "exceptions.py":   # nur Fehlerklassen mit Modulnamen, keine Texte
        continue
    with open(path, encoding="utf-8") as fh:
        src = fh.read()
    used.update(m.group(3) for m in tr_call.finditer(src))
    used.update(m.group(1) for m in literal.finditer(src))

keys = set()
for key in used:
    if key in DYNAMIC:
        stem = key.split("{")[0]
        keys.update(stem + end for end in DYNAMIC[key])
    elif "{" in key:
        unknown_dynamic.append(key)
    else:
        keys.add(key)
check("keine unbekannten zusammengesetzten Schluessel (DYNAMIC ergaenzen)", not unknown_dynamic, unknown_dynamic)
missing = sorted(k for k in keys if k not in texts)
check("kein benutzter Schluessel fehlt in ui.json", not missing, missing)
info(f"{len(keys)} Schluessel benutzt, {len(texts)} in ui.json")
unused = sorted(k for k in texts if k not in keys)
if unused:
    info("in ui.json, im Code nicht gefunden (nur Hinweis): " + ", ".join(unused))

fmt = string.Formatter()
mismatch = []
for key, entry in texts.items():
    fields = {lang: {f for _, f, _, _ in fmt.parse(entry[lang]) if f} for lang in LANGS if entry.get(lang)}
    if len({tuple(sorted(v)) for v in fields.values()}) > 1:
        mismatch.append(key)
check("Platzhalter in de und en gleich", not mismatch, mismatch)
H.finish()
