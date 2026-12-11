# Neutrale Stimme der fertigen exe

Die exe bringt bewusst **nicht** Finjas eigene Stimme mit (die kommt später per Update). Stattdessen spricht
das mitgelieferte Qwen3-TTS-Basis-Modell mit dieser neutralen Stimm-Vorlage. `build_exe.py` kopiert nur
`voice_ref_<de|en>.txt` und `precomputed/voice_ref_<de|en>.spk/.rvq` nach `runtime/tts/ref/`; die WAVs und
`kandidaten/` bleiben hier zum Anhören.

## Herkunft

- Erzeugt am 2026-12-07 mit dem Modell `qwen-talker-1.7b-voicedesign-Q4_K_M.gguf`
  (Serveurperso/Qwen3-TTS-GGUF, aus Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign, Lizenz Apache-2.0).
  Es ist eine beschriebene, keine geklonte Stimme: Es steckt keine Aufnahme einer echten Person darin.
- Beschreibung (`--instruct`) und Texte stehen in `make_neutral_voice.py`.
- Englisch: VoiceDesign mit Seed 1234. Deutsch: das Basis-Modell spricht mit der Sprecher-Einbettung des
  englischen Clips, damit beide Sprachen dieselbe Stimme haben.
- Geprüft: Die Spracherkennung (CrispASR) liest bei allen Kandidaten genau den Vorlagentext; die
  Sprecher-Einbettungen von Deutsch und Englisch stimmen überein (Kosinus 0,99) und liegen deutlich weiter
  von Finjas Stimme weg als die Kandidaten voneinander.

## Stimme wechseln

Einen Ordner aus `kandidaten/` (z. B. `seed_42`) nehmen und dessen `voice_ref_*.txt`/`.wav` sowie
`precomputed/*` hierher kopieren. Neue Kandidaten:

```
python make_neutral_voice.py <qwentts build\Release> <Modellordner mit base, voicedesign, tokenizer> <Ausgabe> <seed> [...]
```
