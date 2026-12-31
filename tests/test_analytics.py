"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_analytics
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Analytics Contract: aus ohne Zustimmung und Server, kein Netz, nur erlaubte Felder, Wiederholung mit gleicher ID.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Analytics Contract: aus ohne Zustimmung und Server, kein Netz, nur erlaubte Felder, Wiederholung mit gleicher ID.
Alles laeuft mit einem Test-Transport; es wird nie wirklich gesendet.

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

import base64
import json
import os
import socket
import threading
import urllib.request

for key in [k for k in os.environ if k.startswith("ANALYTICS_")]:
    os.environ.pop(key)

# Jeder Netzversuch faellt hier auf.
network_calls = []
_real_connect = socket.socket.connect


def _no_connect(self, address):
    network_calls.append(address)
    raise OSError("Netz im Test gesperrt")


socket.socket.connect = _no_connect
urllib.request.urlopen = lambda *a, **k: network_calls.append(a) or (_ for _ in ()).throw(OSError("gesperrt"))

import analytics
from analytics_sender import AnalyticsConfig, AnalyticsSender, validate_event
from exceptions import ERROR_SINKS


def sender_threads():
    return [t for t in threading.enumerate() if t.name == "analytics-sender"]


# -- Vertrag im Repo --
with open(os.path.join(H.ROOT, "analytics_contract.json"), encoding="utf-8") as f:
    contract = json.load(f)
check("analytics_contract.json: enabled=false", contract["analytics"]["enabled"] is False)
check("kein Endpunkt im Repo", not contract["analytics"]["endpoint"])
check("Endpunkt und Schluessel nur ueber Umgebung",
      contract["analytics"]["endpoint_env"] == "ANALYTICS_ENDPOINT"
      and contract["analytics"]["auth_key_env"] == "ANALYTICS_KEY" and "auth_token_env" not in contract["analytics"])
check("keine Quellen, Stacktraces, Prompts, absoluten Pfade",
      not any(contract["error_integration"][k] for k in ("include_source", "include_stacktrace"))
      and not any(contract["privacy"][k] for k in ("allow_personal_data", "allow_secrets", "allow_prompts",
                                                    "allow_absolute_paths")))

# -- aus: kein Thread, keine Queue, kein Netz --
config, reason = AnalyticsConfig.from_environment(H.ROOT, {})
check("ohne ANALYTICS_ENABLED aus", not config.enabled and reason is None)
off = AnalyticsSender(config, root=H.ROOT, transport=lambda *a: network_calls.append(a) or 200)
off.start()
check("aus: enqueue nimmt nichts an", off.enqueue(off.build_event("app.lifecycle", "event")) is False)
check("aus: nichts gesendet", off.flush_once() == 0 and off.queued() == 0)
check("aus: kein Sender-Thread", not sender_threads())
check("aus: fan_out gibt die Senke unveraendert zurueck", off.fan_out(print) is print)

check("Status beim Start: off", analytics.status() == analytics.STATUS_OFF)
check("Zustimmung ohne Server: no_server", analytics.apply(True) == analytics.STATUS_NO_SERVER)
check("no_server: kein Sender-Thread", not sender_threads())
check("no_server: keine Fehler-Senke angehaengt", analytics._record not in ERROR_SINKS)
check("Abschalten: off", analytics.apply(False) == analytics.STATUS_OFF)

# -- unsichere Einstellungen bleiben aus --
KEY = base64.urlsafe_b64encode(b"nur-fuer-den-test-" * 2).decode("ascii")
cfg, why = AnalyticsConfig.from_environment(H.ROOT, {"ANALYTICS_ENABLED": "1",
                                                     "ANALYTICS_ENDPOINT": "https://user:pw@collector.test"})
check("Endpunkt mit Zugangsdaten abgelehnt", not cfg.enabled and why)
cfg, why = AnalyticsConfig.from_environment(H.ROOT, {"ANALYTICS_ENABLED": "1",
                                                     "ANALYTICS_ENDPOINT": "https://collector.test"})
check("ohne Schluessel aus", not cfg.enabled and why)
for name, extra in (("altes Token zaehlt nicht mehr", {"ANALYTICS_TOKEN": "altes-token"}),
                    ("zu kurzer Schluessel abgelehnt", {"ANALYTICS_KEY": KEY[:20]})):
    cfg, why = AnalyticsConfig.from_environment(H.ROOT, {"ANALYTICS_ENABLED": "1",
                                                         "ANALYTICS_ENDPOINT": "https://collector.test", **extra})
    check(name, not cfg.enabled and why)
cfg, why = AnalyticsConfig.from_environment(H.ROOT, {"ANALYTICS_ENABLED": "1", "ANALYTICS_ENDPOINT": "ftp://x.test",
                                                     "ANALYTICS_KEY": KEY})
check("nur http(s)", not cfg.enabled and why)
cfg, why = AnalyticsConfig.from_environment(H.ROOT, {"ANALYTICS_ENABLED": "1", "ANALYTICS_ENDPOINT": "http://collector.test",
                                                     "ANALYTICS_KEY": KEY})
check("http nach draussen abgelehnt", not cfg.enabled and why)

# -- an (nur mit Test-Transport) --
cfg, why = AnalyticsConfig.from_environment(H.ROOT, {"ANALYTICS_ENABLED": "1", "ANALYTICS_ENDPOINT": "https://collector.test",
                                                     "ANALYTICS_KEY": KEY}, version="0.9.0")
check("mit Endpunkt und Schluessel an", cfg.enabled and why is None, why)
check("Schluessel nicht in repr", KEY not in repr(cfg) and "nur-fuer-den-test" not in repr(cfg))
answers, sent, sent_headers = [503, 200], [], []


def transport(url, body, headers, timeout):
    sent.append(json.loads(body)["events"])
    sent_headers.append(headers)
    return answers.pop(0)


clock = [0.0]
on = AnalyticsSender(cfg, root=H.ROOT, transport=transport, clock=lambda: clock[0])
inside = os.path.join(H.ROOT, "analytics.py")
outside = os.path.join(os.path.abspath(os.sep), "Elsewhere", "secret.py")
event = on.record_dashboard_error({
    "code": "VPET-102", "module": "analytics", "cause": "OSError: kaputt",
    "traceback": f'File "{outside}", line 3, in other\nFile "{inside}", line 80, in start\n'})
check("Fehler-Ereignis erzeugt", event is not None)
error = (event or {}).get("error", {})
check("nur code, fingerprint, Datei, Zeile", set(error) == {"code", "fingerprint", "affected_file", "line"}, error)
check("Datei projekt-relativ", error.get("affected_file") == "analytics.py", error.get("affected_file"))
check("kein Stacktrace, keine Ursache im Ereignis", "kaputt" not in json.dumps(event) and "secret" not in json.dumps(event))
check("Ereignis gueltig", not validate_event(event), validate_event(event))
again = on.record_dashboard_error({"code": "VPET-102", "module": "analytics", "cause": "OSError: kaputt",
                                   "traceback": f'File "{inside}", line 80, in start\n'})
check("neues Auftreten: neue ID, gleicher Fingerprint",
      again and again["event_id"] != event["event_id"]
      and again["error"]["fingerprint"] == error.get("fingerprint"))
check("ohne Projektdatei kein Ereignis",
      on.record_dashboard_error({"code": "VPET-102", "traceback": f'File "{outside}", line 1, in x\n'}) is None)

on.flush_once()
clock[0] += 3600
on.flush_once()
check("zwei Sendeversuche", len(sent) == 2, len(sent))
check("Wiederholung mit gleichen IDs",
      len(sent) == 2 and [e["event_id"] for e in sent[0]] == [e["event_id"] for e in sent[1]])
check("danach leer", on.queued() == 0)
check("Pakete signiert, kein Token und kein Schluessel im Kopf",
      all({"Content-Digest", "Signature-Input", "Signature"} <= set(h) and "Authorization" not in h
          and f'keyid="{contract["project"]["id"]}"' in h["Signature-Input"] and KEY not in str(h) for h in sent_headers))
check("jeder Versuch neu signiert", len({h["Signature-Input"] for h in sent_headers}) == len(sent_headers) == 2)

bad = dict(event, error=dict(error, affected_file=inside))
check("absoluter Pfad wird abgelehnt", validate_event(bad))
check("unbekannter Tag wird abgelehnt", validate_event(dict(event, tags={"user": "x"})))
check("unbekanntes Feld wird abgelehnt", validate_event(dict(event, prompt="hallo")))
check("ungueltiges Ereignis kommt nicht in die Queue", on.enqueue(bad) is False)

socket.socket.connect = _real_connect
check("kein einziger Netzversuch", not network_calls, network_calls)
H.finish()
