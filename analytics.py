"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  analytics
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Freiwillige Diagnose-Daten (wie "Diagnose" im Original-VPet), Standard: aus.

  New in v0.10.0:
    - Analytics Contract 1.4.0: signierte Pakete (jcomm) statt gemeinsamem Token, ausserhalb des PCs nur https.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Freiwillige Diagnose-Daten (wie "Diagnose" im Original-VPet), Standard: aus.

Sendet nur, wenn der Nutzer es in den Einstellungen erlaubt UND ein Analytics-Server eingerichtet ist
(ANALYTICS_ENDPOINT + ANALYTICS_KEY als Umgebungsvariable oder in voice/.env -- nie im Code). Sonst gibt es
keinen Thread, keine Warteschlange und keinen Netzwerkzugriff. Der Schluessel wird nie gesendet, er unterschreibt
nur; ein Server ausserhalb dieses PCs braucht https (eigenes Zertifikat: ANALYTICS_CA_FILE).

Was gesendet wird (analytics_sender.py, Analytics Contract 1.4): Start/Ende, CPU- und RAM-Verbrauch und bei
Fehlern nur der Fehlercode (VPET-xxx), ein anonymer Fingerabdruck und Datei + Zeile im Programm. Keine Texte,
keine Gespraeche, keine Prompts, keine Pfade, keine persoenlichen Daten.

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

import app_info
from analytics_sender import AnalyticsConfig, AnalyticsSender
from exceptions import ERROR_SINKS, DependencyUnavailableError, report_error

STATUS_OFF = "off"                  # Nutzer hat nicht zugestimmt
STATUS_NO_SERVER = "no_server"      # zugestimmt, aber kein Server eingerichtet -> nichts wird gesendet
STATUS_ACTIVE = "active"

_sender = None
_status = STATUS_OFF


def configured():
    """Ist ein Server eingerichtet (Endpunkt + Schluessel vorhanden)? Prueft nur, ob die Werte da sind."""
    return bool(os.environ.get("ANALYTICS_ENDPOINT", "").strip() and os.environ.get("ANALYTICS_KEY", "").strip())


def status():
    return _status


def apply(opt_in):
    """An/aus nach der Einstellung. Darf jederzeit gerufen werden (auch aus dem Einstellungsfenster)."""
    if opt_in:
        start()
    else:
        stop()
    return _status


def start():
    global _sender, _status
    if _sender is not None:
        return _status
    env = dict(os.environ, ANALYTICS_ENABLED="1")
    config, reason = AnalyticsConfig.from_environment(app_info.APP_DIR, env, version=app_info.VERSION)
    if not config.enabled:
        _status = STATUS_NO_SERVER
        if configured() and reason:
            report_error(DependencyUnavailableError(f"Analytics bleibt aus: {reason}.", module="analytics"),
                         level=logging.WARNING)
        return _status
    _sender = AnalyticsSender(config, root=app_info.APP_DIR, on_failure=_delivery_failed)
    _sender.start()
    ERROR_SINKS.append(_record)
    _status = STATUS_ACTIVE
    return _status


def stop():
    global _sender, _status
    sender, _sender = _sender, None
    if _record in ERROR_SINKS:
        ERROR_SINKS.remove(_record)
    if sender is not None:
        sender.stop()
    _status = STATUS_OFF


def _record(error):
    sender = _sender
    if sender is not None:
        sender.record_exception(error)


def _delivery_failed(problem):
    # Nur loggen, nicht report_error: sonst wuerde ein Sendefehler wieder als Analytics-Ereignis enden.
    error = DependencyUnavailableError(f"Analytics-Server nicht erreichbar ({problem.get('reason', 'unbekannt')}).",
                                       module="analytics")
    logging.getLogger("analytics").warning("[%s] %s", error.code, error)
