"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  voice.tts_client
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Client fuer unseren lokalen qwentts.cpp tts-server (Finja-Stimme, Q4_K_M).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Client fuer unseren lokalen qwentts.cpp tts-server (Finja-Stimme, Q4_K_M).

Startet den Server bei Bedarf selbst (Subprocess), registriert die beiden
geklonten Stimmen (finja_de / finja_en) und spielt Text ueber sounddevice ab
(kein Qt-Event-Loop noetig -> funktioniert standalone genauso wie eingebettet
in vpet_app.py). Nicht winsound: SND_MEMORY laesst sich unter Windows nicht
mit SND_ASYNC kombinieren (RuntimeError), sounddevice kann das sauber async.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import base64
import io
import logging
import os
import re
import subprocess
import threading
import time
import unicodedata
import wave

import numpy as np
import requests
import sounddevice as sd
import soundfile as sf

from exceptions import DependencyUnavailableError, VoiceOutputError, report_error
from voice import lipsync

logger = logging.getLogger("voice.tts")

# Text-Emoticons (:D, :3, XD, ;), <3, ...) -- Chat-Konventionen, die kein TTS
# sinnvoll aussprechen soll. Deckt gaengige westliche Emoticons + XD/OwO-Stil ab.
# Digit-Lookaround um ":3"/":D" im Colon-Fall, damit sowas wie "14:30 Uhr"
# nicht als Emoticon missverstanden und kaputtgestrippt wird.
DEFAULT_OUTPUT_LATENCY_S = 0.08   # falls die Soundkarte keine Latenz meldet

_EMOTICON_RE = re.compile(
    r"(?<!\d)[:;=8][\-o\*']?[)\]dDpP3oO(\[/\\|](?!\d)|<3|\bx[dD]\b|\bowo\b|\buwu\b",
    re.IGNORECASE,
)

# Roleplay-Aktionstext (*blinzelt schlaftrunken*, *knurrt leise*, ...) -- vor
# allem groessere Modelle schreiben das oft. Liest sich in der
# Sprechblase charmant, aber TTS soll das nicht vorlesen.
_ACTION_RE = re.compile(r"\*[^*]*\*")

# Echte Unicode-Emojis/Symbole -- Qwen-TTS versucht die zu VOKALISIEREN
# ("OH OH OH", Schmatzgeraeusche, endloses Gebrabbel) und generiert dabei
# ellenlangen Garbage-Audio (erklaert auch die "TTS haengt/ist langsam"-
# Symptome). Muessen RAUS vor der Synthese. In der Sprechblase bleiben sie --
# Finjas Persona nutzt sie bewusst ("Use emojis naturally: 🐾💙✨😊"), nur
# vorgelesen werden sie nicht.
#
# Statt einzelne Emoji-Bloecke aufzuzaehlen (Whack-a-Mole, verpasst immer
# welche wie ‼️ ▶️ ℹ️ ↔️ 🅰️) gehen wir ueber die Unicode-KATEGORIE: alles
# ab U+2000, das ein Symbol (So/Sk), Enclosing-Mark (Me) oder Format-Zeichen
# (Cf: ZWJ/ZWSP...) ist, plus die Variation-Selectors -- fliegt raus. Normaler
# Text, Zahlen, Standard-Interpunktion, Waehrung, Umlaute bleiben unberuehrt.
def _strip_symbols(text):
    chars = text
    out = []
    i, n = 0, len(chars)
    while i < n:
        ch = chars[i]
        cp = ord(ch)
        nxt = chars[i + 1] if i + 1 < n else ""
        # Emoji-Presentation-Sequenz: irgendein Zeichen + U+FE0F macht daraus
        # ein Emoji (‼️ ⁉️ ℹ️ ↔️ ▶️ ...) -- Basiszeichen UND Selector weg. Das
        # faengt die Faelle, die ueber die Kategorie allein durchrutschen (die
        # Basiszeichen sind teils Punctuation/Math, nicht Symbol).
        if nxt == "️":
            i += 2
            continue
        if cp < 0x2000:                       # ASCII/Latin: immer behalten
            out.append(ch)
        elif 0xFE00 <= cp <= 0xFE0F:          # uebrig gebliebener Variation-Selector
            pass
        elif unicodedata.category(ch) in ("So", "Sk", "Sm", "Me", "Cf"):
            pass                               # Symbol/Math/Enclosing/Format -> weg
        else:
            out.append(ch)
        i += 1
    return "".join(out)


# Lach-Bridge: Empirisch (getestet 2026-07-17) triggert NUR eine fuehrende
# Lach-Lautmalerei ("Hahaha!" am Satzanfang) die echte Lach-Prosodie von
# Qwen3-TTS -- inhalts- UND sprachunabhaengig. Mittendrin/am Ende wird sie nur
# vorgelesen. Deshalb: schreibt Finja ihren Lacher als *lacht*/*giggles* oder
# fuehrendes Lach-Emoji (😂🤣😹😆), wandeln wir das FUER DIE TTS in ein
# fuehrendes "Hahaha! " um. Die Sprechblase behaelt das Original (clean_for_speech
# laeuft nur im TTS-Pfad). Schon geschriebene Lautmalerei ("Hahaha", "hehe")
# wird NICHT angefasst -- Finjas eigene Formulierung bleibt.
_LEADING_ONOMATOPOEIA_RE = re.compile(r"^\s*(?:ha|he|hi)(?:ha|he|hi|h)+", re.IGNORECASE)
_LEADING_LAUGH_MARKER_RE = re.compile(
    r"^\s*(?:\*\s*(?:lach\w*|kicher\w*|giggl\w*|laugh\w*|chuckl\w*)\s*\*|[\U0001F602\U0001F923\U0001F639\U0001F606]+)[\s,!.…-]*",
    re.IGNORECASE,
)


def _bridge_leading_laugh(text):
    if _LEADING_ONOMATOPOEIA_RE.match(text):
        return text  # 'Hahaha!'/'hehe' schon da -> unveraendert, greift eh
    m = _LEADING_LAUGH_MARKER_RE.match(text)
    if m:
        return "Hahaha! " + text[m.end():]
    return text


def clean_for_speech(text):
    """Wandelt fuehrende Lach-Signale in gesprochenes "Hahaha!" um (Lach-Trigger)
    und entfernt danach Roleplay-Aktionstext/Emojis/Emoticons/Chat-Deko."""
    text = _bridge_leading_laugh(text)
    cleaned = _ACTION_RE.sub("", text)
    cleaned = _strip_symbols(cleaned)
    cleaned = _EMOTICON_RE.sub("", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned

import app_paths
from voice.env_loader import load_dotenv, local_path

load_dotenv()

TTS_SERVER_URL = os.environ.get("TTS_SERVER_URL", "http://127.0.0.1:8089")

TALKER_FILE = "qwen-talker-1.7b-base-Q4_K_M.gguf"
CODEC_FILE = "qwen-tokenizer-12hz-Q4_K_M.gguf"
# Mitgeliefert (fertige exe): runtime/tts/tts-server.exe, runtime/tts/ref/... neben der exe, die Modelle in
# <Modell-Ordner>/tts (Standard models/ neben der exe, im Setup waehlbar, siehe app_paths.models_dir).
BUNDLED_DIR = app_paths.runtime_path("runtime", "tts")
BUNDLED_MODEL_DIR = app_paths.models_path("tts")
# Die exe sucht nie in Entwickler-Ordnern: ohne Stimmen-Komponente fehlen die Dateien -> Sprechblasen.
_BUNDLED = (not os.environ.get("QWENTTS_ROOT")
            and (app_paths.FROZEN or os.path.isfile(os.path.join(BUNDLED_DIR, "tts-server.exe"))))

if _BUNDLED:
    _TTS_SERVER_EXE = os.path.join(BUNDLED_DIR, "tts-server.exe")
    _MODEL_DIR = BUNDLED_MODEL_DIR
    _REF_DIR = os.path.join(BUNDLED_DIR, "ref")
    _REF_PREFIX = "voice_ref"
else:
    # Pfade werden pro PC aufgeloest (anderer Benutzername / anderes Laufwerk), siehe local_path.
    _QWENTTS_ROOT = local_path(os.environ.get(
        "QWENTTS_ROOT",
        os.path.join("~", "FinjaRuntime"),
    ))
    _TTS_SERVER_EXE = os.path.join(_QWENTTS_ROOT, "qwentts.cpp", "build", "Release", "tts-server.exe")
    _MODEL_DIR = local_path(os.environ.get(
        "QWENTTS_MODEL_DIR",
        os.path.join("lm studio", "Serveurperso", "Qwen3-TTS-GGUF"),
    ))
    _REF_DIR = os.path.join(_QWENTTS_ROOT, "ref")
    _REF_PREFIX = "finja_ref"
_TALKER = os.path.join(_MODEL_DIR, TALKER_FILE)
_CODEC = os.path.join(_MODEL_DIR, CODEC_FILE)
_PRECOMPUTED_DIR = os.path.join(_REF_DIR, "precomputed")

_VOICES = {
    "de": "finja_de",
    "en": "finja_en",
}

_server_proc = None
_voices_registered = False
# Fehlt der Server (nicht installiert oder startet nicht), bleibt es fuer UNAVAILABLE_RETRY_S bei Sprechblasen:
# nicht bei jedem Satz neu starten, warten (bis zu 90 s) und einen Fehler melden.
UNAVAILABLE_RETRY_S = 120.0
_unavailable_until = 0.0
_unavailable_reported = None
_ready_lock = threading.Lock()      # Chatter und Antwort sprechen aus verschiedenen Threads: nur ein Startversuch


def _health_check(timeout=1.5):
    try:
        r = requests.get(f"{TTS_SERVER_URL}/v1/voices", timeout=timeout)
        return r.status_code < 500
    except requests.exceptions.RequestException:
        return False


def _launch_server():
    global _server_proc
    voice_files = [os.path.join(_REF_DIR, f"{_REF_PREFIX}_{lang}.txt") for lang in _VOICES]
    voice_files += [os.path.join(_PRECOMPUTED_DIR, f"{_REF_PREFIX}_{lang}.{ext}") for lang in _VOICES
                    for ext in ("spk", "rvq")]
    for label, path in (("tts-server.exe", _TTS_SERVER_EXE), ("TTS-Modell", _TALKER),
                        *(("Stimm-Vorlage", f) for f in voice_files)):
        if not os.path.exists(path):
            raise DependencyUnavailableError(
                f"{label} nicht gefunden (mitgeliefert unter runtime/tts bzw. QWENTTS_ROOT in voice/.env).",
                module="voice.tts", missing=os.path.basename(path))
    port = TTS_SERVER_URL.rsplit(":", 1)[-1]
    logger.info("Starte tts-server auf Port %s ...", port)
    _server_proc = subprocess.Popen(
        [
            _TTS_SERVER_EXE,
            "--model", _TALKER,
            "--codec", _CODEC,
            "--port", port,
        ],
        cwd=os.path.dirname(_TTS_SERVER_EXE),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=NO_CONSOLE_WINDOW,   # Konsolen-Programm: ohne das oeffnet Windows ein schwarzes Fenster
    )


def _register_voice(name, ref_text_path, spk_path, rvq_path):
    with open(ref_text_path, encoding="utf-8") as f:
        ref_text = f.read().strip()
    with open(spk_path, "rb") as f:
        spk_b64 = base64.b64encode(f.read()).decode()
    with open(rvq_path, "rb") as f:
        rvq_b64 = base64.b64encode(f.read()).decode()
    payload = {"name": name, "ref_text": ref_text, "spk_b64": spk_b64, "rvq_b64": rvq_b64}
    r = requests.post(f"{TTS_SERVER_URL}/v1/voices", json=payload, timeout=10)
    if r.status_code != 200:
        report_error(VoiceOutputError(f"Stimme '{name}' nicht registriert (HTTP {r.status_code}).",
                                      module="voice.tts", status=r.status_code), level=logging.WARNING)


def _register_all_voices():
    global _voices_registered
    if _voices_registered:
        return
    for lang, voice_name in _VOICES.items():
        _register_voice(
            voice_name,
            os.path.join(_REF_DIR, f"{_REF_PREFIX}_{lang}.txt"),
            os.path.join(_PRECOMPUTED_DIR, f"{_REF_PREFIX}_{lang}.spk"),
            os.path.join(_PRECOMPUTED_DIR, f"{_REF_PREFIX}_{lang}.rvq"),
        )
    _voices_registered = True


def ensure_server_ready(startup_timeout=90):
    """Health-Check; falls der Server nicht laeuft, wird er gestartet und es
    wird gewartet bis er antwortet (Vulkan-Shader-Kompilierung kann beim
    allerersten Start eines Quant-Levels ~40-50s dauern, danach ist der
    Cache warm und es geht in ein paar Sekunden)."""
    if _health_check():
        _register_all_voices()
        return True

    _launch_server()
    deadline = time.time() + startup_timeout
    while time.time() < deadline:
        if _health_check():
            _register_all_voices()
            return True
        time.sleep(1.0)
    return False


def _available():
    """True, wenn der Server bereit ist. Ist er es nicht, wird das einmal gemeldet und erst nach
    UNAVAILABLE_RETRY_S wieder versucht -- bis dahin kommt sofort False (Finja bleibt bei der Sprechblase)."""
    global _unavailable_until, _unavailable_reported
    with _ready_lock:
        if time.monotonic() < _unavailable_until:
            return False
        try:
            if ensure_server_ready():
                _unavailable_reported = None
                return True
            problem = DependencyUnavailableError("tts-server antwortet nach dem Start nicht.", module="voice.tts",
                                                 url=TTS_SERVER_URL)
        except DependencyUnavailableError as missing:
            problem = missing
        except (requests.exceptions.RequestException, OSError) as cause:
            problem = DependencyUnavailableError("tts-server ist nicht nutzbar.", module="voice.tts", cause=cause)
        _unavailable_until = time.monotonic() + UNAVAILABLE_RETRY_S
        if str(problem) != _unavailable_reported:
            report_error(problem, level=logging.WARNING)
            _unavailable_reported = str(problem)
        return False


def _apply_volume(wav_bytes, volume):
    """Skaliert die PCM-Samples eines WAV-Buffers um `volume` (0.0-1.0).
    audioop (fruehere Standardloesung) ist seit Python 3.13 entfernt, daher
    per Hand ueber wave+numpy."""
    volume = max(0.0, min(1.0, volume))
    if volume >= 0.999:
        return wav_bytes
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        params = wf.getparams()
        frames = wf.readframes(wf.getnframes())
    samples = np.frombuffer(frames, dtype=np.int16).astype(np.float32) * volume
    samples = np.clip(samples, -32768, 32767).astype(np.int16)
    out = io.BytesIO()
    with wave.open(out, "wb") as wf_out:
        wf_out.setparams(params)
        wf_out.writeframes(samples.tobytes())
    return out.getvalue()


def speak(text, lang="de", volume=1.0, blocking=False):
    """Synthetisiert `text` mit der Finja-Stimme und spielt es ab.
    lang: "de" oder "en". volume: 0.0-1.0. blocking=True wartet bis die
    Wiedergabe fertig ist. Rueckgabe: Audiodauer in Sekunden (float) bei
    Erfolg, sonst None -- Aufrufer nutzen die Dauer, um die VAD waehrend der
    Wiedergabe zu pausieren (sonst hoert sich Finja selbst zu, Feedback-Loop)."""
    if not text:
        return None
    text = clean_for_speech(text)
    if not text:
        return None
    if not _available():
        return None

    voice_name = _VOICES.get(lang, _VOICES["de"])
    payload = {"input": text, "voice": voice_name, "response_format": "wav"}
    global _voices_registered
    try:
        r = requests.post(f"{TTS_SERVER_URL}/v1/audio/speech", json=payload, timeout=30)
        if r.status_code == 400:
            # Server wurde neu gestartet und kennt die Stimme nicht mehr: neu registrieren, einmal wiederholen.
            _voices_registered = False
            _register_all_voices()
            r = requests.post(f"{TTS_SERVER_URL}/v1/audio/speech", json=payload, timeout=30)
        r.raise_for_status()
    except (requests.exceptions.RequestException, OSError) as e:
        report_error(VoiceOutputError(
            "Sprachsynthese fehlgeschlagen.",
            module="voice.tts",
            cause=e,
        ))
        return None

    audio = _apply_volume(r.content, volume)
    data, samplerate = sf.read(io.BytesIO(audio), dtype="float32")
    duration = len(data) / samplerate

    # Debug-Speicher: wenn TTS_DEBUG_SAVE_DIR gesetzt ist, jede generierte
    # Wiedergabe als WAV wegschreiben (sonst wird sie nur abgespielt und
    # verworfen). Standardmaessig AUS -- gedacht fuers Experimentieren (z.B.
    # Emoji-Garble/Lachen reproduzieren und nachhoeren/analysieren).
    save_dir = os.environ.get("TTS_DEBUG_SAVE_DIR")
    if save_dir:
        try:
            os.makedirs(save_dir, exist_ok=True)
            fname = f"tts_{lang}_{time.strftime('%H%M%S')}_{int((time.time()%1)*1000):03d}.wav"
            sf.write(os.path.join(save_dir, fname), data, samplerate)
            logger.info("Debug-Audio gespeichert: %s", fname)
        except Exception as e:
            report_error(VoiceOutputError(
                "TTS-Debugaudio konnte nicht gespeichert werden.",
                module="voice.tts_debug",
                cause=e,
                debug_dir=save_dir,
            ))

    mouth = lipsync.analyze(data, samplerate)
    sd.play(data, samplerate)
    lipsync.start(mouth, _output_latency())
    if blocking:
        sd.wait()
    return duration


def _output_latency():
    """Wie lange der Ton von sd.play() bis zum Lautsprecher braucht (fuer den Lippensync)."""
    latency = getattr(sd.get_stream(), "latency", DEFAULT_OUTPUT_LATENCY_S)
    return float(latency[1] if isinstance(latency, (tuple, list)) else latency)


def stop_playback():
    """Bricht die laufende Wiedergabe sofort ab (z. B. wenn die Stimme ausgeschaltet wird)."""
    lipsync.stop()
    try:
        sd.stop()
    except sd.PortAudioError as cause:
        report_error(VoiceOutputError(
            "Wiedergabe konnte nicht gestoppt werden.",
            module="voice.tts",
            cause=cause,
        ))


NO_CONSOLE_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)   # nur Windows; sonst 0
STOP_WAIT_S = 3


def _stop_process(proc):
    """tts-server beenden; reagiert er nicht, hart abschiessen (sonst bleibt er nach dem Beenden liegen)."""
    proc.terminate()
    try:
        proc.wait(timeout=STOP_WAIT_S)
    except subprocess.TimeoutExpired:
        proc.kill()


def shutdown():
    """Beendet den selbst gestarteten Server-Subprozess (falls vorhanden)."""
    global _server_proc, _voices_registered
    if _server_proc is not None:
        _stop_process(_server_proc)
        _server_proc = None
        # Ein neu gestarteter Server kennt Finjas Stimmen nicht -> beim naechsten Start neu registrieren,
        # sonst antwortet er auf jede Anfrage mit 400 (unbekannte Stimme).
        _voices_registered = False


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logger.info("Test: spreche einen deutschen und einen englischen Satz (Volume 0.5).")
    speak("Hallo, ich bin Finja! Das ist ein Test der Sprachausgabe im VPet.", lang="de", volume=0.5, blocking=True)
    speak("Hey, this is Finja testing the English voice inside VPet.", lang="en", volume=0.5, blocking=True)
    logger.info("Fertig.")
