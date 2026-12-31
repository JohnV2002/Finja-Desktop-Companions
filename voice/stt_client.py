"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  voice.stt_client
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: STT fuer VPet: CrispASR-Server (higgs-stt Backend) + eigene VAD.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

STT fuer VPet: CrispASR-Server (higgs-stt Backend) + eigene VAD.

Ersetzt die fruehere faster-whisper + Push-to-Talk-Loesung: higgs-stt
transkribierte im Test Deutsch wortwoertlich korrekt (trotz Englisch-Training)
und lief nach Warmup ~16x Echtzeit. CrispASRs WebSocket-Streaming ist laut
eigener Doku "Whisper-only" -- fuer higgs-stt bauen wir Voice-Activity-
Detection darum selbst (einfache RMS-Energie-Schwelle): kontinuierlich
zuhoeren, Sprechpausen erkennen, dann die fertige Aeusserung an den
persistenten CrispASR-Server (OpenAI-kompatibles /v1/audio/transcriptions)
schicken. Kein Hotkey mehr noetig -- einfach reden.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import io
import logging
import os
import re
import subprocess
import time

import numpy as np
import requests
import sounddevice as sd
import soundfile as sf

from exceptions import DependencyUnavailableError, VoiceInputError, report_error
import app_paths
from voice.env_loader import load_dotenv, local_path

logger = logging.getLogger("voice.stt")

load_dotenv()

STT_SERVER_URL = os.environ.get("STT_SERVER_URL", "http://127.0.0.1:8091")

# Mitgeliefert (fertige exe): runtime/stt/crispasr.exe neben der exe und genau ein Modell in <Modell-Ordner>/stt
# (Standard models/ neben der exe, im Setup waehlbar, siehe app_paths.models_dir):
# higgs-stt (*.gguf) oder Whisper (ggml-*.bin), je nachdem, was im Setup gewaehlt wurde.
BUNDLED_DIR = app_paths.runtime_path("runtime", "stt")
BUNDLED_MODEL_DIR = app_paths.models_path("stt")


def _bundled_model():
    try:
        names = sorted(n for n in os.listdir(BUNDLED_MODEL_DIR)
                       if n.lower().endswith(".gguf") or (n.lower().startswith("ggml-") and n.lower().endswith(".bin")))
    except OSError:
        return None
    return os.path.join(BUNDLED_MODEL_DIR, names[0]) if names else None


_BUNDLED_MODEL = None if os.environ.get("CRISPASR_ROOT") else _bundled_model()
if (_BUNDLED_MODEL and os.path.isfile(os.path.join(BUNDLED_DIR, "crispasr.exe"))) or (
        app_paths.FROZEN and not os.environ.get("CRISPASR_ROOT")):
    # Die exe sucht nie in Entwickler-Ordnern: ohne Zuhoeren-Komponente fehlen die Dateien -> Sprechblasen.
    _CRISPASR_EXE = os.path.join(BUNDLED_DIR, "crispasr.exe")
    _STT_MODEL = _BUNDLED_MODEL or os.path.join(BUNDLED_MODEL_DIR, "kein-modell.gguf")
else:
    # Pfade werden pro PC aufgeloest (anderer Benutzername / anderes Laufwerk), siehe local_path.
    _CRISPASR_ROOT = local_path(os.environ.get(
        "CRISPASR_ROOT",
        os.path.join("~", "FinjaRuntime", "CrispASR"),
    ))
    _CRISPASR_EXE = os.path.join(_CRISPASR_ROOT, "build-vulkan", "bin", "crispasr.exe")
    _STT_MODEL = local_path(os.environ.get(
        "STT_MODEL_PATH",
        os.path.join("lm studio", "cstr", "higgs-audio-v3-stt-GGUF", "higgs-stt-q4_k-imatrix.gguf"),
    ))



def _backend(model_path):
    """CrispASR-Backend passend zum Modell: Whisper-Dateien heissen ggml-*.bin, sonst higgs-stt."""
    name = os.path.basename(model_path).lower()
    return "whisper" if name.startswith("ggml-") and name.endswith(".bin") else "higgs-stt"


SAMPLE_RATE = 16000
BLOCK_MS = 30
BLOCK_SIZE = int(SAMPLE_RATE * BLOCK_MS / 1000)

# VAD-Tuning -- bei Bedarf ueber .env anpassen, je nach Mikro/Raumgeraeusch.
VAD_SILENCE_MS = int(os.environ.get("VAD_SILENCE_MS", "500"))
VAD_ENERGY_THRESHOLD = float(os.environ.get("VAD_ENERGY_THRESHOLD", "0.045"))
VAD_MIN_SPEECH_MS = int(os.environ.get("VAD_MIN_SPEECH_MS", "300"))
# Pre-Roll: so viel Audio VOR dem Schwellen-Ueberschreiten mit aufnehmen. Der
# leise Wortanlauf rampt erst hoch -> ohne Puffer fehlt der Satzanfang
# ("Hello Finja how are you doing" -> "how doing"). 300ms deckt einen normalen
# Anlauf ab.
VAD_PREROLL_MS = int(os.environ.get("VAD_PREROLL_MS", "300"))

_server_proc = None


def _health_check(timeout=1.5):
    try:
        r = requests.get(f"{STT_SERVER_URL}/health", timeout=timeout)
        return r.status_code == 200
    except requests.exceptions.RequestException:
        return False


LID_MODEL_NAME = "ggml-tiny.bin"     # Whisper tiny (MIT), nur fuer die Spracherkennung bei higgs-stt


def _lid_model():
    """Sprach-Erkenner neben crispasr.exe (mitgeliefert), sonst der CrispASR-Cache des Entwickler-PCs."""
    for path in (os.path.join(os.path.dirname(_CRISPASR_EXE), LID_MODEL_NAME),
                 os.path.join(os.path.expanduser("~"), ".cache", "crispasr", LID_MODEL_NAME)):
        if os.path.isfile(path):
            return path
    return None


def _server_extras(backend):
    """Zusatz-Schalter fuer crispasr.

    --punc-model off: Der Server schaltet sonst von sich aus ein Satzzeichen-Modell (FireRedPunc) dazu, laedt es bei
    Bedarf aus dem Internet und verhunzt damit Text, der schon Satzzeichen hat ("HI there,!", "WOllen ...?.").
    --lid-model: higgs-stt erkennt die Sprache ueber Whisper tiny; ohne festen Pfad wuerde crispasr es herunterladen.
    """
    extras = ["--punc-model", "off"]
    lid = _lid_model()
    if backend == "higgs-stt" and lid:
        extras += ["--lid-model", lid]
    return extras


def clean_transcript(text):
    """Leerzeichen am Rand weg, erster Buchstabe gross (higgs-stt liefert manchmal alles klein und ohne Punkt)."""
    text = re.sub(r"\s+", " ", text or "").strip()
    return text[:1].upper() + text[1:]


def _launch_server():
    global _server_proc
    for label, path in (("crispasr.exe", _CRISPASR_EXE), ("STT-Modell", _STT_MODEL)):
        if not os.path.exists(path):
            raise DependencyUnavailableError(
                f"{label} nicht gefunden (mitgeliefert unter runtime/stt bzw. CRISPASR_ROOT in voice/.env).",
                module="voice.stt", missing=os.path.basename(path))
    port = STT_SERVER_URL.rsplit(":", 1)[-1]
    backend = _backend(_STT_MODEL)
    logger.info("Starte crispasr-Server (%s) auf Port %s ...", backend, port)
    _server_proc = subprocess.Popen(
        [
            _CRISPASR_EXE, "--server",
            "-m", _STT_MODEL,
            "--backend", backend,
            "--port", port,
            *_server_extras(backend),
        ],
        cwd=os.path.dirname(_CRISPASR_EXE),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=NO_CONSOLE_WINDOW,   # Konsolen-Programm: ohne das oeffnet Windows ein schwarzes Fenster
    )


def ensure_server_ready(startup_timeout=60):
    if _health_check():
        return True
    _launch_server()
    deadline = time.time() + startup_timeout
    while time.time() < deadline:
        if _health_check():
            return True
        time.sleep(1.0)
    report_error(VoiceInputError(f"crispasr-Server nach {startup_timeout} s nicht erreichbar.", module="voice.stt"),
                 level=logging.WARNING)
    return False


def _to_wav_bytes(audio_f32):
    buf = io.BytesIO()
    sf.write(buf, audio_f32, SAMPLE_RATE, format="WAV", subtype="PCM_16")
    return buf.getvalue()


_DE_WORDS = {"der", "die", "das", "und", "ich", "ist", "nicht", "du", "wie", "was",
             "ja", "nein", "danke", "bitte", "hallo", "mach", "kann", "wir", "mir",
             "dir", "hast", "bist", "geht", "gut", "auch", "noch", "mal", "hey"}
_EN_WORDS = {"the", "is", "are", "you", "how", "what", "this", "that", "yes", "no",
             "thanks", "please", "hello", "hey", "can", "we", "me", "your", "do",
             "doing", "good", "right", "now", "let", "just", "why", "who"}


def guess_lang(text, detected_lang=None):
    """Entscheidet de vs. en fuer Antwort+Stimme. Der Audio-Sprachklassifikator
    von higgs-stt ist bei kurzen Clips unzuverlaessig (hat schon klares Englisch
    als 'ko'/Koreanisch getaggt) -- deshalb: bei eindeutigem de/en dem Klassifikator
    vertrauen, sonst aus dem transkribierten TEXT raten (fuer die de/en-Binaerfrage
    robuster). Letzter Fallback: Englisch (User streamt primaer Englisch), NICHT
    Deutsch wie die alte Logik."""
    t = (text or "").lower()
    if re.search(r"[äöüß]", t):
        return "de"
    toks = set(re.findall(r"[a-zäöüß']+", t))
    de_score = len(toks & _DE_WORDS)
    en_score = len(toks & _EN_WORDS)
    if de_score != en_score:
        return "de" if de_score > en_score else "en"
    if detected_lang in ("de", "en"):
        return detected_lang
    return "en"


def transcribe_wav_bytes(wav_bytes):
    """Gibt (text, language) zurueck -- higgs-stt/CrispASR erkennt die Sprache
    pro Aeusserung automatisch (verbose_json liefert einen 'language'-Code),
    darauf reagieren Brain + TTS mit passendem Sprachwechsel."""
    files = {"file": ("audio.wav", wav_bytes, "audio/wav")}
    r = requests.post(
        f"{STT_SERVER_URL}/v1/audio/transcriptions",
        files=files, data={"response_format": "verbose_json"}, timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    text = clean_transcript(data.get("text"))
    language = data.get("language") or "de"
    return text, language


def listen_vad(should_continue=None, silence_ms=None, energy_threshold=None, min_speech_ms=None):
    """Hoert kontinuierlich zu (kein Hotkey), erkennt Sprechbeginn/-ende per
    RMS-Energie-Schwelle, transkribiert die fertige Aeusserung sobald eine
    Sprechpause erkannt wird. `should_continue()` wird zwischen Bloecken
    geprueft, damit ein Worker-Thread sauber stoppen kann. Gibt (text, lang)
    zurueck, oder (None, None) wenn nichts erkannt wurde."""
    if not ensure_server_ready():
        return None, None

    silence_ms = silence_ms if silence_ms is not None else VAD_SILENCE_MS
    energy_threshold = energy_threshold if energy_threshold is not None else VAD_ENERGY_THRESHOLD
    min_speech_ms = min_speech_ms if min_speech_ms is not None else VAD_MIN_SPEECH_MS

    silence_blocks_needed = max(1, silence_ms // BLOCK_MS)
    min_speech_blocks = max(1, min_speech_ms // BLOCK_MS)
    preroll_blocks = max(1, VAD_PREROLL_MS // BLOCK_MS)

    from collections import deque
    preroll = deque(maxlen=preroll_blocks)  # rollender Anlauf-Puffer (vor Sprechbeginn)
    speech_frames = []
    silent_count = 0
    speaking = False

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", blocksize=BLOCK_SIZE) as stream:
        while should_continue is None or should_continue():
            block, _ = stream.read(BLOCK_SIZE)
            block = block.flatten()
            rms = float(np.sqrt(np.mean(block ** 2)))

            if rms >= energy_threshold:
                if not speaking:
                    # Sprechbeginn: den gepufferten leisen Anlauf voranstellen,
                    # sonst geht der Wortanfang verloren.
                    speech_frames = list(preroll)
                    speaking = True
                silent_count = 0
                speech_frames.append(block)
            elif speaking:
                silent_count += 1
                speech_frames.append(block)  # kurze Stille am Ende mit aufnehmen
                if silent_count >= silence_blocks_needed:
                    utterance = speech_frames
                    speaking = False
                    speech_frames = []
                    silent_count = 0
                    preroll.clear()
                    if len(utterance) >= min_speech_blocks:
                        audio = np.concatenate(utterance)
                        text, lang = transcribe_wav_bytes(_to_wav_bytes(audio))
                        return (text, lang) if text else (None, None)
            else:
                preroll.append(block)  # nicht am Sprechen -> Anlauf weiter puffern
    return None, None


def listen(should_continue=None):
    """Ein voller Zyklus: zuhoeren bis eine Aeusserung + Sprechpause erkannt
    wird, dann transkribieren. Alias fuer listen_vad (Name aus Kompatibilitaet
    mit dem alten Push-to-Talk-API beibehalten)."""
    return listen_vad(should_continue=should_continue)


NO_CONSOLE_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)   # nur Windows; sonst 0
STOP_WAIT_S = 3


def _stop_process(proc):
    """crispasr beenden; reagiert er nicht, hart abschiessen (sonst bleibt er nach dem Beenden liegen)."""
    proc.terminate()
    try:
        proc.wait(timeout=STOP_WAIT_S)
    except subprocess.TimeoutExpired:
        proc.kill()


def shutdown():
    global _server_proc
    if _server_proc is not None:
        _stop_process(_server_proc)
        _server_proc = None


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logger.info("Rede einfach los -- Stille von ~0.8s beendet die Aeusserung. (Strg+C zum Beenden)")
    while True:
        text, lang = listen_vad()
        if text:
            logger.info("Verstanden (%s): %s", lang, text)
        else:
            logger.info("(nichts verstanden)")
