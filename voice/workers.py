"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  voice.workers
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Hintergrund-Worker für Mikrofon, Sprachdialog und kurze Sprachausgaben.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Hintergrund-Worker für Mikrofon, Sprachdialog und kurze Sprachausgaben.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from dataclasses import dataclass
import logging
import re
import threading

from PySide6.QtCore import QThread, Signal

from exceptions import DependencyUnavailableError, VoiceInputError, VoiceOutputError, report_error
from voice import brain, stt_client, tts_client

MISSING_RUNTIME_RETRY_S = 30.0


@dataclass(frozen=True)
class VoiceTurn:
    stats: dict
    history: tuple[tuple[str, str], ...]
    provider: str
    model: str | None
    stream_mode: bool


class VoiceWorker(QThread):
    """Laeuft Push-to-Talk (Whisper) + Fake-Finja + TTS-Trigger komplett
    off-thread, damit ein OpenRouter-Roundtrip nicht die Animation einfriert.
    Streamt die Antwort (brain.ask_stream) statt auf den kompletten Text zu
    warten: partial() haelt die Sprechblase live gefuellt, UND jeder fertige
    Satz wird sofort gesprochen, waehrend der Rest noch generiert wird --
    Finja faengt frueher an zu reden statt am Ende alles auf einmal
    rauszuwerfen. exchange() liefert am Ende trotzdem den kompletten Text
    (fuer History/finale Bubble-Anzeige mit normalem Hide-Timer)."""

    exchange = Signal(str, str)   # (user_text, finja_text) -- am Ende, komplett
    partial = Signal(str)         # kumulierter Antworttext bisher -- waehrend des Streamens
    status = Signal(str)

    # Mindestlaenge fuer einen einzelnen TTS-Call: bei kurzen Saetzen
    # hintereinander wirkt staendiges Neu-Ansetzen ruckelig, lieber kurz
    # sammeln bis genug Text fuer einen sinnvollen Sprech-Happen da ist.
    MIN_SPEAK_CHARS = 20
    _SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+")

    def __init__(self, get_turn, get_volume, get_vad_threshold, tts_lock,
                 get_listen_enabled=None, get_speak_enabled=None, parent=None):
        super().__init__(parent)
        self._get_turn = get_turn
        self._get_listen_enabled = get_listen_enabled or (lambda: True)
        self._get_speak_enabled = get_speak_enabled or (lambda: True)
        self._listening_off = False
        self._get_volume = get_volume
        self._get_vad_threshold = get_vad_threshold
        self._tts_lock = tts_lock
        self._stop = threading.Event()
        self._pause_count = 0
        # Sprache der letzten Antwort -- autonome Sprachausgabe (Idle-Geplapper,
        # Beduerfnis-Meldungen) folgt der Haupt-Stimme, hat aber selbst keinen
        # gesprochenen Input. Default Englisch (User streamt primaer Englisch).
        self.last_lang = None   # bis zum ersten Gespraech: Sprache der Oberflaeche (vpet_app)
        self._missing_reported = None

    def stop(self):
        self._stop.set()

    def pause(self):
        # Zaehler statt Bool: mehrere gleichzeitige Pausiergruende (TTS-Playback
        # UND Mikro-Kalibrierung offen) duerfen sich nicht gegenseitig aufheben.
        self._pause_count += 1

    def resume(self):
        self._pause_count = max(0, self._pause_count - 1)

    @property
    def _paused(self):
        return self._pause_count > 0

    def _should_continue(self):
        return not self._stop.is_set() and not self._paused and self._get_listen_enabled()

    def _speak(self, text, lang):
        """Spricht nur, wenn die Stimme an ist. Sonst bleibt es bei der Sprechblase."""
        if self._get_speak_enabled():
            tts_client.speak(text, lang=lang, volume=self._get_volume(), blocking=True)

    def run(self):
        while not self._stop.is_set():
            if not self._get_listen_enabled():
                # Zuhoeren aus: Mikrofon ist zu (kein listen_vad), Spracherkennung gibt den Speicher frei.
                if not self._listening_off:
                    stt_client.shutdown()
                    self._listening_off = True
                self._stop.wait(0.2)
                continue
            self._listening_off = False
            if self._paused:
                self._stop.wait(0.2)
                continue
            try:
                user_text, detected_lang = stt_client.listen_vad(
                    should_continue=self._should_continue,
                    energy_threshold=self._get_vad_threshold(),
                )
            except DependencyUnavailableError as missing:
                # Fehlende exe/Modell aendert sich nicht in einer Sekunde: einmal melden, selten neu pruefen.
                if str(missing) != self._missing_reported:
                    report_error(missing, level=logging.WARNING)
                    self._missing_reported = str(missing)
                self._stop.wait(MISSING_RUNTIME_RETRY_S)
                continue
            except Exception as e:
                report_error(VoiceInputError(
                    "Spracheingabe fehlgeschlagen; VoiceWorker hoert weiter zu.",
                    module="voice.worker",
                    cause=e,
                ))
                self._stop.wait(1.0)
                continue
            self._missing_reported = None
            if not user_text or not self._should_continue():
                continue
            # de vs. en robust bestimmen: der Audio-Sprachklassifikator liegt bei
            # kurzen Clips oft daneben (taggte klares Englisch schon als "ko") --
            # guess_lang faellt dann auf eine Text-Heuristik zurueck, im Zweifel
            # Englisch (nicht mehr stur Deutsch wie frueher).
            tts_lang = stt_client.guess_lang(user_text, detected_lang)
            self.status.emit(f"[Du, {detected_lang}->{tts_lang}]: {user_text}")
            # Stimme folgt der Sprache der Antwort (tts_lang): englische Rede ->
            # englische Referenz, deutsche -> deutsche. So klingt jede Sprache
            # akzentfrei (der Server laeuft eh mit lang=auto, die Referenz ist
            # der Klang-Anker). last_lang merken -> autonome Sprachausgabe
            # (Geplapper/Beschwerden) folgt der zuletzt gesprochenen Sprache.
            self.last_lang = tts_lang

            # Waehrend Finja spricht nicht zuhoeren -- sonst hoert die VAD sich
            # selbst ueber die Lautsprecher und es entsteht eine Feedback-Loop.
            self.pause()
            # Blockierendes Warten (nicht try_acquire): Finjas echte Antwort auf
            # das, was gerade gesagt wurde, hat IMMER Vorrang -- wird notfalls
            # kurz verzoegert, aber NIE verschluckt (anders als Chatter/
            # Beschwerden/Omni-Kommentare in _speak_and_mute).
            try:
                while not self._stop.is_set():
                    if self._tts_lock.acquire(timeout=0.1):
                        try:
                            if not self._stop.is_set():
                                response = self._stream_and_speak(user_text, tts_lang)
                                if not self._stop.wait(0.3):
                                    self.exchange.emit(user_text, response)
                        finally:
                            self._tts_lock.release()
                        break
            finally:
                self.resume()

    def _stream_and_speak(self, user_text, tts_lang):
        """Konsumiert brain.ask_stream() Satz-fuer-Satz: sobald ein
        vollstaendiger Satz (+ Mindestlaenge) da ist, wird er SOFORT
        gesprochen, waehrend der Rest der Antwort noch generiert wird. partial()
        haelt die Sprechblase parallel live gefuellt (VPetWindow._on_voice_partial).
        Gibt den kompletten Antworttext zurueck (fuer exchange.emit/History).

        Bei einem Fehler MITTEN im Stream: war schon was Kohaerentes gesagt,
        bleibt das einfach so stehen (kein verwirrender Fehler-Zusatz oben
        drauf); kam noch NICHTS raus, spricht sie den generischen Fallback."""
        full_response = ""
        pending = ""     # vollstaendige, aber noch nicht gesprochene Saetze
        unfinished = ""  # Rest ohne erkanntes Satzende, waechst noch
        try:
            turn = self._get_turn()
            for piece in brain.ask_stream(
                user_text, stats=turn.stats, history=turn.history,
                lang=tts_lang, provider=turn.provider, model=turn.model,
                stream_mode=turn.stream_mode,
            ):
                if self._stop.is_set():
                    return full_response
                full_response += piece
                unfinished += piece
                self.partial.emit(full_response)

                parts = self._SENTENCE_END_RE.split(unfinished)
                if len(parts) > 1:
                    pending += "".join(p + " " for p in parts[:-1])
                    unfinished = parts[-1]
                if len(pending.strip()) >= self.MIN_SPEAK_CHARS:
                    self._speak(pending.strip(), tts_lang)
                    pending = ""
        except Exception as e:
            report_error(VoiceOutputError(
                "Antwortstream oder Sprachausgabe ist fehlgeschlagen.",
                module="voice.stream",
                cause=e,
            ))
            if self._stop.is_set():
                return full_response
            if not full_response.strip():
                fallback = ("Hmm, da ist grad was schiefgelaufen bei mir..." if tts_lang == "de"
                            else "Hmm, something went wrong on my end...")
                self._speak(fallback, tts_lang)
                return fallback
            return full_response  # war schon teilweise erfolgreich -- so stehen lassen

        leftover = (pending + unfinished).strip()
        if leftover and not self._stop.is_set():
            self._speak(leftover, tts_lang)
        return full_response


class SpeakOnceWorker(QThread):
    """Einmaliger Hintergrund-Thread fuer EINEN TTS-Aufruf, benutzt von
    _speak_and_mute() (Chatter/Beschwerden/Omni-Kommentare -- NICHT
    VoiceWorkers eigene Antworten, die laufen schon auf ihrem eigenen Thread).

    Noetig weil TTS-Synthese ein blockierender HTTP-Call ist -- bei kurzen
    Canned-Lines kaum spuerbar, aber bei Finjas langen
    Antworten friert das sonst den kompletten Qt-Main-Thread ein, wenn
    _speak_and_mute direkt aufgerufen wird."""

    done = Signal(float)  # Audiodauer in Sekunden (0.0 bei Fehler)

    def __init__(self, text, lang, volume, parent=None):
        super().__init__(parent)
        self._text = text
        self._lang = lang
        self._volume = volume

    def run(self):
        try:
            duration = tts_client.speak(self._text, lang=self._lang, volume=self._volume, blocking=True)
        except Exception as e:
            report_error(VoiceOutputError(
                "Hintergrund-Sprachausgabe ist fehlgeschlagen.",
                module="voice.speak_once",
                cause=e,
            ))
            duration = None
        self.done.emit(duration or 0.0)
