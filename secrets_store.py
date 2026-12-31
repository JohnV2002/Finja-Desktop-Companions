"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  secrets_store
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: API-Schluessel (z. B. OPENROUTER_API_KEY) sicher ablegen: im Windows-Anmeldeinformationsspeicher (keyring).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

API-Schluessel (z. B. OPENROUTER_API_KEY) sicher ablegen: im Windows-Anmeldeinformationsspeicher (keyring).

Reihenfolge beim Lesen: zuerst der gespeicherte Schluessel aus dem Einstellungsfenster, sonst die
Umgebungsvariable bzw. voice/.env. Schluessel landen nie in finja_settings.json, im Log oder in einer
Fehlermeldung. Fehlt keyring, geht nur der Weg ueber voice/.env (das meldet available()).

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
import os

from exceptions import ConfigurationLoadError, ConfigurationSaveError, DependencyUnavailableError, report_error

SERVICE = "finja_vpet_keys"
SOURCE_STORE = "store"      # im Einstellungsfenster gespeichert
SOURCE_ENV = "env"          # aus Umgebung / voice/.env
SOURCE_NONE = "none"

try:
    import keyring
    from keyring.errors import KeyringError
except ImportError as _cause:   # optional: ohne keyring nur voice/.env
    keyring = None
    KeyringError = Exception    # wird nur gefangen, wenn keyring da ist
    report_error(DependencyUnavailableError("keyring fehlt -- API-Schluessel nur ueber voice/.env.",
                                            module="secrets", cause=_cause), level=logging.WARNING)


def available():
    """Kann das Einstellungsfenster Schluessel speichern?"""
    return keyring is not None


def _stored(name):
    if keyring is None:
        return ""
    try:
        return keyring.get_password(SERVICE, name) or ""
    except KeyringError as cause:
        report_error(ConfigurationLoadError("Gespeicherter Schluessel nicht lesbar.", module="secrets",
                                            cause=cause, key_name=name), level=logging.WARNING)
        return ""


def get(name):
    """Schluessel name ("" wenn keiner da ist)."""
    return _stored(name) or os.environ.get(name, "").strip()


def source(name):
    """Woher der Schluessel kommt: SOURCE_STORE, SOURCE_ENV oder SOURCE_NONE."""
    if _stored(name):
        return SOURCE_STORE
    return SOURCE_ENV if os.environ.get(name, "").strip() else SOURCE_NONE


def save(name, value):
    """Schluessel speichern ("" loescht ihn). True bei Erfolg."""
    if keyring is None:
        return False
    value = (value or "").strip()
    try:
        if value:
            keyring.set_password(SERVICE, name, value)
        elif _stored(name):
            keyring.delete_password(SERVICE, name)
    except KeyringError as cause:
        report_error(ConfigurationSaveError("Schluessel konnte nicht gespeichert werden.", module="secrets",
                                            cause=cause, key_name=name))
        return False
    return True
