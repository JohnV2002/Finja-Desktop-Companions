# Finja Desktop Companions Tests v0.9.0

Automatische Prüfungen für Finja Desktop Companions. Sie starten kein Pet-Fenster, gehen nicht ins Netz und schreiben nichts in den Projektordner: Der Datenordner liegt während der Tests in einem Temp-Ordner.

```
python tests/run_tests.py            # alle, parallel (etwa 1 Minute)
python tests/run_tests.py --quick    # ohne die 3D-Abläufe (wenige Sekunden)
python tests/run_tests.py flying     # nur einen Test
python tests/run_tests.py -v         # mit voller Ausgabe
```

Mit dem Python aus dem VPet-venv aufrufen. Ein einzelner Test läuft auch direkt: `python tests/test_mods.py`. Exit-Code 1 heißt, dass etwas fehlgeschlagen ist; die `FAIL`-Zeilen sagen, was.

| Test | Prüft |
|------|-------|
| `test_mods` | echte Mods laden, kaputte Mods überspringen, Overrides, Remove, Skin, Abschalten, Pfad-Ausbrüche |
| `test_texts` | jeder `tr()`-Schlüssel steht in `ui.json`, Deutsch und Englisch mit gleichen Platzhaltern |
| `test_settings` | Standards neuer Installationen, Sprache, Name, Hauptbildschirm, Einstellungsfenster |
| `test_keys` | API-Schlüssel, Modell-Test, Preise, HTTP-Fehler, Omni-Pause (ohne Netz, ohne echten Keyring) |
| `test_frame_rate` | feste 30 Logik-Schritte pro Sekunde bei 24–165 Hz, Interpolation, Aufholgrenze |
| `test_voice` | Transkript-Aufbereitung, Sprache raten, Whisper/Higgs-Backend, keine Auto-Downloads, neutrale Stimme |
| `test_release` | Release-Dateiliste ohne Lecks und ohne Privates, `installer/models.json` gültig |
| `test_analytics` | Diagnose aus ohne Zustimmung und Server, kein Netz, nur erlaubte Felder, projekt-relative Datei, Wiederholung mit gleicher ID |
| `test_ball_intro` | Start-Intro mit der J. Apps Capsule von beiden Seiten, Sprechblase, Ende in Idle |
| `test_scenes` | Start, Idle-Geste, Streicheln, Schlaf, Beenden |
| `test_reactions` | Sprechen, Mood, Level-up, Tanzen zur Musik, Rennen, Krabbeln, Hochheben |
| `test_flying` | Abflug und Landung, Greifen im Flug, Decke, Hervorlugen, Humpeln, Werfen |
| `test_eating` | Animation je Essen, Prop in der Hand, Ende in Idle |

Die 3D-Tests (`ball_intro`, `scenes`, `reactions`, `flying`, `eating`) nutzen die echte Finja3D in einem versteckten OpenGL-Kontext und laufen in Echtzeit, weil Szenen und Landungen mit der Uhr rechnen. Sie brauchen eine Grafikkarte mit OpenGL 3.3; ohne Grafik reicht `--quick`.

Neue Tests heißen `test_<name>.py`, importieren als Erstes `_harness` und enden mit `H.finish()`. `_harness.window_class(...)` baut ein Fake-Fenster mit echten `VPetWindow`-Methoden.

## License

**MIT** (c) J. Apps — full text: repository root [`LICENSE`](../LICENSE).

## Support & Contact

- **Email:** contact@jappshome.de
- **Website:** [jappshome.de](https://jappshome.de)
- **Support:** [Buy Me a Coffee](https://buymeacoffee.com/J.Apps)
