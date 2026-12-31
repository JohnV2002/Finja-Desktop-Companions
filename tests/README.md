# Finja Desktop Companions Tests v0.10.0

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
| `test_analytics` | Diagnose aus ohne Zustimmung und Server, kein Netz, nur erlaubte Felder, projekt-relative Datei, Wiederholung mit gleicher ID, Pakete signiert statt mit Token, außerhalb des PCs nur https |
| `test_ball_intro` | Start-Intro mit der J. Apps Capsule von beiden Seiten, Sprechblase, Ende in Idle |
| `test_scenes` | Start, Idle-Geste, Streicheln, Start durch die Tür (hinter der geschlossenen Tür unsichtbar, passt durch den Rahmen), Beenden in den Karton (Füße gucken nicht heraus, taucht nicht wieder auf), Schlaf (erst hinlegen, dann rollt sich die Decke aus und verdeckt Becken und Beine, in beide Richtungen; vorher bleibt der Rock unten), Beenden |
| `test_reactions` | Sprechen, Mood, Level-up, Tanzen zur Musik, Rennen, Krabbeln, Hochheben |
| `test_flying` | Abflug und Landung, Greifen im Flug, Decke, Hervorlugen, Humpeln, Werfen |
| `test_eating` | Animation je Essen, Prop in der Hand, Ende in Idle; Short Ribs Bissen für Bissen, Mund geht auf |
| `test_working` | Arbeiten in der App: hinsetzen, tippen, hochheben, Jobwechsel, Feierabend, Debug-Taste |
| `test_work_props` | Props auf dem Boden (`stage`), alle Arbeits-Animationen: Möbel stehen richtig, Hände an der Tastatur oder am Buch, Finger nicht im Laptop-Deckel oder im Papier, Seite blättert um, beim Lernen nickt sie ein; Lidschluss beim Blinzeln und Schlafen |
| `test_work_art` | Arbeiten mit Pinsel und Putzhandschuh (Kalligraphie, Malen lernen, Bildschirm putzen): Die Spitze trifft Papier, Leinwand und Farbe, das Bild wächst Schicht für Schicht, Pfotenabdrücke entstehen unter der Hand und verschwinden unter dem Handschuh, keine Finger im Tisch, in der Leinwand oder außerhalb des Handschuhs |
| `test_bubbles` | Seifenblasen: Stab und Flasche stecken in der Faust, der Ring taucht vor jedem Pusten in die Flasche, Blasen entstehen am Ring und bleiben im Bild, sind durchsichtig und hinter Finja verdeckt; die Geste läuft genau einmal ganz durch |
| `test_pinch` | Wange kneifen: Die Wange folgt der Maus, Augen und Haare bleiben stehen, sie flitscht zurück, Finja reibt sich die richtige Wange; Klick, Hochheben und Fenster verschieben gehen weiter wie vorher |
| `test_heart` | Herz malen: Die Linie entsteht am Zeigefinger, nur ein Auge zwinkert, nichts wird abgeschnitten oder bleibt übrig; kommt als Idle-Geste nur bei guter Laune und beim Streicheln mit voller Stimmung |
| `test_look_around` | Umschauen: Kopf und Augen gehen zu beiden Seiten, Hand an der Stirn und Finger am Kinn sitzen, die Füße rutschen nicht, nichts wird abgeschnitten; die Geste läuft genau einmal ganz durch |
| `test_bored` | Langeweile: Sie seufzt, der Standfuß bleibt stehen, das Steinchen rollt erst beim Tritt los und verschwindet wieder; kommt vor allem bei Langeweile und läuft genau einmal ganz durch |
| `test_hug_knees` | Knie umarmen: Die Füße bleiben beim Hinsetzen und Aufstehen auf dem Boden, die Decke verdeckt Rock und Oberschenkel, beide Hände liegen auf der Decke, die Schweife versinken nicht im Boden; kommt vor allem traurig, müde oder krank und läuft genau einmal ganz durch |
| `test_sit` | Hinsetzen, Hocken und Aufstehen beim Start: Füße auf dem Boden, Hände auf dem Boden bzw. den Knien, der Rock verdeckt, was er soll (von vorn nachgemessen), nichts wird abgeschnitten; die Rock-Formen im Modell werden richtig überblendet |
| `test_smooth` | Weiche Übergänge: kein Knochen ruckt, auch wenn eine Animation mitten in der Schleife endet; ruhige Haltungen bleiben unverändert |
| `test_arms` | Natürliche Arme bei Herz, Feuerwerk und Seifenblasen: kein Arm im Bauch, kein abgeknicktes Handgelenk; beim Gähnen geht der Mund zweimal auf und zu |
| `test_model` | Finjas Modell: Ärmel und Bündchen hängen rundherum gleich am Arm, Kragenstreifen ohne Lücke, kein oranger Fleck am Scheitel |
| `test_newyear` | Neujahr: Raketen steigen und platzen in drei Farben, die Wunderkerze brennt, die Füße bleiben am Boden, nichts ragt aus dem Bild; sie feiert um Mitternacht, holt es bis zum 3. Januar nach und nur einmal pro Jahr |
| `test_say_serious` | Ernst reden: Beide Hände liegen auf den Armen, die Arme stecken weder in der Brust noch ineinander, auch beim Verschränken; kommt nur bei normaler Laune oder Langeweile und dauert so lange wie die Stimme |
| `test_work_rope` | Seilspringen: Das Seil sitzt an den Griffen, geht unter den Füßen und über den Ohren durch, immer ist genau ein Seil zu sehen; bei Malen, Putzen und Seilspringen wird oben nichts abgeschnitten |
| `test_work_game` | Zocken: Beide Hände bleiben am Controller, die Decke liegt auf dem Schoß, solange die Beine angehoben sind, oben wird nichts abgeschnitten; alle Jobs haben eine Animation |

Die 3D-Tests (`ball_intro`, `scenes`, `reactions`, `flying`, `eating`, `working`, `work_props`, `work_art`, `work_rope`, `work_game`) nutzen die echte Finja3D in einem versteckten OpenGL-Kontext und laufen in Echtzeit, weil Szenen und Landungen mit der Uhr rechnen. Sie brauchen eine Grafikkarte mit OpenGL 3.3; ohne Grafik reicht `--quick`.

Neue Tests heißen `test_<name>.py`, importieren als Erstes `_harness` und enden mit `H.finish()`. `_harness.window_class(...)` baut ein Fake-Fenster mit echten `VPetWindow`-Methoden.

## License

**MIT** (c) J. Apps — full text: repository root [`LICENSE`](../LICENSE).

## Support & Contact

- **Email:** contact@jappshome.de
- **Website:** [jappshome.de](https://jappshome.de)
- **Support:** [Buy Me a Coffee](https://buymeacoffee.com/J.Apps)
