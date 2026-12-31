"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_keys
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: API-Schluessel, Modell-Test, Preise, Fehlermeldungen und Omni-Pause -- ohne Netz und ohne echten Keyring.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

API-Schluessel, Modell-Test, Preise, Fehlermeldungen und Omni-Pause -- ohne Netz und ohne echten Keyring.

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

H.offscreen()
import os
import sys
import threading
import time

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv[:1])

import requests
import secrets_store
from voice import brain


class FakeKeyring:
    def __init__(self):
        self.data = {}

    def get_password(self, service, name):
        return self.data.get((service, name))

    def set_password(self, service, name, value):
        self.data[(service, name)] = value

    def delete_password(self, service, name):
        del self.data[(service, name)]


fake = FakeKeyring()
secrets_store.keyring = fake
os.environ.pop("OPENROUTER_API_KEY", None)


class Resp:
    def __init__(self, code, body):
        self.status_code = code
        self._body = body

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(f"{self.status_code} Client Error", response=self)

    def close(self):
        pass


MODELS = {"data": [
    {"id": "google/gemini-3.5-flash", "pricing": {"prompt": "0.0000003", "completion": "0.0000025"}},
    {"id": "meta/free-model:free", "pricing": {"prompt": "0", "completion": "0"}},
]}
post_code = {"value": 200}
posts = []


def fake_get(url, timeout=None, **kw):
    if "openrouter" in url:
        return Resp(200, MODELS)
    raise requests.exceptions.ConnectionError("kein Dienst")


def fake_post(url, json=None, headers=None, timeout=None, **kw):
    posts.append((url, json, dict(headers or {})))
    code = post_code["value"]
    body = {"choices": [{"message": {"content": "Hallo!"}}]} if code < 400 else {"error": {"message": f"Fehler {code}"}}
    return Resp(code, body)


requests.get = fake_get
requests.post = fake_post


# --- secrets_store ---
check("ohne Schluessel: none", secrets_store.source("OPENROUTER_API_KEY") == "none")
os.environ["OPENROUTER_API_KEY"] = "env-wert"
check("aus env", secrets_store.source("OPENROUTER_API_KEY") == "env" and secrets_store.get("OPENROUTER_API_KEY") == "env-wert")
secrets_store.save("OPENROUTER_API_KEY", "  gespeichert  ")
check("gespeichert gewinnt", secrets_store.get("OPENROUTER_API_KEY") == "gespeichert" and secrets_store.source("OPENROUTER_API_KEY") == "store")
secrets_store.save("OPENROUTER_API_KEY", "")
check("entfernt -> env", secrets_store.source("OPENROUTER_API_KEY") == "env")
os.environ.pop("OPENROUTER_API_KEY")

# --- brain ---
check("Persona minimal", len(brain.DEFAULT_PERSONA) < 500 and "frech" not in brain.DEFAULT_PERSONA)
info("Persona:", len(brain.DEFAULT_PERSONA), "Zeichen")
r = brain.check_model("openrouter", "google/gemini-3.5-flash")
check("Test ohne Schluessel -> no_key", r.status == "no_key" and not posts)
try:
    brain.ask("hi", provider="openrouter", model="x")
    check("ask ohne Schluessel wirft", False)
except brain.ModelResponseError as error:
    check("ask ohne Schluessel -> status no_key", error.context.get("status") == "no_key")
secrets_store.save("OPENROUTER_API_KEY", "test-key")
r = brain.check_model("openrouter", "aion-labs/aion-2.0")
check("unbekanntes Modell -> not_found ohne Anfrage", r.status == "not_found" and not posts)
r = brain.check_model("openrouter", "google/gemini-3.5-flash")
check("ok + Preis", r.ok and r.price == (0.3, 2.5) and posts[-1][2]["Authorization"] == "Bearer test-key"
      and posts[-1][1]["max_tokens"] == 16)
info("Preis/Antwort ca.", brain.reply_cost(r.price))
check("Gratis-Modell Preis 0", brain.model_price("openrouter", "meta/free-model:free") == (0.0, 0.0))
check("lokal kostenlos", brain.model_price("ollama", "egal") == (0.0, 0.0))
for code, status in ((401, "bad_key"), (402, "no_credit"), (404, "not_found"), (429, "rate_limit"), (500, "failed")):
    post_code["value"] = code
    r = brain.check_model("openrouter", "google/gemini-3.5-flash")
    try:
        brain.ask("hi", provider="openrouter", model="google/gemini-3.5-flash")
        err = None
    except brain.ModelResponseError as error:
        err = error
    check(f"HTTP {code} -> {status}", r.status == status and err is not None and err.context["status"] == status
          and f"Fehler {code}" in str(err))
    if code == 402:
        info("Meldung:", err)
post_code["value"] = 200
r = brain.check_model("ollama", "llama3.1")
check("Ollama aus -> unreachable", r.status == "unreachable")
check("Schluessel nie in Fehlermeldung", all("test-key" not in str(x) for x in (r.detail,)))

# --- Einstellungsfenster ---
import mod_loader
import ui_text
mods = mod_loader.load_mods()
ui_text.install(mods, "de")
import screen_binding as SB
from pet_settings import PetSettings
from PySide6.QtWidgets import QWidget
import settings_dialog as D


class Pet(QWidget):
    def __init__(self, provider, mods):
        super().__init__()
        self.settings = PetSettings()
        self.settings.data.update(brain_provider=provider)
        self.omni_service = None
        self.mods = mods
        self.show_debug = False

    def brain_provider(self):
        return self.settings.get("brain_provider")

    def monitor_screen(self):
        return SB.find_screen(self.settings.get("monitor"))

    def change_brain_provider(self, value):
        self.settings.data["brain_provider"] = value

    def change_provider_model(self, provider, model):
        self.settings.data[f"{provider}_model"] = model   # nur im Speicher, nie auf die Platte

    def __getattr__(self, name):
        if name.startswith(("change_", "open_", "enable_", "reset_", "set_")):
            return lambda *a, **k: None
        raise AttributeError(name)

fake.data.clear()
pet = Pet("openrouter", mods)
pet.settings.data["openrouter_model"] = "google/gemini-3.5-flash"
d = D.SettingsDialog(pet)
d.show()


def wait(pred, sec=5):
    end = time.time() + sec
    while time.time() < end and not pred():
        app.processEvents()
        time.sleep(0.02)
    return pred()


wait(lambda: d._model_job is None)
check("Schluessel-Feld sichtbar (openrouter)", not d._key_widget.isHidden() and not d._check_widget.isHidden())
info("Status:", d._key_status.text(), "| Preis:", d._price_label.text())
check("Preis angezeigt", "0.3" in d._price_label.text() and "2.5" in d._price_label.text())
d._key_edit.setText("neu-key")
d._on_key_saved()
check("gespeichert, Feld leer", fake.data.get(("finja_vpet_keys", "OPENROUTER_API_KEY")) == "neu-key"
      and d._key_edit.text() == "" and "gespeichert" in d._key_status.text())
wait(lambda: d._check_job is None)
info("Test:", d._check_status.text())
check("Test nach Speichern ok", "antwortet" in d._check_status.text())
post_code["value"] = 402
d._start_model_check(); wait(lambda: d._check_job is None)
info("Test 402:", d._check_status.text())
check("402 -> Guthaben", "Guthaben" in d._check_status.text())
post_code["value"] = 200
d._on_key_cleared(); info("nach Entfernen:", d._key_status.text(), d._key_clear_btn.isEnabled(), fake.data)
check("entfernt", "kein schl" in d._key_status.text().lower() and not d._key_clear_btn.isEnabled())
d._provider_combo.setCurrentIndex(d._provider_combo.findData("ollama"))
wait(lambda: d._model_job is None)
check("Ollama: kein Schluessel-Feld, Preis lokal", d._key_widget.isHidden() and "PC" in d._price_label.text())
check("Schluessel nirgends im Fenster",
      all("neu-key" not in w.text() for w in d.findChildren(D.QLabel)))
d.close()

# --- Omni-Pause ---
import vpet_app


class Service:
    def active_session(self):
        return self

    def peek_last_app(self):
        return "Editor"

    def peek_wants_fullscreen(self):
        return False

    def get_context(self, seconds=0):
        return "[12:00] Editor (gesehen) Text"

    def effective_stream_mode(self):
        return False


calls = []


def failing_ask(*a, **k):
    calls.append(time.time())
    raise brain.ModelResponseError("Provider 'openrouter': kein Guthaben mehr beim Anbieter.", provider="openrouter")


vpet_app.brain.ask = failing_ask
reports = []
vpet_app.report_error = lambda error, **k: reports.append(error)
W = vpet_app.OmniCommentWorker
W.POLL_SEC, W.AMBIENT_SEC, W.BACKOFF_SEC, W.MAX_BACKOFF_SEC = 0.01, 0.01, 0.1, 0.4
model = {"value": "a"}
w = W(Service(), lambda: True, lambda: "openrouter", lambda: model["value"], lambda: "de")
t = threading.Thread(target=w.run, daemon=True)
t.start()
time.sleep(1.2)
n1 = len(calls)
r1 = len(reports)
model["value"] = "b"
time.sleep(0.05)
w.stop(); t.join(2)
info(f"Versuche in 1.2 s: {n1} (ohne Pause waeren es ~100), Meldungen: {r1}")
check("Pause greift", 3 <= n1 <= 6)
check("gleicher Fehler nur einmal gemeldet", r1 == 1)
check("Modellwechsel -> sofort neu", len(calls) > n1)

H.finish()
