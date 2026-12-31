"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  pet_settings
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Persistente Einstellungen für Finja -- in finja_settings.json, getrennt vom Spielstand (finja_save.json).

  New in v0.10.0:
    - newyear_seen: letztes Jahr, das Finja schon mit Feuerwerk begruesst hat.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Persistente Einstellungen für Finja -- in finja_settings.json, getrennt vom
Spielstand (finja_save.json). Beim Start geladen, bei Änderung gespeichert.

Bewusst simpel (dict + get/set), damit das Settings-Fenster + spätere Mods
leicht andocken können.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from copy import deepcopy
import json
import logging
import os
from sys import float_info

from app_paths import data_path
from exceptions import ConfigurationLoadError, ConfigurationSaveError, report_error
from json_store import write_json

SETTINGS_FILE = data_path("finja_settings.json")
logger = logging.getLogger(__name__)

# Standards einer frischen Installation (bestehende finja_settings.json behalten ihre Werte).
DEFAULTS = {
    "name": "Finja",         # Name des Pets (Texte, Prompt); aenderbar in den Einstellungen
    "scale": 0.38,           # SCALE_FACTOR (gilt fuer 1080p, gebunden wird mit der Aufloesung skaliert)
    "opacity": 0.0,          # Hintergrund-Deckkraft (0 = Buehne unsichtbar)
    "streamer_mode": False,  # Greenscreen-Hintergrund
    "always_on_top": True,
    "click_through": False,
    "needs_enabled": True,   # Alltags-Ticks an/aus (Needs, Arbeit, EXP)
    "display_mood": "Happy",  # angezeigter Mood wenn needs aus (wie VPet)
    "tick_seconds": 15,      # Stat-Tick-Intervall (TICK_SECONDS)
    "pickup_hold_ms": 280,   # Long-Press bis Hochheben
    "throw_speed": 45,       # max. Wurfgeschwindigkeit
    "idle_chatter": True,    # gelegentliches Sprechblasen-Geplapper
    "dance_to_music": True,  # 3D: tanzt, wenn laenger Musik laeuft (liest nur den Ausgabepegel)
    "dance_to_any_sound": False,  # auch zu YouTube-Videos, Filmen und Spielen tanzen, nicht nur zu Musikprogrammen
    "voice_volume": 0.5,     # Lautstaerke der TTS-Ausgabe (0.0-1.0)
    "bubble_seconds": 12.0,  # wie lange eine Sprechblase sichtbar bleibt
    "voice_vad_threshold": 0.045,  # RMS-Schwelle: ab wann die VAD "Sprache" erkennt
    "brain_provider": "ollama",  # welcher LLM-Provider Finjas Antworten liefert (lokal, kostenlos)
    "ollama_model": "",      # leer = Default aus voice/.env (OLLAMA_MODEL)
    "lmstudio_model": "",    # leer = Default aus voice/.env (LMSTUDIO_MODEL)
    "openrouter_model": "",  # leer = Default aus voice/.env (CHAT_MODEL)
    "provider_models": {},   # Modelle fuer Provider aus Plugins: {provider: modell}
    "persona_prompt": "",    # eigener System-Prompt fuer Finja; leer = eingebauter Standard
    "ui_language": "auto",   # Sprache der Oberflaeche; "auto" = Systemsprache, sonst Englisch (ui_text.py)
    "debug_mode": False,     # Debug-HUD und Test-Eintraege im Rechtsklick-Menue (Taste D)
    "analytics_opt_in": False,  # freiwillige Diagnose-Daten (siehe analytics.py), sendet nur mit Server
    "omni_enabled": False,   # Bildschirm-Bewusstsein -- bewusst opt-in (Privacy)
    "omni_vision_enabled": False,  # Szenen beschreiben (VLM), nicht nur Titel+OCR lesen -- bewusst opt-in
    "omni_vlm_backend": "openrouter",  # "local" (Ollama) oder "openrouter" (Cloud)
    "omni_stream_mode": True,      # Guardrail: Fenster aus der Liste unten sieht Omni nie (Privatsphaere)
    "omni_auto_detect_obs": True,  # Stream-Modus automatisch an, wenn OBS laeuft
    "omni_stream_blocklist": [     # Teil des Fenstertitels, klein geschrieben
        "discord", "whatsapp", "signal", "telegram", "messenger", "threema", "slack", "teams", "skype",
        "outlook", "thunderbird", "mail", "1password", "bitwarden", "keepass", "lastpass", "passwort",
        "password", "banking", "paypal",
    ],
    "omni_lang": "auto",     # Sprache spontaner Omni-Kommentare; "auto" = wie die Oberflaeche
    "ocr_model": "v5",       # Texterkennung: "v5" (empfohlen, schneller) oder "v6" (voice/omni_ocr.py)
    "render_3d": True,       # Echtzeit-3D-Modell statt 2D-Sprites (faellt bei Fehlern auf 2D zurueck)
    "render_3d_texture": 0,  # Texturqualitaet: 0 = automatisch passend zur Groesse, sonst 2048/4096/8192
    "fps_limit": 30,         # Bilder pro Sekunde fuers Zeichnen (FPS_CHOICES; 0 = Bildschirmrate). Logik bleibt 30/s
    "vsync": True,           # 3D im Takt des Bildschirms zeichnen (kein Tearing/Ruckeln); aus = Timer
    "character": "finja",    # 3D-Figur (id aus einer Mod, siehe mods/README.md)
    "mods_disabled": [],     # Mod-ids, die aus sind (wirkt nach Neustart; die Core-Mod bleibt an)
    "stage_width": 800,      # Buehne (Fenster), in der Finja herumlaeuft
    "stage_height": 600,
    "monitor": "primary",    # gebunden an: "primary" = Hauptbildschirm (Vollbild), Name = fester Bildschirm,
                             # "" = frei verschiebbares Fenster
    "voice_output_enabled": False,  # Stimme (Sprachausgabe); aus = nur Sprechblasen (braucht QwenTTS)
    "voice_input_enabled": False,   # Zuhoeren (Mikrofon + Spracherkennung, braucht CrispASR)
    "win_x": None,          # gemerkte Fensterposition
    "win_y": None,
    "newyear_seen": 0,      # letztes Jahr, zu dem sie schon "Frohes neues Jahr" gewuenscht hat
}

TYPES = {
    "name": str, "scale": float, "opacity": float, "streamer_mode": bool,
    "always_on_top": bool, "click_through": bool, "needs_enabled": bool,
    "display_mood": str, "tick_seconds": int, "pickup_hold_ms": int,
    "throw_speed": int, "idle_chatter": bool, "dance_to_music": bool, "dance_to_any_sound": bool, "voice_volume": float,
    "bubble_seconds": float, "voice_vad_threshold": float, "brain_provider": str,
    "ollama_model": str, "lmstudio_model": str, "openrouter_model": str, "provider_models": dict,
    "persona_prompt": str, "ui_language": str, "debug_mode": bool, "analytics_opt_in": bool,
    "omni_enabled": bool, "omni_vision_enabled": bool, "omni_vlm_backend": str,
    "omni_stream_mode": bool, "omni_auto_detect_obs": bool, "omni_stream_blocklist": list,
    "omni_lang": str, "render_3d": bool, "render_3d_texture": int, "fps_limit": int, "vsync": bool, "ocr_model": str,
    "character": str, "mods_disabled": list,
    "stage_width": int, "stage_height": int, "monitor": str,
    "voice_output_enabled": bool, "voice_input_enabled": bool,
    "win_x": int, "win_y": int, "newyear_seen": int,
}


STAGE_LIMITS = {"stage_width": (400, 3840), "stage_height": (350, 2160)}
NAME_MAX = 24
FPS_CHOICES = (30, 60, 120, 144, 0)   # 0 = so viele, wie der Bildschirm zeigt


def _valid_value(key, value):
    expected = TYPES[key]
    if key in ("win_x", "win_y") and value is None:
        return True
    if expected is float:
        return (type(value) in (float, int) and abs(value) <= float_info.max
                and (key != "scale" or value > 0))
    if key == "name":
        return type(value) is str and 0 < len(value.strip()) <= NAME_MAX
    if key == "ocr_model":
        return value in ("v5", "v6")
    if key == "fps_limit":
        return type(value) is int and value in FPS_CHOICES
    if key == "render_3d_texture":
        return type(value) is int and (value == 0 or 256 <= value <= 8192)
    if key in STAGE_LIMITS:
        low, high = STAGE_LIMITS[key]
        return type(value) is int and low <= value <= high
    if expected is list:
        return isinstance(value, list) and all(isinstance(item, str) for item in value)
    if expected is dict:
        return isinstance(value, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in value.items())
    return type(value) is expected


def _migrate(data):
    """Aeltere Dateien: Modelle von Plugin-Providern standen als eigener "<provider>_model"-Schluessel."""
    data = dict(data)
    models = dict(data.get("provider_models") or {}) if isinstance(data.get("provider_models"), dict) else {}
    for key in [k for k in data if k.endswith("_model") and k not in DEFAULTS]:
        value = data.pop(key)
        if isinstance(value, str) and value:
            models.setdefault(key[:-len("_model")], value)
    if models:
        data["provider_models"] = models
    return data


class PetSettings:
    def __init__(self, data=None):
        self.data = deepcopy(DEFAULTS)
        self.dirty = False
        if data:
            data = _migrate(data)
            for k, v in data.items():
                if k in DEFAULTS:
                    if _valid_value(k, v):
                        self.data[k] = deepcopy(v)
                    else:
                        report_error(ConfigurationLoadError(
                            "Ungültiger Einstellungswert; der Standardwert wird verwendet.",
                            module="settings", setting=k,
                        ))

    def get(self, key):
        return self.data.get(key, DEFAULTS.get(key))

    def model_for(self, provider):
        """Gewaehltes Modell eines Providers ("" = Standard aus voice/.env)."""
        if f"{provider}_model" in DEFAULTS:
            return self.get(f"{provider}_model")
        return self.get("provider_models").get(provider, "")

    def set_model(self, provider, model):
        if f"{provider}_model" in DEFAULTS:
            self.set(f"{provider}_model", model)
        else:
            self.set("provider_models", {**self.get("provider_models"), provider: model})

    def set(self, key, value, save=True):
        if key not in self.data or self.data[key] != value:
            self.data[key] = deepcopy(value)
            self.dirty = True
        if save and self.dirty:
            self.save()

    def save(self, path=SETTINGS_FILE):
        try:
            write_json(path, self.data)
            self.dirty = False
            return True
        except (OSError, TypeError, ValueError, OverflowError) as e:
            report_error(ConfigurationSaveError(
                "Einstellungen konnten nicht gespeichert werden.",
                module="settings",
                cause=e,
                settings_file=path,
            ))
            return False

    @classmethod
    def load(cls, path=SETTINGS_FILE):
        if not os.path.exists(path):
            logger.debug("Keine Einstellungsdatei gefunden. Standardwerte geladen.")
            return cls()
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ConfigurationLoadError(
                    "Einstellungsdatei enthält kein JSON-Objekt.", module="settings",
                    settings_file=path,
                )
            s = cls(data)
            logger.debug("Einstellungen geladen.")
            return s
        except ConfigurationLoadError as e:
            report_error(e)
        except (OSError, TypeError, ValueError, OverflowError) as e:
            report_error(ConfigurationLoadError(
                "Einstellungen sind defekt; Defaults werden verwendet.",
                module="settings",
                cause=e,
                settings_file=path,
            ))
        return cls()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    s = PetSettings()
    logger.info("Standardwerte: %s", s.data)
    s.set("name", "Nori", save=False)
    s.set("scale", 0.5, save=False)
    tp = "finja_settings_TEST.json"
    s.save(tp)
    s2 = PetSettings.load(tp)
    logger.info("Geladen: Name %s, Größe %s", s2.get("name"), s2.get("scale"))
    assert s2.get("name") == "Nori" and s2.get("scale") == 0.5
    os.remove(tp)
    logger.info("OK")
