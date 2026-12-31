"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  voice.neutral_ref.make_neutral_voice
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Neutrale Stimme fuer die fertige exe erzeugen (VoiceDesign -> Klon-Vorlage fuer das Base-Modell).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Neutrale Stimme fuer die fertige exe erzeugen (VoiceDesign -> Klon-Vorlage fuer das Base-Modell).

1. VoiceDesign spricht den englischen Vorlagentext mit einer beschriebenen Stimme (pro Seed ein Kandidat).
2. qwen-codec kodiert den Clip mit dem Base-Talker -> .rvq + .spk (Sprecher-Einbettung).
3. Das Base-Modell spricht mit dieser Einbettung den deutschen Vorlagentext (gleiche Stimme, andere Sprache).
4. Auch der deutsche Clip wird kodiert. Ergebnis je Kandidat: voice_ref_{de,en}.txt/.wav + precomputed/*.spk/.rvq

Aufruf: python make_neutral_voice.py <qwentts Release-Ordner> <Modellordner> <Ausgabeordner> seed [seed ...]

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""
import logging
import os
import shutil
import subprocess
import sys
import wave

logger = logging.getLogger("voice.neutral_ref")

INSTRUCT = ("A friendly young adult female voice with a warm, bright and natural tone. Medium pitch, clear "
            "articulation, relaxed and cheerful, speaking at a calm, even pace. Neutral accent, no background noise.")
TEXT = {
    "en": ("Hi there, good to see you again! What are we doing today? I'm curious and honestly a little excited, "
           "so let's make it a nice one together."),
    "de": ("Hallo, schön, dich wieder zu sehen! Was machen wir heute? Ich bin neugierig und ehrlich gesagt ein "
           "bisschen aufgeregt, also machen wir es uns zusammen schön."),
}
LANG_LABEL = {"en": "english", "de": "german"}


def run(cmd, stdin_text=None, cwd=None):
    res = subprocess.run(cmd, input=stdin_text.encode("utf-8") if stdin_text else None,
                         cwd=cwd, capture_output=True)
    if res.returncode != 0:
        sys.stderr.write(res.stderr.decode("utf-8", "replace")[-2000:])
        raise SystemExit(f"Fehlgeschlagen: {os.path.basename(cmd[0])} (Code {res.returncode})")
    return res


def seconds(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def main():
    rel, models, out = sys.argv[1:4]
    seeds = [int(s) for s in sys.argv[4:]]
    tts = os.path.join(rel, "qwen-tts.exe")
    codec_exe = os.path.join(rel, "qwen-codec.exe")
    codec = os.path.join(models, "qwen-tokenizer-12hz-Q4_K_M.gguf")
    base = os.path.join(models, "qwen-talker-1.7b-base-Q4_K_M.gguf")
    design = os.path.join(models, "qwen-talker-1.7b-voicedesign-Q4_K_M.gguf")
    for seed in seeds:
        d = os.path.join(out, f"seed_{seed}")
        pre = os.path.join(d, "precomputed")
        os.makedirs(pre, exist_ok=True)
        en_wav = os.path.join(pre, "voice_ref_en.wav")
        run([tts, "--model", design, "--codec", codec, "--lang", LANG_LABEL["en"], "--instruct", INSTRUCT,
             "--seed", str(seed), "-o", en_wav], TEXT["en"], cwd=rel)
        run([codec_exe, "--model", codec, "--talker", base, "-i", en_wav], cwd=rel)
        de_wav = os.path.join(pre, "voice_ref_de.wav")
        run([tts, "--model", base, "--codec", codec, "--lang", LANG_LABEL["de"],
             "--ref-spk", os.path.join(pre, "voice_ref_en.spk"), "--seed", str(seed), "-o", de_wav],
            TEXT["de"], cwd=rel)
        run([codec_exe, "--model", codec, "--talker", base, "-i", de_wav], cwd=rel)
        for lang in ("en", "de"):
            with open(os.path.join(d, f"voice_ref_{lang}.txt"), "w", encoding="utf-8", newline="\n") as f:
                f.write(TEXT[lang] + "\n")
            shutil.copy2(os.path.join(pre, f"voice_ref_{lang}.wav"), os.path.join(d, f"voice_ref_{lang}.wav"))
        logger.info("seed %d: en %.1fs, de %.1fs -> %s", seed, seconds(en_wav), seconds(de_wav), d)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
