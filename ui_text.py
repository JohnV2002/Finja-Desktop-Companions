"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  ui_text
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Oberflaechen-Texte aus den Mods: tr("menu.feed") statt fester Strings im Code.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Oberflaechen-Texte aus den Mods: tr("menu.feed") statt fester Strings im Code.

Die Texte stehen als Inhaltsart "texts" in den Mods (Finjas eigene in mods/0000_core/texts/ui.json). Jeder
Eintrag hat eine id und je Sprache einen Text: {"id": "menu.feed", "de": "Kaufen & Füttern...", "en": "..."}.
Eine spaetere Mod kann einzelne Texte ersetzen oder eine Sprache dazugeben. Platzhalter wie {name} fuellt
tr(key, name=...); {pet} ist immer der eingestellte Name des Pets. Fehlt ein Text, zeigt die Oberflaeche die id (und das Log einmal eine VPET-503-Warnung) --
so faellt eine Luecke auf, statt dass ein Knopf leer bleibt.

install() laeuft einmal beim Start (vor dem Ladebildschirm), danach ist tr() von ueberall nutzbar.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from __future__ import annotations

import logging

from exceptions import ModLoadError, report_error

AUTO = "auto"
FALLBACK_LANG = "en"
DEFAULT_PET_NAME = "Finja"
_texts = {}
_lang = FALLBACK_LANG
_pet_name = DEFAULT_PET_NAME
_reported = set()


def system_language():
    """Zweistellige Sprache des Systems (z. B. "de"), "" wenn unbekannt."""
    from PySide6.QtCore import QLocale
    return QLocale.system().name()[:2].lower()


def resolve_language(setting, available):
    """Einstellung -> echte Sprache: feste Sprache, wenn vorhanden; sonst ("auto") Systemsprache, sonst Englisch."""
    available = list(available) or [FALLBACK_LANG]
    if setting in available:
        return setting
    system = system_language()
    if system in available:
        return system
    return FALLBACK_LANG if FALLBACK_LANG in available else available[0]


def install(registry, lang):
    """Texte der Sprache lang aus der Mod-Registry uebernehmen ("auto" wird aufgeloest)."""
    global _texts, _lang
    _lang = resolve_language(lang, registry.languages())
    _texts = registry.texts(_lang)


def set_pet_name(name):
    """Name des Pets fuer den Platzhalter {pet} in allen Texten."""
    global _pet_name
    _pet_name = (name or "").strip() or DEFAULT_PET_NAME


def pet_name():
    return _pet_name


def language():
    return _lang


def has(key):
    return key in _texts


def tr(key, **values):
    """Text zu key, Platzhalter mit values gefuellt. Fehlt er: die id selbst."""
    text = _texts.get(key)
    if text is None:
        _report(key, "fehlt in den Mods (texts)")
        return key
    if "{pet}" in text:
        values.setdefault("pet", _pet_name)
    if not values:
        return text
    try:
        return text.format(**values)
    except (KeyError, IndexError, ValueError, AttributeError) as cause:
        _report(key, f"hat einen kaputten Platzhalter ({type(cause).__name__})")
        return text


def _report(key, problem):
    if key in _reported:
        return
    _reported.add(key)
    report_error(ModLoadError(f"Oberflaechen-Text '{key}' {problem}.", module="mods.texts", text_id=key),
                 level=logging.WARNING)
