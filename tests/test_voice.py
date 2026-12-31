"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.test_voice
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Stimme und Zuhoeren ohne Server: Textaufbereitung, Sprache raten, Backend je Modell, keine Auto-Downloads, neutrale Stimme vorhanden.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Stimme und Zuhoeren ohne Server: Textaufbereitung, Sprache raten, Backend je Modell, keine Auto-Downloads,
neutrale Stimme vorhanden. Startet weder tts-server noch crispasr.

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

import os

from voice import stt_client, tts_client

# -- Zuhoeren --
check("Transkript: Leerzeichen weg, gross am Anfang", stt_client.clean_transcript("  hallo   welt  ") == "Hallo welt")
check("Transkript: leer bleibt leer", stt_client.clean_transcript("") == "" and stt_client.clean_transcript(None) == "")
check("Whisper-Datei -> whisper", stt_client._backend("models/stt/ggml-large-v3-turbo-q5_0.bin") == "whisper")
check("GGUF -> higgs-stt", stt_client._backend("extras/higgs-stt-q4_k-imatrix.gguf") == "higgs-stt")
whisper = stt_client._server_extras("whisper")
higgs = stt_client._server_extras("higgs-stt")
check("Satzzeichen-Modell aus (kein Auto-Download)", whisper[:2] == ["--punc-model", "off"]
      and higgs[:2] == ["--punc-model", "off"], (whisper, higgs))
check("Whisper ohne Sprach-Erkenner", "--lid-model" not in whisper)
lid = stt_client._lid_model()
check("higgs-stt: Sprach-Erkenner mit festem Pfad, wenn vorhanden",
      ("--lid-model" in higgs) == bool(lid) and (not lid or os.path.isfile(higgs[higgs.index("--lid-model") + 1])))
check("Sprache raten: Deutsch", stt_client.guess_lang("Wie geht es dir heute?") == "de")
check("Sprache raten: Englisch", stt_client.guess_lang("How are you doing today?") == "en")
check("Sprache raten: Umlaut -> Deutsch", stt_client.guess_lang("schön") == "de")
check("unklar: Klassifikator, sonst Englisch", stt_client.guess_lang("Finja", "de") == "de"
      and stt_client.guess_lang("Finja", "ko") == "en")

# -- Stimme --
check("Lach-Marke -> gesprochenes Hahaha", tts_client.clean_for_speech("*lacht* Das ist gut").startswith("Hahaha!"))
check("Emoji und Aktion weg", tts_client.clean_for_speech("Hallo 😀 *winkt* du") == "Hallo du",
      tts_client.clean_for_speech("Hallo 😀 *winkt* du"))
check("eigene Lautmalerei bleibt", tts_client.clean_for_speech("Hehe, klar!") == "Hehe, klar!")
ref = os.path.join("voice", "neutral_ref")
need = [os.path.join(ref, f"voice_ref_{lang}.txt") for lang in ("de", "en")]
need += [os.path.join(ref, "precomputed", f"voice_ref_{lang}.{ext}") for lang in ("de", "en") for ext in ("spk", "rvq")]
check("neutrale Stimme komplett (Text, spk, rvq je Sprache)", all(os.path.isfile(p) for p in need),
      [p for p in need if not os.path.isfile(p)])
# -- Omni sieht sich nicht selbst (Fenstertitel = App-Name, nur exakt) --
import app_info
from voice import omni_capture
check("eigenes Fenster erkannt", omni_capture.is_own_window(app_info.APP_NAME))
check("Browser-Tab mit App-Namen ist nicht das eigene Fenster",
      not omni_capture.is_own_window(app_info.APP_NAME + " - itch.io - Mozilla Firefox"))

# -- Sprach-Server: kein schwarzes Konsolenfenster, und beim Beenden wirklich weg --
import subprocess

started = []


class FakeProc:
    def __init__(self, *args, **kwargs):
        started.append(kwargs)
        self.killed = self.terminated = False

    def terminate(self):
        self.terminated = True

    def wait(self, timeout=None):
        raise subprocess.TimeoutExpired("server", timeout)   # reagiert nicht -> muss hart beendet werden

    def kill(self):
        self.killed = True


real_popen, real_exists = subprocess.Popen, os.path.exists
subprocess.Popen, os.path.exists = FakeProc, (lambda path: True)
try:
    for client in (tts_client, stt_client):
        client._server_proc = None
        client._launch_server()
        proc = client._server_proc
        client.shutdown()
        name = client.__name__.rsplit(".", 1)[-1]
        check(f"{name}: Server ohne Konsolenfenster",
              started[-1].get("creationflags") == getattr(subprocess, "CREATE_NO_WINDOW", 0) != 0, started[-1])
        check(f"{name}: haengender Server wird beim Beenden abgeschossen", proc.terminated and proc.killed)
        check(f"{name}: danach kein Server mehr gemerkt", client._server_proc is None)
finally:
    subprocess.Popen, os.path.exists = real_popen, real_exists

H.finish()
