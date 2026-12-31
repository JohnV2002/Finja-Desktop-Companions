"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_settings
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Standards, Sprache, Name, Hauptbildschirm und das Einstellungsfenster (offscreen, ohne Netz, ohne Platte).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Standards, Sprache, Name, Hauptbildschirm und das Einstellungsfenster (offscreen, ohne Netz, ohne Platte).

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
from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QPushButton, QTabWidget, QWidget
app = QApplication(sys.argv[:1])

import analytics
import mod_loader
import screen_binding
import ui_text
from pet_settings import PetSettings
from voice import brain

# -- Standards --
s = PetSettings()
want = {"scale": 0.38, "opacity": 0.0, "streamer_mode": False, "render_3d": True, "idle_chatter": True,
        "dance_to_music": True, "dance_to_any_sound": False, "needs_enabled": True, "bubble_seconds": 12.0, "omni_enabled": False,
        "omni_vision_enabled": False, "omni_vlm_backend": "openrouter", "omni_stream_mode": True,
        "omni_auto_detect_obs": True, "omni_lang": "auto", "ui_language": "auto", "monitor": "primary",
        "name": "Finja", "brain_provider": "ollama", "analytics_opt_in": False}
wrong = {k: s.get(k) for k, v in want.items() if s.get(k) != v}
check("Standards fuer neue Installationen", not wrong, wrong)
check("Blockliste enthaelt Discord/WhatsApp/Signal/Passwortmanager",
      {"discord", "whatsapp", "signal", "bitwarden", "keepass"} <= set(s.get("omni_stream_blocklist")))
check("alte Datei behaelt Werte", PetSettings({"scale": 0.5, "monitor": "", "omni_lang": "de"}).get("monitor") == "")
check("leerer Name ungueltig", PetSettings({"name": "  "}).get("name") == "Finja")
check("zu langer Name ungueltig", PetSettings({"name": "x" * 30}).get("name") == "Finja")

# -- Sprache und Name --
mods = mod_loader.load_mods()
check("feste Sprache bleibt", ui_text.resolve_language("de", ["de", "en"]) == "de")
check("unbekannte Sprache -> vorhandene", ui_text.resolve_language("auto", ["en", "fr"]) in ("en", "fr")
      and ui_text.resolve_language("xx", ["de", "en"]) in ("de", "en"))
system_language = ui_text.system_language
ui_text.system_language = lambda: "ja"
check("auto + fremde Systemsprache -> Englisch", ui_text.resolve_language("auto", ["de", "en"]) == "en")
ui_text.system_language = lambda: "de"
check("auto + deutsches System -> Deutsch", ui_text.resolve_language("auto", ["de", "en"]) == "de")
ui_text.install(mods, "auto")
check("install loest auto auf", ui_text.language() == "de")
ui_text.system_language = system_language

ui_text.set_pet_name("Nori")
check("{pet} in Texten", ui_text.tr("settings.title") == "Nori – Einstellungen" and "Nori" in ui_text.tr("msg.ill_no_work"))
check("Lizenztext bleibt Finja", "Finja" in ui_text.tr("about.license"))
check("{pet} mit anderen Platzhaltern", "{" not in ui_text.tr("settings.character_item_tip", description="d", mod="m"))
brain.configure(name="Nori", persona="")
check("Persona mit Name", brain.current_persona().startswith("Du bist Nori,") and "{name}" not in brain.default_persona())
brain.configure(persona="Ich bin {name} der Test.")
check("eigener Prompt mit {name}", brain.current_persona() == "Ich bin Nori der Test.")
brain.configure(persona="", name="Finja")
ui_text.set_pet_name("")
check("leerer Name -> Finja", ui_text.pet_name() == "Finja")

# -- Bildschirm --
check("primary = Hauptbildschirm", screen_binding.find_screen("primary") is app.primaryScreen()
      and screen_binding.is_connected("primary"))
check("Bildschirm-Name uebersetzt", screen_binding.describe(app.primaryScreen(), 0).startswith("Bildschirm 1:"))
ui_text.install(mods, "en")
check("Bildschirm-Name englisch", screen_binding.describe(app.primaryScreen(), 0).startswith("Screen 1:"))

# -- Einstellungsfenster --
import settings_dialog as D

D.brain.requests.get = lambda *a, **k: (_ for _ in ()).throw(D.brain.requests.exceptions.ConnectionError("aus"))
for name in ("ANALYTICS_ENDPOINT", "ANALYTICS_KEY"):   # kein Server: Analytics darf nie senden
    os.environ.pop(name, None)


class Pet(QWidget):
    """Gerade genug vom Pet-Fenster fuer den Dialog. Unbekannte change_/set_-Aufrufe werden nur gemerkt."""

    def __init__(self, provider="ollama"):
        super().__init__()
        self.settings = PetSettings()
        self.settings.data.update(brain_provider=provider)
        self.omni_service = None
        self.mods = mods
        self.show_debug = False
        self.calls = []

    def brain_provider(self):
        p = self.settings.get("brain_provider")
        return p if p in brain.provider_ids() else brain.DEFAULT_PROVIDER

    def monitor_screen(self):
        return screen_binding.find_screen(self.settings.get("monitor"))

    def change_name(self, name):
        name = " ".join((name or "").split())[:24] or "Finja"
        self.settings.data["name"] = name
        ui_text.set_pet_name(name)
        return name

    def change_persona_prompt(self, text):
        self.settings.set("persona_prompt", text.strip(), save=False)
        brain.configure(persona=text)

    def change_analytics(self, on):
        return analytics.apply(on)

    def change_ui_language(self, lang):
        ui_text.install(self.mods, lang)
        self.calls.append(("lang", lang))

    def set_debug(self, on):
        self.calls.append(("debug", on))

    def __getattr__(self, name):
        if name.startswith(("change_", "open_", "enable_", "reset_", "set_")):
            return lambda *a, **k: self.calls.append((name, a))
        raise AttributeError(name)


def visible_texts(widget):
    return [w.text() for cls in (QLabel, QCheckBox, QPushButton) for w in widget.findChildren(cls) if w.text()]


for provider, expected in (("ollama", "ollama"), ("gibtsnicht", brain.DEFAULT_PROVIDER)):
    d = D.SettingsDialog(Pet(provider))
    d.show(); app.processEvents()
    check(f"Provider {provider!r} -> Auswahl {expected!r}", d._provider_combo.currentData() == expected,
          d._provider_combo.currentData())
    leftovers = [t for t in visible_texts(d) if "." in t and " " not in t and t.islower()]
    check(f"keine Text-ids statt Texten ({provider})", not leftovers, leftovers)
    d.close()

pet = Pet()
d = D.SettingsDialog(pet)
d.show(); app.processEvents()
tabs = d.findChild(QTabWidget)
info("Tabs: " + ", ".join(tabs.tabText(i) for i in range(tabs.count())))
check("Tabs da", tabs.count() >= 4)
check("Monitor-Auswahl steht auf Hauptbildschirm", d._monitor_combo.currentData() == "primary"
      and d._monitor_combo.currentText() == "Main screen (full screen)")
check("Buehnen-Regler aus (gebunden)", not d._stage_w_slider.isEnabled())
check("Sprache: Automatisch", d._language_combo.currentData() == "auto")
if hasattr(d, "_omni_lang_combo"):
    check("Omni-Sprache: wie Oberflaeche", d._omni_lang_combo.currentData() == "auto")
check("Name-Feld", d._name_edit.text() == "Finja")
d._name_edit.setText("  Mo   Mo  ")
d._on_name_changed()
check("Name bereinigt + Titel", d._name_edit.text() == "Mo Mo" and ui_text.tr("settings.title") == "Mo Mo – Settings")
check("Groesse 38 / Deckkraft 0 / Blase 12", d._scale_slider.value() == 38 and d._opacity_slider.value() == 0
      and d._bubble_slider.value() == 12)

d._persona_edit.setPlainText("Du bist Testfuchs.")
d._on_persona_saved()
check("eigener Prompt gespeichert", pet.settings.get("persona_prompt") == "Du bist Testfuchs."
      and brain.current_persona() == "Du bist Testfuchs.")
d._on_persona_reset()
check("Prompt zurueckgesetzt", pet.settings.get("persona_prompt") == ""
      and brain.current_persona() == brain.default_persona())
d._debug_check.setChecked(True)
check("Debug-Haken ruft set_debug", pet.calls[-1] == ("debug", True))
d._analytics_check.setChecked(True)
on_status, on_text = analytics.status(), d._analytics_status.text()
d._analytics_check.setChecked(False)
check("Analytics an ohne Server -> no_server", on_status == "no_server", on_status)
check("Analytics aus -> off, Status-Text wechselt", analytics.status() == "off" and on_text != d._analytics_status.text())
d._language_combo.setCurrentIndex(d._language_combo.findData("de"))
check("Sprachwechsel ruft change_ui_language", pet.calls[-1] == ("lang", "de"))
check("Version unten rechts", any(t.startswith("v0.") for t in visible_texts(d)))
d.close()

# -- Sprache live wechseln: offene Fenster werden in der neuen Sprache neu gebaut --
import vpet_app
from hover_toolbar import HoverToolbar


class LivePet(Pet):
    for _name in ("change_ui_language", "_retranslate_windows", "open_settings_dialog", "_show_tool_window"):
        locals()[_name] = vpet_app.VPetWindow.__dict__[_name]   # mit staticmethod-Huelle
    del _name

    def __init__(self):
        super().__init__()
        self.settings_dialog = self.about_dialog = self.mic_dialog = None
        self.hover_toolbar = HoverToolbar(self)


ui_text.install(mods, "de")
live = LivePet()
live.open_settings_dialog()
old_dialog = live.settings_dialog
old_dialog.set_current_tab(2)
app.processEvents()
de_title, de_buttons = old_dialog.windowTitle(), [b.text() for b in live.hover_toolbar.findChildren(QPushButton)]
old_dialog._language_combo.setCurrentIndex(old_dialog._language_combo.findData("en"))
app.processEvents()
new_dialog = live.settings_dialog
check("Einstellungen neu gebaut und wieder offen", new_dialog is not old_dialog and new_dialog.isVisible())
check("Titel jetzt englisch", new_dialog.windowTitle() != de_title and new_dialog.windowTitle().endswith("Settings"),
      new_dialog.windowTitle())
check("gleicher Tab wie vorher", new_dialog.current_tab() == 2, new_dialog.current_tab())
check("Sprache gespeichert", live.settings.get("ui_language") == "en")
en_buttons = [b.text() for b in live.hover_toolbar.findChildren(QPushButton)]
check("Toolbar englisch", en_buttons != de_buttons and en_buttons[0] == ui_text.tr("toolbar.feed"), en_buttons)
new_dialog._check_job = ("ollama", "x")     # laufender Modell-Test: Fenster bleibt, bis er fertig ist
new_dialog._language_combo.setCurrentIndex(new_dialog._language_combo.findData("de"))
app.processEvents()
check("waehrend Modell-Test kein Neuaufbau", live.settings_dialog is new_dialog)
new_dialog._check_job = None
new_dialog.close()

# -- "Ueber": Schliessen-Knopf steht unter dem letzten Absatz, kein Text abgeschnitten --
import about_dialog

for lang in ("de", "en"):
    ui_text.install(mods, lang)
    about = about_dialog.AboutDialog()
    about.show(); app.processEvents()
    wrapped = [label for label in about.findChildren(QLabel) if label.wordWrap()]
    cut = [label.text()[:30] for label in wrapped if label.height() < label.heightForWidth(label.width())]
    lowest = max(label.geometry().bottom() for label in wrapped)
    button = next(b for b in about.findChildren(QPushButton) if b.text() == ui_text.tr("common.close"))
    check(f"Ueber ({lang}): kein Absatz abgeschnitten", not cut, cut)
    check(f"Ueber ({lang}): Schliessen unter dem Text", button.geometry().top() > lowest,
          (button.geometry().top(), lowest))
    about.close()
H.finish()
