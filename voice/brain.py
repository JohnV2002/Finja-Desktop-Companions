"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  voice.brain
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Finjas "Gehirn" -- provider-agnostisch.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Finjas "Gehirn" -- provider-agnostisch.

Ollama (Standard), LM Studio (beide lokal) und OpenRouter (Cloud) sind alle OpenAI-kompatible
/chat/completions-Server, nur mit unterschiedlicher Base-URL/Auth/Modell -- eine gemeinsame Request-Funktion
statt drei Kopien. Niemand soll an einen Anbieter gebunden sein.

Persona: DEFAULT_PERSONA, oder der eigene Text aus den Einstellungen (configure(persona=...)).

Zusaetzliche Provider kommen als Plugin (ProviderPlugin, register_provider). Liegt neben der App ein Paket
`private/` (steht in .gitignore und kommt nie in ein Release), wird es beim Import geladen und darf eigene
Provider anmelden. Ohne den Ordner laeuft alles genauso, nur ohne diese Provider.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from dataclasses import dataclass, field
import importlib
import json
import logging
import os
import sys

import requests

from exceptions import ModelManagementError, ModelResponseError, report_error
import secrets_store
from voice.env_loader import load_dotenv

load_dotenv()

DEFAULT_PROVIDER = "ollama"
REQUEST_TIMEOUT_S = 30
PLUGIN_PACKAGE = "private"

PROVIDERS = {
    "ollama": {
        "url": "http://localhost:11434/v1/chat/completions",
        "api_key_env": None,
        "model_env": "OLLAMA_MODEL",
        "model_default": "llama3.1",
        "extra_payload": {},
    },
    "lmstudio": {
        "url": "http://127.0.0.1:1234/v1/chat/completions",
        "api_key_env": None,
        "model_env": "LMSTUDIO_MODEL",
        "model_default": "liquid/lfm2.5-1.2b",
        "extra_payload": {},
    },
    "openrouter": {
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "api_key_env": "OPENROUTER_API_KEY",
        "model_env": "CHAT_MODEL",
        "model_default": "google/gemini-3.5-flash",
        # Reasoning-Modelle (gemini-flash) verballern sonst Token fuers "Denken"
        # und die sichtbare Antwort kommt leer/abgeschnitten zurueck.
        "extra_payload": {"reasoning": {"effort": "low"}},
    },
}

# Endpunkte zum Auflisten der verfuegbaren Modelle (fuers Settings-UI).
_MODEL_LIST_ENDPOINTS = {
    "ollama": ("http://localhost:11434/api/tags", "models", "name"),
    "lmstudio": ("http://127.0.0.1:1234/v1/models", "data", "id"),
    # Oeffentliche Liste, kein API-Key noetig. Nur als Auswahlhilfe -- eintippen geht immer.
    "openrouter": ("https://openrouter.ai/api/v1/models", "data", "id"),
}
# Provider, deren Modell man in den Einstellungen live wechseln kann (Plugins koennen sich dazu melden).
SWITCHABLE_MODEL_PROVIDERS = ["ollama", "lmstudio", "openrouter"]
LOCAL_MODEL_PROVIDERS = ("ollama", "lmstudio")

# Bewusst minimal: nur was das Modell zum Funktionieren braucht, keine eigene Persoenlichkeit
# (die kommt spaeter per Update; eigener Text geht ueber die Einstellungen).
DEFAULT_PERSONA = (
    "Du bist {name}, das kleine Fuchsmädchen-Maskottchen einer Desktop-App, und sprichst gerade mit "
    "dem Nutzer. Antworte freundlich und kurz, 1-3 Sätze, ohne Aufzählungen und ohne Markdown "
    "(die Antwort wird eventuell vorgelesen). Antworte in der Sprache aus dem [Sprache]-Hinweis. "
    "Du bekommst deinen Zustand (Hunger, Durst, Laune, Gesundheit, Level) mitgeliefert: reagiere "
    "passend darauf, nenne aber keine Zahlen."
)
# Rueckwaerts-kompatibler Name (aeltere Aufrufer/Tests).
PERSONA = DEFAULT_PERSONA
USER_LABEL = "Der Nutzer"
MAX_PERSONA_CHARS = 8000

_LANG_NAMES = {"de": "Deutsch", "en": "Englisch"}
_persona_override = ""
_pet_name = "Finja"
logger = logging.getLogger(__name__)


@dataclass
class Turn:
    """Eine Anfrage an das Gehirn. state: Ablage fuer Plugins (z. B. eine Stimmung von before() bis after())."""
    user_text: str
    stats: dict | None = None
    lang: str = "de"
    screen_context: str | None = None
    avoid: str | None = None
    nudge: str | None = None
    stream_mode: bool = False
    state: dict = field(default_factory=dict)


class ProviderPlugin:
    """Basis fuer Provider aus Plugins. Alles ist optional.

    endpoint: dict wie ein PROVIDERS-Eintrag -> normaler OpenAI-kompatibler Request; None -> chat() wird gerufen.
    model_list: (url, list_key, id_key) fuer die Modell-Liste im Einstellungsfenster.
    persona / user_label: eigener System-Prompt und Name fuer den Nutzer im Prompt.
    """
    label = ""
    endpoint = None
    model_list = None
    persona = None
    user_label = None

    def chat(self, turn):
        """Eigenes Backend (wenn endpoint None ist): kompletter Antworttext."""
        raise ModelResponseError("Dieser Provider hat kein eigenes Backend.", module="brain.plugin")

    def before(self, turn):
        """Text zurueckgeben, um ohne Modell-Anfrage zu antworten; sonst None."""
        return None

    def extra_context(self, turn):
        """Zusaetzlicher Text fuer die Nutzer-Nachricht."""
        return ""

    def after(self, turn, content):
        """Wird mit der fertigen Antwort gerufen."""

    def settings_widget(self, parent):
        """Eigene Bedienelemente im Einstellungsfenster (z. B. Login), sonst None."""
        return None


PLUGINS = {}


def register_provider(provider_id, plugin):
    """Provider aus einem Plugin anmelden (taucht dann in der Provider-Auswahl auf)."""
    PLUGINS[provider_id] = plugin
    if plugin.endpoint is not None:
        PROVIDERS[provider_id] = plugin.endpoint
        if provider_id not in SWITCHABLE_MODEL_PROVIDERS:
            SWITCHABLE_MODEL_PROVIDERS.append(provider_id)
    if plugin.model_list is not None:
        _MODEL_LIST_ENDPOINTS[provider_id] = plugin.model_list


def provider_ids():
    """Alle waehlbaren Provider: die eingebauten, dann die aus Plugins."""
    return list(dict.fromkeys([*PROVIDERS, *PLUGINS]))


def configure(persona=None, name=None):
    """Eigene Persona ("" = DEFAULT_PERSONA) und Name des Pets aus den Einstellungen. Gilt ab der naechsten Antwort."""
    global _persona_override, _pet_name
    if persona is not None:
        _persona_override = persona.strip()[:MAX_PERSONA_CHARS]
    if name is not None:
        _pet_name = name.strip() or "Finja"


def default_persona():
    """Eingebaute Persona mit eingesetztem Namen."""
    return DEFAULT_PERSONA.replace("{name}", _pet_name)


def current_persona():
    """Persona fuer die naechste Antwort; {name} wird auch in einem eigenen Text ersetzt."""
    return (_persona_override or DEFAULT_PERSONA).replace("{name}", _pet_name)


# Preise aus der Modell-Liste (OpenRouter liefert USD pro Token) -> {(provider, model): (ein, aus)} in USD je 1 Mio.
MODEL_PRICES = {}
# Grobe Groesse einer typischen Antwort (System-Prompt + Kontext rein, 1-3 Saetze raus) fuer die Kostenschaetzung.
TYPICAL_TOKENS_IN = 700
TYPICAL_TOKENS_OUT = 120


def _price_per_million(value):
    try:
        return max(0.0, float(value)) * 1_000_000
    except (TypeError, ValueError):
        return None


def list_models(provider, timeout=5):
    """Fragt die verfügbaren Modelle eines Providers ab (lokal oder die OpenRouter-Liste), sortiert.

    Nebenbei landen mitgelieferte Preise in MODEL_PRICES (siehe model_price)."""
    endpoint = _MODEL_LIST_ENDPOINTS.get(provider)
    if endpoint is None:
        return []
    url, list_key, id_key = endpoint
    try:
        r = requests.get(url, timeout=timeout)
        r.raise_for_status()
        entries = [m for m in r.json().get(list_key, []) if id_key in m]
    except (requests.exceptions.RequestException, ValueError) as cause:
        raise ModelManagementError("Modellliste konnte nicht geladen werden.",
                                   provider=provider, cause=cause) from cause
    for entry in entries:
        pricing = entry.get("pricing") or {}
        price_in = _price_per_million(pricing.get("prompt"))
        price_out = _price_per_million(pricing.get("completion"))
        if price_in is not None and price_out is not None:
            MODEL_PRICES[(provider, entry[id_key])] = (price_in, price_out)
    return sorted(m[id_key] for m in entries)


def model_price(provider, model):
    """(USD je 1 Mio. Eingabe-Token, USD je 1 Mio. Ausgabe-Token); lokal (0, 0); unbekannt None."""
    if provider in LOCAL_MODEL_PROVIDERS:
        return 0.0, 0.0
    return MODEL_PRICES.get((provider, model))


def reply_cost(price):
    """Geschaetzte USD fuer eine typische Antwort, aus model_price()."""
    if price is None:
        return None
    return (price[0] * TYPICAL_TOKENS_IN + price[1] * TYPICAL_TOKENS_OUT) / 1_000_000


def api_key_name(provider):
    """Name des Schluessels, den der Provider braucht (z. B. OPENROUTER_API_KEY), sonst None."""
    cfg = PROVIDERS.get(provider)
    return cfg.get("api_key_env") if cfg else None


def default_model(provider):
    cfg = PROVIDERS.get(provider)
    if cfg is None:
        return ""
    return os.environ.get(cfg["model_env"], cfg["model_default"]) if cfg.get("model_env") else cfg["model_default"]


def switch_model(provider, model_name, timeout=90):
    """Entlädt andere lokale Modelle und lädt das ausgewählte Modell."""
    try:
        if provider == "lmstudio":
            _switch_lmstudio_model(model_name, timeout)
        elif provider == "ollama":
            _switch_ollama_model(model_name, timeout)
    except requests.exceptions.RequestException as cause:
        raise ModelManagementError("Modell konnte nicht geladen werden.",
                                   provider=provider, cause=cause) from cause


def _switch_lmstudio_model(model_name, timeout):
    base = "http://127.0.0.1:1234"
    r = requests.get(f"{base}/api/v1/models", timeout=10)
    r.raise_for_status()
    for m in r.json().get("models", []):
        for inst in m.get("loaded_instances", []):
            inst_id = inst.get("id")
            if inst_id and inst_id != model_name:
                requests.post(f"{base}/api/v1/models/unload", json={"instance_id": inst_id}, timeout=15)
    requests.post(f"{base}/api/v1/models/load", json={"model": model_name}, timeout=timeout).raise_for_status()


def _switch_ollama_model(model_name, timeout):
    # Ollama-natives API (nicht der OpenAI-kompatible Pfad): /api/ps listet
    # laufende Modelle, keep_alive=0 entlaedt, leerer prompt laedt nur.
    base = "http://localhost:11434"
    r = requests.get(f"{base}/api/ps", timeout=10)
    r.raise_for_status()
    for m in r.json().get("models", []):
        name = m.get("name") or m.get("model")
        if name and name != model_name:
            requests.post(f"{base}/api/generate", json={"model": name, "keep_alive": 0}, timeout=15)
    requests.post(f"{base}/api/generate", json={"model": model_name, "prompt": ""}, timeout=timeout).raise_for_status()


def lang_name(lang):
    return _LANG_NAMES.get(lang, "Deutsch")


def stats_line(stats):
    if not stats:
        return ""
    labels = (("food", "Hunger-Sattheit {:.0f}%"), ("drink", "Durst-Sattheit {:.0f}%"),
              ("feeling", "Laune {:.0f}%"), ("health", "Gesundheit {:.0f}%"), ("level", "Level {}"))
    parts = [label.format(stats[key]) for key, label in labels if stats.get(key) is not None]
    return "\n[Dein aktueller Zustand]: " + ", ".join(parts) if parts else ""


def _history_block(history, user_label):
    if not history:
        return ""
    lines = [f"{user_label if role == 'user' else 'Du'}: {text}" for role, text in history[-6:]]
    return "\n[Bisheriges Gespraech]\n" + "\n".join(lines)


def screen_context_block(screen_context, avoid):
    """Bildschirm-Kontext fuer Omnis spontane Kommentare. Leer ohne screen_context (Voice-Chat bleibt unberuehrt)."""
    if not screen_context:
        return ""
    block = f"\n[Was gerade auf dem Bildschirm passiert ist]\n{screen_context}"
    if avoid:
        # Absichtlich OHNE den vorherigen Kommentar im Wortlaut zu zitieren -- das Zitat selbst wirkt als
        # Anker ("denk nicht an den Elefanten"), und das Modell driftet zurueck zum selben Thema.
        block += ("\n\n[Du hast gerade schon was zum Bildschirm gesagt -- schau "
                  "diesmal nach einem ANDEREN Detail, nicht nach einer neuen "
                  "Formulierung fuer denselben Gedanken.]")
    return block


def comment_instruction(turn):
    """Anweisung fuer einen spontanen Bildschirm-Kommentar (nur wenn kein Nutzertext da ist)."""
    if not turn.screen_context or turn.user_text:
        return ""
    instruction = ("\n\n[Sag spontan EINEN kurzen Gedanken dazu -- als wuerdest du "
                   "mitschauen. Greif EIN konkretes Detail auf, das WOERTLICH oben im "
                   "Kontext-Text steht -- keine allgemeine Zusammenfassung, aber auch "
                   "KEINE erfundenen Zahlen/Prozente/Farben/Labels, die dort nicht stehen. "
                   "Ist der Kontext duenn, bleib lieber vage als praezise-aber-falsch.]")
    return instruction + (f" {turn.nudge}" if turn.nudge else "")


def _prepare_request(turn, history, provider, model, plugin):
    """Baut cfg/model/payload/headers fuer einen Chat-Request -- geteilt zwischen ask() und ask_stream()."""
    cfg = PROVIDERS.get(provider)
    if cfg is None:
        raise ModelResponseError(f"Unbekannter Provider '{provider}'. Verfuegbar: {', '.join(provider_ids())}",
                                 provider=provider)

    api_key = secrets_store.get(cfg["api_key_env"]) if cfg["api_key_env"] else None
    if cfg["api_key_env"] and not api_key:
        raise ModelResponseError(f"Kein API-Schluessel fuer '{provider}' -- in den Einstellungen unter Brain "
                                 "eintragen.", provider=provider, status=STATUS_NO_KEY)

    model = model or default_model(provider)
    user_label = (plugin and plugin.user_label) or USER_LABEL
    user_msg = f"[Sprache]: {lang_name(turn.lang)}"
    if turn.user_text:
        user_msg += f"\n[{user_label} sagt gerade]: {turn.user_text}"
    user_msg += stats_line(turn.stats)
    if plugin:
        user_msg += plugin.extra_context(turn)
    user_msg += _history_block(history, user_label)
    user_msg += screen_context_block(turn.screen_context, turn.avoid)
    user_msg += comment_instruction(turn)

    persona = (plugin and plugin.persona) or current_persona()
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": persona},
            {"role": "user", "content": user_msg},
        ],
        "temperature": 0.8,
        "max_tokens": 1024,
        **cfg["extra_payload"],
    }
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return cfg, model, payload, headers


# Ergebnis-Arten von check_model() und in ModelResponseError.context["status"] (Texte: ui.json "model_status.*").
STATUS_OK = "ok"
STATUS_NO_KEY = "no_key"
STATUS_BAD_KEY = "bad_key"
STATUS_NO_CREDIT = "no_credit"
STATUS_NOT_FOUND = "not_found"
STATUS_RATE_LIMIT = "rate_limit"
STATUS_UNREACHABLE = "unreachable"
STATUS_TIMEOUT = "timeout"
STATUS_NO_TEST = "no_test"
STATUS_FAILED = "failed"
_HTTP_STATUS = {401: STATUS_BAD_KEY, 403: STATUS_BAD_KEY, 402: STATUS_NO_CREDIT, 404: STATUS_NOT_FOUND,
                429: STATUS_RATE_LIMIT}
_STATUS_TEXT = {
    STATUS_BAD_KEY: "API-Schluessel ungueltig oder abgelaufen",
    STATUS_NO_CREDIT: "kein Guthaben mehr beim Anbieter",
    STATUS_NOT_FOUND: "Modell '{model}' gibt es dort nicht (oder gerade keinen Anbieter dafuer)",
    STATUS_RATE_LIMIT: "zu viele Anfragen -- kurz warten",
}


def _status_of(cause):
    if isinstance(cause, requests.exceptions.ConnectionError):
        return STATUS_UNREACHABLE
    if isinstance(cause, requests.exceptions.Timeout):
        return STATUS_TIMEOUT
    code = getattr(getattr(cause, "response", None), "status_code", None)
    return _HTTP_STATUS.get(code, STATUS_FAILED)


def _server_message(cause):
    """Kurze Fehlermeldung des Anbieters (OpenAI-Format {"error": {"message": ...}}), sonst ""."""
    response = getattr(cause, "response", None)
    if response is None:
        return ""
    try:
        error = response.json().get("error")
    except ValueError:
        return ""
    message = error.get("message") if isinstance(error, dict) else error
    return str(message or "")[:160]


def _request_error(provider, model, cfg, cause):
    status = _status_of(cause)
    if status == STATUS_UNREACHABLE:
        text = f"Provider '{provider}' nicht erreichbar ({cfg['url']}) -- laeuft der Dienst?"
    elif status == STATUS_TIMEOUT:
        text = (f"Provider '{provider}' antwortet nicht innerhalb von {REQUEST_TIMEOUT_S}s -- Modell '{model}' "
                "laedt eventuell noch oder ist nicht vorhanden. Nochmal versuchen oder das Modell "
                f"in {provider} laden.")
    elif status in _STATUS_TEXT:
        text = f"Provider '{provider}': {_STATUS_TEXT[status].format(model=model)}."
    else:
        text = f"Provider '{provider}' Fehler bei Modell '{model}'."
    detail = _server_message(cause)
    if detail:
        text += f" ({detail})"
    return ModelResponseError(text, provider=provider, model=model, status=status, cause=cause)


@dataclass
class ModelCheck:
    """Ergebnis von check_model(). price: (ein, aus) USD je 1 Mio. Token oder None."""
    status: str
    detail: str = ""
    price: tuple | None = None

    @property
    def ok(self):
        return self.status == STATUS_OK


def _model_listed(model, names):
    return model in names or f"{model}:latest" in names


def check_model(provider, model=None, timeout=20):
    """Prueft, ob ein Modell wirklich antwortet: Schluessel da -> in der Modell-Liste -> Mini-Anfrage (16 Token).

    Blockiert (Netz) -- aus einem Hintergrund-Thread aufrufen. Wirft nicht; das Ergebnis steht in ModelCheck."""
    plugin = PLUGINS.get(provider)
    cfg = PROVIDERS.get(provider)
    if cfg is None or (plugin is not None and plugin.endpoint is None):
        return ModelCheck(STATUS_NO_TEST)
    model = model or default_model(provider)
    key_name = cfg.get("api_key_env")
    api_key = secrets_store.get(key_name) if key_name else None
    if key_name and not api_key:
        return ModelCheck(STATUS_NO_KEY)
    if provider in _MODEL_LIST_ENDPOINTS:
        try:
            names = list_models(provider, timeout=timeout)
        except ModelManagementError as error:
            return ModelCheck(_status_of(error.cause))
        if names and not _model_listed(model, names):
            return ModelCheck(STATUS_NOT_FOUND)
    price = model_price(provider, model)
    payload = {"model": model, "messages": [{"role": "user", "content": "Hi"}], "max_tokens": 16,
               **cfg["extra_payload"]}
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    try:
        r = requests.post(cfg["url"], json=payload, headers=headers, timeout=timeout)
        if r.status_code == 400 and "reasoning" in payload:
            payload.pop("reasoning", None)
            r = requests.post(cfg["url"], json=payload, headers=headers, timeout=timeout)
        r.raise_for_status()
    except requests.exceptions.RequestException as cause:
        return ModelCheck(_status_of(cause), _server_message(cause), price)
    return ModelCheck(STATUS_OK, price=price)


# Persona-Instruktion fuer spontane Bildschirm-Kommentare verlangt "1-3 kurze Saetze" -- alles weit
# darueber ist praktisch nie ein echter Kommentar, sondern eine durchgesickerte Denk-Kette (beobachtet: 3500+
# Zeichen). Laengster echter Kommentar bisher ~200 Zeichen, also klarer Abstand.
_MAX_COMMENT_CHARS = 400


def ask(user_text, stats=None, history=None, lang="de", provider=DEFAULT_PROVIDER, model=None,
        screen_context=None, avoid=None, nudge=None, stream_mode=False):
    """Kompletter Antworttext auf einmal (blockierend). Fuer live befuellte Sprechblasen siehe ask_stream().

    model=None -> Default aus .env/PROVIDERS. user_text="" + screen_context -> Omnis spontaner
    Bildschirm-Kommentar; nudge haengt eine situative Anweisung an. stream_mode reicht an Plugins weiter
    (z. B. andere Stimmung, waehrend gestreamt wird)."""
    turn = Turn(user_text, stats, lang, screen_context, avoid, nudge, stream_mode)
    plugin = PLUGINS.get(provider)
    if plugin is not None:
        early = plugin.before(turn)
        if early is not None:
            return early
        if plugin.endpoint is None:
            content = plugin.chat(turn)
            plugin.after(turn, content)
            return content

    cfg, model, payload, headers = _prepare_request(turn, history, provider, model, plugin)
    try:
        r = requests.post(cfg["url"], json=payload, headers=headers, timeout=REQUEST_TIMEOUT_S)
        if r.status_code == 400 and "reasoning" in payload:
            payload.pop("reasoning", None)
            r = requests.post(cfg["url"], json=payload, headers=headers, timeout=REQUEST_TIMEOUT_S)
        r.raise_for_status()
    except requests.exceptions.RequestException as cause:
        raise _request_error(provider, model, cfg, cause) from cause

    msg = r.json()["choices"][0]["message"]
    content = (msg.get("content") or "").strip()
    if not content:
        # NICHT auf msg["reasoning"] zurueckfallen -- das ist die rohe Denk-Kette, kein fertiger Satz.
        content = "..."
    elif screen_context and not user_text and len(content) > _MAX_COMMENT_CHARS:
        # Zweite Verteidigungslinie: manchmal landet die Denk-Kette direkt im content-Feld.
        content = "..."
    if plugin is not None:
        plugin.after(turn, content)
    return content


def ask_stream(user_text, stats=None, history=None, lang="de", provider=DEFAULT_PROVIDER, model=None,
               screen_context=None, avoid=None, nudge=None, stream_mode=False):
    """Wie ask(), aber als Generator von Text-Schnipseln (OpenAI-kompatibles SSE) -- fuers Live-Fuellen der
    Sprechblase und Satz-fuer-Satz-TTS. Plugins mit eigenem Backend und before()-Antworten liefern EINEN Chunk.

    Fehler kommen erst beim naechsten next() (Generator-Semantik): Aufrufer wickeln die Iteration in try."""
    turn = Turn(user_text, stats, lang, screen_context, avoid, nudge, stream_mode)
    plugin = PLUGINS.get(provider)
    if plugin is not None:
        early = plugin.before(turn)
        if early is not None:
            yield early
            return
        if plugin.endpoint is None:
            content = plugin.chat(turn)
            plugin.after(turn, content)
            yield content
            return

    cfg, model, payload, headers = _prepare_request(turn, history, provider, model, plugin)
    payload["stream"] = True

    full_parts = []
    r = None
    try:
        r = requests.post(cfg["url"], json=payload, headers=headers, timeout=REQUEST_TIMEOUT_S, stream=True)
        if r.status_code == 400 and "reasoning" in payload:
            r.close()
            payload.pop("reasoning", None)
            r = requests.post(cfg["url"], json=payload, headers=headers, timeout=REQUEST_TIMEOUT_S, stream=True)
        r.raise_for_status()
        # SSE-Antworten deklarieren oft keinen Charset im Content-Type-Header,
        # requests faellt dann auf ISO-8859-1 zurueck (HTTP/1.1-Default fuer
        # text/*) -- zerhackt jedes Mehrbyte-UTF8-Zeichen (Umlaute, Emojis) zu
        # Mojibake ("kÃ¶nnte" statt "könnte"). Explizit erzwingen.
        r.encoding = "utf-8"
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            data = line[len("data:"):].strip()
            if data == "[DONE]":
                break
            try:
                chunk = json.loads(data)
            except json.JSONDecodeError:
                continue  # Keep-alive-/Kommentarzeilen sind kein JSON
            choices = chunk.get("choices") or [{}]
            piece = (choices[0].get("delta") or {}).get("content") or ""
            if piece:
                full_parts.append(piece)
                yield piece
    except requests.exceptions.RequestException as cause:
        raise _request_error(provider, model, cfg, cause) from cause
    finally:
        if r is not None:
            r.close()

    content = "".join(full_parts).strip()
    if content and plugin is not None:
        plugin.after(turn, content)


def _load_plugins():
    """private/ (falls vorhanden) laden; es meldet seine Provider mit register(brain) an."""
    try:
        package = importlib.import_module(PLUGIN_PACKAGE)
        register = getattr(package, "register", None)
        if callable(register):
            register(sys.modules[__name__])
    except ModuleNotFoundError as cause:
        if cause.name == PLUGIN_PACKAGE:
            return  # oeffentliche Version: kein privater Teil, alles normal
        report_error(ModelResponseError("Privates Plugin braucht ein fehlendes Modul.", module="brain.plugin",
                                        cause=cause), level=logging.WARNING)
    except ImportError as cause:
        report_error(ModelResponseError("Privates Plugin konnte nicht geladen werden.", module="brain.plugin",
                                        cause=cause), level=logging.WARNING)


_load_plugins()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    provider = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PROVIDER
    demo_stats = {"food": 22.0, "drink": 58.0, "feeling": 71.0, "health": 90.0, "level": 4}
    question = "Hey Finja, wie geht's dir?"
    logger.info("Provider %s", provider)
    logger.info("Frage „%s“", question)
    try:
        logger.info("Finja: %s", ask(question, stats=demo_stats, provider=provider))
    except ModelResponseError as error:
        report_error(error)
