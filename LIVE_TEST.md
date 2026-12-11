# Live-Test-Checkliste Finja Desktop Companions

Notiere alles, was ruckelt, springt, hängt oder komisch aussieht. Am besten mit ungefährer Uhrzeit und dem, was davor passiert ist. Wenn du ihn schnell machen kannst: Screenshot oder kurzes Video.

Debug: Taste **D** schaltet das HUD an (mit FPS und Renderzeit). Dann spielen **1–9, 0** und **Umschalt + Ziffer** Szenen ab, **B** startet das Ball-Intro.

## 1. Start und Ende
- [ ] Ladebildschirm: Erscheint er sofort? Laufen die Schritte durch? Wie lange dauert der Start insgesamt?
- [ ] Rechtsklick-Menü: kurz und vollständig? „Über …“ zeigt Version und Build-Kennung.
- [ ] Einstellungen → Allgemein: Sprache auf English, Rechtsklick-Menü ist englisch; zurück auf Deutsch.
- [ ] Einstellungen → Brain: Ollama läuft? Antwort kommt? Eigenen Prompt eintragen, „Übernehmen“, nächste Antwort passt dazu.
- [ ] Privat (nur bei dir): Secret Finja und Finja (Cloud) stehen in der Provider-Liste, Login-Knopf erscheint bei Finja (Cloud).
- [ ] Start: Winkt sie? Sieht das Aufstehen weich aus?
- [ ] Ball-Intro (D, dann B):
  - [ ] Bleibt die Sprechblase über dem Landeplatz?
  - [ ] Fliegt der Ball sauber vom Rand herein? Springt er auf?
  - [ ] Klappt er auf, mit Lichtblitz?
  - [ ] Wächst Finja heraus und winkt?
  - [ ] Ist der Ball groß genug?
- [ ] Beenden: Läuft die Abschieds-Animation, und geht das Fenster danach zu?
- [ ] Neustart: Sind Einstellungen und Spielstand noch da?

## 2. Bewegung
- [ ] Laufen und Rennen: Rutschen die Füße? Wirkt das Tempo passend?
- [ ] Krabbeln bei kurzen Wegen.
- [ ] Wand hochklettern, an die Decke, Hangeln (lockeres Hängen, baumelnde Beine).
- [ ] Abfliegen von der Wand, Gleiten, Rolle bei der Landung.
- [ ] Verstecken am Rand und Hervorlugen.
- [ ] Hochheben (gedrückt halten oder ziehen): zappeln, ruhig hängen, werfen.
- [ ] Hinken, wenn sie krank ist.
- [ ] Haare, Krawatte, Schweife: Schwingen sie natürlich, oder zittern sie?

## 3. Szenen und Reaktionen
- [ ] Idle-Gesten: gähnen, hocken, sitzen, nachdenken, miau.
- [ ] Streicheln: Kopf (oberes Drittel) und Körper.
- [ ] Beim Sprechen Hand-Gesten.
- [ ] Hunger, Durst und Stimmung mit Reaktion, Level-up.
- [ ] Tanzen, wenn Musik läuft.
- [ ] Schlafen: hinlegen, aufwachen.
- [ ] Übergänge zwischen zwei Szenen: Springt etwas, oder wird es weich überblendet?

## 4. Shop und Essen
- [ ] Shop öffnen: Sind die Bilder da? Wie lange dauert das erste Öffnen?
- [ ] Wasser, Kaffee, Medizin: trinken.
- [ ] Apfel: essen aus der Faust.
- [ ] Pizza: vom Teller.
- [ ] Sushi: Stück 1, dann Stück 2 vom Brett.
- [ ] Short Ribs: drei Rippen nacheinander.
- [ ] Geschenk: Geht der Deckel auf?
- [ ] Bei allem: Sitzt das Prop in der Hand, oder schwebt es bzw. steckt in der Hand? Passt die Größe? Verschwindet es zum richtigen Zeitpunkt?
- [ ] Kaufen, während sie läuft oder schläft: Es sollte keine Ess-Szene kommen.

## 5. Fenster und Einstellungen
- [ ] An einen Bildschirm binden und wieder lösen; Bühne vergrößern und verkleinern.
- [ ] Größenregler, Deckkraft, Streamer-Modus (Greenscreen), immer im Vordergrund.
- [ ] Windows-Skalierung 100 % und 150 %: Sieht Finja scharf aus?
- [ ] 3D aus und wieder an (2D-Sprites als Ersatz).
- [ ] Texturqualität ändern.
- [ ] Bildrate 60 / 144 / „Wie der Bildschirm“: Läuft sie flüssiger, aber gleich schnell? Fällt und fliegt sie beim Werfen gleich weit wie bei 30? Debug-HUD (D) zeigt die echte FPS.
- [ ] VSync aus und wieder an: kein Hängenbleiben, kein Tempo-Unterschied.
- [ ] Rechtsklick-Menü: Stimmen alle Texte (Umlaute!)?
- [ ] Frische Installation (ohne `finja_settings.json`): Bühne füllt den Hauptbildschirm, Hintergrund unsichtbar, Klicks neben Finja gehen durch zu den Fenstern darunter.
- [ ] Name ändern (z. B. „Nori“): Fenstertitel, Menüs, Ball-Intro und Antworten nutzen den neuen Namen.
- [ ] Sprache „Automatisch“: passt zur Windows-Sprache.

## 6. Stimme und Brain (falls eingerichtet)
- [ ] Sprechen, Antwort, Lippen bewegen sich.
- [ ] Stimme aus: nur Sprechblase.
- [ ] Mikro aus und wieder an.
- [ ] Ohne laufenden TTS-Server: Bleibt die App flüssig? Wie voll wird das Log?
- [ ] OpenRouter: Schlüssel eintragen → „✓ Schlüssel gespeichert.“, Feld wieder leer; „Modell testen“ sagt „antwortet“. Preis steht darunter.
- [ ] Falsches Modell (z. B. Tippfehler) testen: Meldung „gibt es dort nicht“.
- [ ] Omni an mit kaputtem Modell: Im Terminal höchstens ein Traceback, danach nur kurze Zeilen mit wachsender Pause.
- [ ] Schlüssel entfernen: Status „Noch kein Schlüssel“ (oder „aus voice/.env“, falls dort einer steht).

## 7. Langlauf
- [ ] Eine Stunde nebenbei laufen lassen. Wird sie langsamer? Steigt der Speicher (Task-Manager)? Bleibt sie irgendwo hängen?

## 8. Fertige Windows-Version (exe und Setup)
Auf einem PC ohne Python testen, am besten auch auf einem mit NVIDIA-Karte.
- [ ] Web-Setup mit Internet: Fortschrittsbalken lädt nur, was angehakt ist. Während des Downloads einmal WLAN aus: Meldung mit „Nochmal“/„Abbrechen“, danach geht es weiter. Ein zweites Mal drüberinstallieren: es wird nichts neu geladen.
- [ ] Offline-Setup: alle Teile (`-Setup-Offline.exe` + `.bin`) im selben Ordner, ohne Internet installieren.
- [ ] `Finja-Desktop-Companions-<Version>-Setup.exe` starten: Komponenten-Seite zeigt „Programm“, „Stimme“ und „Zuhören“ mit „Klein“/„Groß“ (nur eins wählbar). Einmal alles (klein), einmal nur Programm installieren; danach mit „Groß“ drüberinstallieren: in `models\stt` liegt nur noch das Higgs-Modell.
- [ ] Modell-Ordner: Seite „Speicherort für KI-Modelle“ erscheint nur mit Stimme oder Zuhören. Einen Ordner auf einer anderen Platte wählen (gern mit Leerzeichen/Umlaut): Modelle landen dort in `tts`/`stt`, `models_location.txt` im Programmordner nennt ihn, Finja spricht und hört. Erneut installieren: der Ordner ist vorgewählt, nichts wird neu geladen. Mit anderem Ordner drüberinstallieren: der alte Ordner ist danach leer/weg. Deinstallieren: im Modell-Ordner sind nur unsere Dateien weg, eine fremde Testdatei darin bleibt.
- [ ] Zuhören an: Deutsch und Englisch sprechen, Antwort kommt in der richtigen Sprache. Mit „Groß“ wiederholen.
- [ ] Start über Startmenü: Ball-Intro, Finja erscheint auf dem Hauptbildschirm, Sprache folgt Windows.
- [ ] `%LOCALAPPDATA%\J. Apps\Finja Desktop Companions` enthält Einstellungen, Spielstand und `vpet.log`; im Programmordner entsteht nichts Neues.
- [ ] Omni mit Bildschirmtext: OCR läuft ohne Download (v5 und v6 umschalten).
- [ ] Mit Komponente „Stimme“: Finja spricht mit der neutralen Stimme (Deutsch und Englisch). Erster Start kann wegen Vulkan-Shadern ~1 Minute dauern. Ohne Komponente: nur Sprechblasen, keine Fehlermeldung.
- [ ] Deinstallieren (Einstellungen → Apps): Programmordner ist weg. Frage „Auch Spielstand … löschen?“ mit Ja: Datenordner, Autostart-Eintrag und gespeicherter Schlüssel (Windows-Anmeldeinformationen, `finja_vpet_keys`) sind weg. Mit Nein bleiben sie.
- [ ] itch.io-Variante: Ordner `Finja Desktop Companions` als Zip entpacken, `Finja Desktop Companions.exe` direkt starten.
- [ ] Windows SmartScreen: Was erscheint beim ersten Start (unsigniert)?
