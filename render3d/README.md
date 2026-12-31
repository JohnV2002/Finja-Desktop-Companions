# Finja in Echtzeit-3D v0.10.0

Der VPet zeichnet Finja live aus `mods/0000_core/characters/finja/Finja-Final.glb` (die Figur kommt aus einer Mod, siehe [mods/README.md](../mods/README.md)). Er nutzt dafür OpenGL ohne sichtbares Fenster und setzt jedes Bild in dasselbe `QLabel`, in dem sonst die 2D-Sprites stehen. Die Zustandslogik (Laufen, Fallen, Schlafen, Klettern) bleibt unverändert. Nur die Darstellung ist neu.

## Was live passiert

- **Laufen:** Der Clip `Walking` läuft. Sein Tempo richtet sich nach der Strecke, die Finja auf dem Bildschirm zurücklegt, damit die Füße nicht rutschen. Im 3D-Modus läuft sie mit `WALK_SPEED_3D = 3.5` statt 1.6.
- **Drehung:** Beim Laufen und Klettern dreht sie sich weich in die Laufrichtung (3/4-Ansicht). Im Stehen steht sie fast frontal.
- **Idle:** Arme hängen locker mit leicht gebeugten Ellbogen. Der Oberkörper wiegt sich und verlagert das Gewicht, die Arme pendeln leicht, sie atmet, ab und zu zuckt ein Ohr. Alle 3,5–8 s kommt eine zufällige Geste: Hände vorne falten, Hände hinter dem Rücken, Kopf schief legen oder freudig wedeln.
- **Augen:** Die sichtbare Augenöffnung wird pro Auge im Stencil markiert. Augenweiß und Iris werden genau dort hineingemalt. So schneiden Augenweiß-Wölbung und Augenhöhle die Iris nicht mehr an, wenn sie zur Seite schaut.
- **Blinzeln:** Über die Shape Keys `Blink_L`/`Blink_R` im Modell (siehe unten). Alle 2–6 s, ab und zu zweimal schnell hintereinander und oft bei einem neuen Blickziel. Ein Blinzler dauert 0,2 s. Schaut sie nach unten (Maus unter dem Kopf), senken sich die Oberlider etwas mit. Beim Schlafen sind die Augen zu. „Zu“ heißt bei Finja 88 % (`lid_closed` in `characters.json`), denn ganz geschlossen verschwinden ihre Wimpern. Beim Zugehen weicht `Sleepy` weich zurück und Blink übernimmt allein, denn beide zusammen schließen das Auge nicht sauber.
- **Sprechen (Lippensync):** Spricht Finja über die Stimme, bewegt sich der Mund mit (Shape Keys `A`/`I`/`U`/`E`/`O`). `voice/lipsync.py` wertet das fertige TTS-Audio einmal vor dem Abspielen aus (etwa 50 ms für 12 s Sprache): Lautstärke → wie weit der Mund offen ist, die ersten beiden Formanten (LPC) → welcher Vokal, als weiche Mischung; Zischlaute (s, sch, f) lassen den Mund fast zu. Die Ausgabelatenz der Soundkarte wird eingerechnet, der Mund läuft 30 ms vor dem Ton. `stop_playback()` schließt den Mund sofort. Im Schlaf bleibt er zu.
- **Stimmungen:** Kopfhaltung, Ohren, Schwanz, Grund-Lidschluss und Gesichts-Keys folgen ihrer Lage (`EXPRESSIONS` in `finja3d.py`, weich überblendet):

  | Stimmung | Wann (`vpet_app._mood_3d`) | Wie |
  |---|---|---|
  | `ill` | Mood *Ill* | `Sad` 0,5 + `Sleepy` 0,4 + `Worried` 0,4; Kopf tief, Ohren hängen, Schwanz kaum, keine Gesten |
  | `tired` | Kraft niedrig | `Sleepy` 0,65 (Lider halb zu); Kopf etwas gesenkt, keine Gesten |
  | `sad` | Mood *PoorCondition*, hungrig oder durstig | `Sad` 0,8 + `Worried` 0,6; Kopf gesenkt, Ohren seitlich hängend, Schwanz schlaff |
  | `bored` | 8 min keine Interaktion (`BORED_AFTER_MIN`) | `Sleepy` 0,3 + `Worried` 0,3; Kopf leicht gesenkt, nur Kopf-schief/Hände-hinten |
  | `happy` | Mood *Happy* | `Happy` 0,5; Ohren aufgestellt, Schwanz lebhafter |
  | `normal` | sonst | – |

- **Reaktionen:** kurz über der Stimmung. `joy` (`Joy` + `Excited` 0,4: ^^-Augen, offenes Lächeln, Schwanz wedelt) beim Streicheln, Essen, Level-up und fertiger Arbeit; Streicheln bei voller Stimmung strahlt auch. `surprised` (`Surprised` 0,9), solange du sie am Fenster herumziehst. `tired`, wenn sie zum Streicheln zu erschöpft ist. `sad`/`ill`/`tired` für ein paar Sekunden, wenn sie sich über Bedürfnisse beschwert oder die Arbeit abbricht.
- **Ausdruck + Lider + Mund vertragen sich:** Welche Keys die Lider schon schließen (`Joy` ~97 %, `Sleepy` ~78 %) und welche den Mund öffnen (`Surprised`, `Excited`, `Scared`), liest `finja3d.py` beim Laden aus dem Modell. Blinzeln füllt dann nur den Rest bis „zu“ (sonst rutscht das Lid bis auf die Wange), und mund-öffnende Ausdrücke blenden aus, solange sie spricht, und kommen nach dem Satz zurück.
- **Fallen:** Arme hoch, Knie angezogen, überraschtes Gesicht (`Surprised`, auch beim Springen).
- **Schlafen:** Kopf gesenkt, Augen geschlossen, langsamer Atem.
- **Klettern:** Seitenansicht zur Wand, Arme greifen abwechselnd nach oben.
- **Blick:** Kopf und Augen folgen der Maus. Bleibt die Maus 5 s still, schaut Finja sich selbst um.
- **Federn:** Krawatte, Kragen, Ohren und Haare werden live simuliert und reagieren auf jede Bewegung: Laufen, Umdrehen, Fallen, Kopfdrehen und wenn du das Fenster ziehst. Die Haare hängen an 8 Strähnen-Ketten (15 Bones): Pony vorn, vordere Seitensträhnen, Seiten, hinten links/rechts/Mitte. Der Pony darf nicht hinter die Gesichtsebene schwingen. Alle Ketten werden ebenenweise zusammen gerechnet; mit Haaren ist ein Bild nicht langsamer als vorher ohne.
- **Ruckelfrei (gegen Mikroruckler):**
  - Die Clips sind mit 30 Bildern/s gebacken und laufen oft langsamer. `pose._sample` interpoliert deshalb kubisch (Catmull-Rom, Rotationen auf derselben Halbkugel, Schleifen über die Naht) statt linear. Linear blieb die Geschwindigkeit ein paar Bilder gleich und sprang dann an jedem Key: Der ganze Körper ruckelte in 2-Bild-Stufen.
  - **Loop-Naht:** Walking/Running sind auf ganze Bilder zugeschnitten, dadurch ist das letzte Stück gestaucht. Die Lage stimmt an der Naht, aber die Geschwindigkeit springt (3–8× stärker als sonst im Zyklus). Die Hüfte stoppte bei jedem Neustart fast schlagartig, und die Haare schwangen zurück und schnappten vor. `gltf_model._smooth_seam` glättet deshalb beim Laden die Naht jeder geschlossenen Schleife (erster = letzter Key). Nur ~3 Keys um die Naht ändern sich. Das wirkt auch für neue Modell-Versionen und Mods.
  - Die Federn rechnen pro Bild genau die vergangene Zeit, in gleich langen Teilschritten (≤ 1/60 s, zeitkorrigiertes Verlet). Kopf und Zielrichtung gleiten dabei vom letzten zum jetzigen Bild. So gibt es weder abwechselnd 1 und 2 Schritte pro Bild noch ein Nachhängen hinter der Pose.
  - Das Fenster kann nur ganze Pixel springen, Finja läuft aber z. B. 3,5 px pro Takt. Den Nachkommarest zeichnet `frame(subpixel=…)` versetzt, sonst liefe sie 3-4-3-4 px.
  - Kopf (Blick) und Körperdrehung folgen einer kritisch gedämpften Feder (`_spring`) statt exponentiell: Bei einem neuen Blickziel läuft der Kopf weich an, statt schlagartig loszudrehen.
  - Laufstrecke pro Takt richtet sich nach der echten Zeit seit dem letzten Takt (`_tick_factor` in `vpet_app.py`). Ein verspäteter Takt lässt sie nicht zurückfallen und dann springen.
  - **Bildschirm-Takt (VSync):** Im 3D-Modus tickt der VPet nicht mit einem 33-ms-Timer, sondern auf den echten VBlank des Monitors, auf dem Finja steht (`vsync_clock.py`: `D3DKMTWaitForVerticalBlankEvent`, sonst `DwmFlush`). Jeder n-te VBlank ist ein Takt, n ganzzahlig: 60 Hz → 30 FPS, 165 Hz → 33 FPS, 144 Hz → 28,8 FPS. Ein freier Timer rutscht sonst regelmäßig über eine Bildgrenze: bei 60 Hz alle ~1,5 s ein Ruck, bei 165 Hz ständig 5/6 Bilder im Wechsel. Das fertige Bild wird erst im nächsten Takt gezeigt, direkt nach dem VBlank (gemessen ≤ 1,8 ms, ein Bild ist bei 165 Hz 6 ms lang). So landet es immer im nächsten Bildschirmbild, egal wie lange das Rechnen dauert (~1 Takt Verzögerung). Läuft auf jedem Windows ohne Zusatzpaket; die Rate wird am Monitor gemessen, auf dem Finja steht. Simuliert und geprüft: 60/75/100/120/144/165/240 Hz ergeben 30/37,5/33,3/30/28,8/33/30 FPS, jedes Bild gleich lang.
    - Klappt der VBlank von Anfang an nicht (VM, Remote Desktop, Treiber): erst `DwmFlush`, sonst `VPET-608` und weiter mit dem Timer.
    - Bleiben die VBlanks später aus (Monitor schläft, Treiber-Reset, Auflösungswechsel): Der Thread versucht es alle 0,5 s neu. Der Wachhund im VPet (`VSYNC_STALL_S` = 0,25 s) lässt Finja so lange mit dem Timer laufen; sie friert nie ein. Sobald die VBlanks wieder kommen, übernimmt der Sync wieder.
    - FreeSync/G-Sync/VRR spielt für Desktop-Fenster keine Rolle.
  - **Prüfen:** Debug-Anzeige (Taste `D`), Zeile `Sync` (z. B. `VBlank 165.0 Hz / 5 = 33.0 FPS` oder `Timer`) und Zeile `Takt`: mittlerer/maximaler Abstand der Takte, wie oft über 50 ms, und wie lange ein 3D-Bild dauert. Hohe Maxima oder viele >50 ms bedeuten, dass der Haupt-Thread hängt (z. B. OCR/Erkennung im Hintergrund), nicht das Rendering.

## Einstellungen (`finja_settings.json`)

| Schlüssel | Standard | Bedeutung |
|---|---|---|
| `render_3d` | `true` | 3D an/aus. Auch im Einstellungsfenster unter *Erscheinung* umschaltbar, live. |
| `render_3d_texture` | `0` | Texturqualität: `0` = automatisch passend zur Größe (bis 700 px Bildhöhe 2K, bis 1400 px 4K, darüber 8K), sonst `2048` / `4096` / `8192`. Im Einstellungsfenster als Auswahl, wirkt sofort. 8K braucht etwa 700 MB VRAM. |
| `scale` | `0.3` | Finjas Größe. Der Regler (10–100) gleitet in 3D weich zur neuen Größe, die Füße bleiben dabei stehen. Ist Finja größer als die Bühne, wächst die Bühne mit. |
| `stage_width` / `stage_height` | `800` / `600` | Bühne (Fenster) im freien Modus. Live über die Regler unter *Erscheinung* änderbar, der Boden bleibt dabei stehen. |
| `monitor` | `""` | Bildschirm, an den Finja gebunden ist (Auswahl *Bildschirm* unter *Erscheinung*). Leer = frei verschiebbar. Siehe unten. |
| `voice_output_enabled` | `true` | Stimme. Aus: Finja antwortet nur in Sprechblasen, die laufende Ausgabe bricht sofort ab und der TTS-Server wird beendet. |
| `voice_input_enabled` | `true` | Zuhören. Aus: Das Mikrofon bleibt zu und der Spracherkennungs-Server wird beendet. |

Stimme und Zuhören lassen sich auch schnell im Rechtsklick-Menü umschalten.

## An einen Bildschirm binden

Wählst du unter *Erscheinung → Bildschirm* einen Bildschirm, passiert Folgendes:

- Die Bühne wird genau der Arbeitsbereich dieses Bildschirms (ohne Taskleiste). Finja steht auf der Taskleiste und kann die ganze Breite und Höhe nutzen.
- Das Fenster ist fest verankert und lässt sich nicht mehr verschieben. Die Bühnenregler sind dann ausgegraut.
- Der Größenregler gilt für einen 1080p-Bildschirm. Auf einem 1440p-Bildschirm wird Finja ×1,33 größer, auf 4K bei 100 % ×2. So wirkt sie überall gleich groß.
- Beim Binden und Lösen bleibt sie so groß, wie sie gerade ist. Der Regler springt dafür einmal auf den passenden Wert.
- Ändert sich die Auflösung, die Taskleiste oder wird ein Bildschirm an- oder abgesteckt, passt sie sich nach 0,3 s neu an.
- Ist der gewählte Bildschirm nicht angeschlossen (z. B. auf dem anderen PC), nutzt sie den Hauptbildschirm. Die Einstellung bleibt dabei erhalten.

Tipp: Mit Hintergrund-Deckkraft 0 ist die Bühne unsichtbar.

Kann das Modell nicht geladen werden oder scheitert OpenGL, wird der Fehler gemeldet (`VPET-606` Laden, `VPET-607` Zeichnen, `VPET-102` PyOpenGL fehlt). Danach läuft Finja mit den 2D-Sprites weiter.

## Testfenster

```powershell
python -m render3d.preview
```

Mit einer WAV-Datei zum Testen des Lippensyncs (Taste `L` spielt sie ab):

```powershell
python -m render3d.preview --wav satz.wav
```

Im VPet-Ordner starten. Tasten:

- `1`: Idle
- `2`: Laufen (das Fenster wandert)
- `3`: Fallen
- `4`: Schlafen
- `5`: Klettern
- `G`: nächste Idle-Geste
- `B`: blinzeln
- `J`: freuen (`Joy`)
- `M`: nächste Stimmung (normal → happy → bored → sad → tired → ill → surprised)
- `L`: WAV abspielen, Mund spricht mit (nur mit `--wav`)
- Leertaste: Richtung wechseln
- `+` / `-`: Größe ändern
- `Esc`: Fenster schließen

## Dateien

| Datei | Aufgabe |
|---|---|
| `gltf_model.py` | GLB lesen: Knoten, Skin, Meshes, Materialien, Clips |
| `pose.py` | Clips abspielen und überblenden, Federketten, Blick |
| `gl_renderer.py` | OpenGL 3.3 offscreen, GPU-Skinning, Shape Keys, MSAA, Alpha-to-Coverage für die Augenmasken |
| `finja3d.py` | Übersetzt VPet-Zustände in Pose und Bild |
| `cheeks.py` | Weiche Wangen: macht das Gesicht beim Laden dehnbar (sechs berechnete Shape Keys) |
| `thigh_keys.py` | Rock-Formen beim Sitzen: blendet `ThighUp<Winkel>_L/_R` nach dem Beinwinkel ein |
| `smooth_pose.py` | Weiche Übergänge: fängt Sprünge zwischen den Phasen A/B/C und schlagartig kippende Arme ab und lässt sie ausklingen |
| `props3d.py` | Props laden (Teile, sRGB-Farben, Griff `fist`/`palm`), Haltematrix, Ansicht fürs Shop-Bild |
| `preview.py` | Eigenständiges Testfenster |

### Shape Keys (Blinzeln, Mund, Ausdrücke) – auch für Mod-Modelle

Das Modell bringt Lider, Mundformen und Ausdrücke selbst mit, als Shape Keys (glTF-Morph-Targets) am Gesichts-Mesh:

| Shape Key | Wirkung |
|---|---|
| `Blink_L` / `Blink_R` | schließt Finjas linkes bzw. rechtes Auge (0 offen, 1 zu) |
| `Blink` | schließt beide; wird nur benutzt, wenn `Blink_L`/`Blink_R` fehlen |
| `Joy` | fröhlich zugekniffene Augen und Lächeln; Reaktion `joy`. Blinzeln ruht solange |
| `A`, `I`, `U`, `E`, `O` | Mundformen für den Lippensync; werden gemischt (Summe ≤ 1) |
| `Happy`, `Sad`, `Worried`, `Sleepy`, `Excited`, `Surprised` | Stimmungen und Reaktionen (Gewichte in der Tabelle oben) |
| `Angry`, `Confused`, `Disgusted`, `Scared`, `Smirk` | im Modell vorhanden, noch keiner Stimmung zugeordnet |
| `ThighUp<Winkel>_L` / `_R` | legt Rock oder Kleidung auf den linken bzw. rechten Oberschenkel, wenn das Bein so viele Grad angehoben ist (Finja: 60, 75, 90, 110, 140) |

Fehlt ein Key, entfällt nur diese Bewegung (kein Blinzeln, kein Mund, kein Strahlen), sonst passiert nichts. Eine Stimmung zeigt sich dann nur über Haltung und Lidschluss.

Wichtig für Mund-Keys: Sie müssen auch bei Teilgewichten (0,2–0,6) sichtbar sein, weil der Lippensync selten auf 1 geht. Teile, die nur beim Sprechen sichtbar sind (Mundinneres, Zunge, Zähne), sollten in der Ruheform an den Lippen auf einer **geraden** Linie liegen (gleiche Höhe und Tiefe), nicht tief im Kopf. Sonst kommen sie erst kurz vor 1 durch die Haut. Ein gekrümmter oder schräger Streifen bleibt aus jedem Blickwinkel als dunkler Strich sichtbar. Ausdrücke mit geschlossenem Mund (z. B. `Sad`) dürfen diese Teile nicht bewegen. Der Renderer rechnet die Shape Keys auf der CPU ein und lädt nur die Vertices neu hoch, die sich bewegen, und das nur, wenn sich ein Gewicht ändert. Sparse-Accessoren (so speichert Blender Shape Keys) werden gelesen.

**Rock beim Sitzen:** Finjas Rock hängt an den Oberschenkel-Knochen und steht rundum ab. Ohne Hilfe klappt er beim Hinsetzen wie eine steife Glocke hoch. Deshalb hat das Modell für mehrere Beinwinkel eigene Formen. Der erste Key blendet ab seinem halben Winkel ein, dazwischen wird gemischt, der letzte bleibt an. Beim Stehen und Gehen sind alle aus. Der Winkel wird zwischen Hüfte und Oberschenkel gemessen (0 = Bein hängt gerade). Eigene Modelle können beliebig viele Winkel mitbringen oder gar keine.

Die Formen berechnet `werkzeuge/skirt_keys.py <eingabe.glb> <ausgabe.glb>`. Nach jedem neuen Blender-Export noch einmal laufen lassen, als Letztes.

**Reihenfolge nach einem Blender-Export** (jeweils `<eingabe.glb> <ausgabe.glb>`): `uv_inset.py`, `skin_flatten.py`, `paint_fix.py` (Streifen an Kragen und Ärmeln, Scheitel, Haar, Hals), `sleeve_weights.py` (Ärmel gleichmäßig am Arm), `skirt_keys.py`. Danach prüft `tests/test_model.py` das Ergebnis.

### Haare – auch für Mod-Modelle

Bones mit dem Namen `Hair.<Gruppe>.<NN>` (z. B. `Hair.Back.L.01`, `Hair.Back.L.02`, von der Wurzel zur Spitze, die erste hängt am Kopf) werden automatisch zu wippenden Ketten, ohne Code. Steifheit, Dämpfung, Maximalwinkel und Schwerkraft kommen aus `HAIR_SPRINGS` in `pose.py` über den längsten passenden Gruppen-Anfang (`Front.C`, `Front`, `Side`, `Back`), sonst `HAIR_SPRING_DEFAULT`. Die Spitze des letzten Bones zählt nicht; die Bone-Richtung (+Y) zeigt die Strähne entlang.

**Schwerkraft (Haare, Krawatte, Kragen):** Jede Federkette hat einen Schwerkraft-Anteil (0..1). Er zieht ihr Ziel in die Richtung, in der der Bone im Stehen hängt. Beugt sie sich vor, fällt die Krawatte (0,85) also vom Körper weg nach unten, statt an der Brust zu kleben. Die Haare (0,45–0,5) fallen beim Vorbeugen und Liegen mit. Im Stehen ändert sich nichts. Die Haare sind seit 2026-12-06 lockerer: weniger steif und gedämpft, bis 18° Ausschlag.

**Schweife:** Die Schweife sind keine Federn, sie schwingen fest animiert. Im Stehen bleiben sie aufgefächert wie modelliert. Kippt das Becken (Krabbeln, Liegen, Flug), zieht `_hang_tails` die Wurzeln nach unten (`TAIL_GRAVITY`), und die Spitzen biegen sich nach. Unter die Füße (y = 0) gehen sie nicht; im Liegen bleiben sie flach. Eine Animation kann mit `droop` (0..1) die Schweife auch aufrecht hängen lassen: `ceiling` 0,8, `raised` 0,5, `raised_still` 0,9.

### Finger – auch für Mod-Modelle

Bones `<Finger>.<L|R>.<01-03>` mit `Thumb`, `Index`, `Middle`, `Ring`, `Little` (01 = Grundglied, `.L` = Finjas linke Hand) findet `pose.py` über den Namen. **Vertrag:** Eine Drehung um die lokale **+X**-Achse beugt den Finger zur Handfläche. In Blender heißt das: lokale Z-Achse zur Handflächenseite drehen (Roll), +Y entlang des Fingers. `curl_fingers(side, 0..1)` beugt alle Glieder einer Hand, `point` (0..1) hält dabei den Zeigefinger gestreckt. Voll gebeugt (1) sind es je Glied 70/90/65°, beim Daumen 15/35/50° (`FINGER_CURL_DEG`).

- **Locker in Ruhe:** `FINGER_REST` in `finja3d.py` je Modus: Idle 0,22, Gehen 0,28, Schlafen 0,38, Klettern 0,55. Beim Fallen sind die Finger fast gestreckt.
- **Greifen/Halten:** `finja3d.grip("L"|"R"|"both", 0..1, seconds=None)` und `release()`, z. B. für Essen oder Anfassen. Ohne Finger-Bones im Modell passiert nichts.
- Im Testfenster schaltet Taste `H` locker → halb → Faust.
- **Hände vorn verschränkt** (Idle-Geste `haende_vorn`): Eine Zwei-Knochen-IK legt beide Handgelenke vor den Bauch (`CLASP_CENTRE`, relativ zur Hüfte). Die Handflächen liegen aneinander und eine Hand sitzt eine halbe Fingerbreite höher (`CLASP_SHIFT_M`). Mit `CLASP_CURL` greifen die Finger dann ineinander und liegen auf dem Handrücken der anderen Hand. Welche Hand oben liegt, wechselt von Mal zu Mal. Ohne Finger-Bones bleibt es die alte Armgeste mit überkreuzten Handgelenken.

**Bone-Grenze:** Die Gelenk-Matrizen liegen in einem Uniform-Buffer mit Platz für 256 Bones. Diese 16 KB garantiert jede OpenGL-3.3-Karte. Vorher war es ein einfaches Shader-Array mit 64 Plätzen: Ab dem 65. Bone (Mollys rechte Finger in v11) wurde die Hand zu Stacheln bis zum Boden. Hat ein Modell mehr als 256 Bones, meldet der Renderer `VPET-607`, und der VPet bleibt in 2D.

Hat ein Modell mehr als 4 Knochen pro Vertex (Export ohne „Auf 4 begrenzen“), nimmt der Loader die 4 stärksten und normiert sie neu. Das macht der Blender-Export mit der Option genauso.

Quelle: `Finja-Final-Blink-v12.blend` / `.glb` im Meshy-Projektordner (Shape Keys, Lidhaut, Lidkante, Mundinneres, Zunge und Zähne von Molly; v3 = v2 mit bereinigter Augen-Alphamaske und übermaltem Farbrest an den inneren Augenwinkeln; v4 = v3, Mundinneres/Zunge/Zähne ruhen an den Lippen statt im Kopf; v5–v7 = `Sad` und zehn weitere Ausdrücke, neue Mundformen; v8 = v7, Mund-Ruheform auf einer geraden Linie (kein dunkler Strich bei geschlossenem Mund), `Sad` lässt den Mund zu; v9 = v8 + 15 Haar-Bones `Hair.*` mit weichen Gewichten, Gesicht und Ohren bleiben am Kopf; v10 = v9 mit von Molly geglätteten Haar-Gewichten, Augenbereich wieder ganz am Kopf; v11 = Mollys neue rechte Hand `Hand.R` mit 15 Finger-Bones; v12 = v11 mit verschweißter, glatt schattierter rechter Hand (27 690 → 4 658 Vertices), korrigierten Finger-Rolls (vorher beugten Mittel- und Ringfinger seitwärts), gespiegelter linker Hand `Hand.L` mit `*.L`-Fingern (am Unterarm eingepasst, damit sie im Ärmel sitzt wie die rechte) und ausgeschnittener alter Hand-Haut (nur hautfarbene Vertices, Manschette bleibt ganz). Bau-Skript: `werkzeuge/build_v12.py`).

### Mod-Animationen (A/B/C)

`actions.py` liest Animationen aus den Mods (Format: [mods/README.md](../mods/README.md)). `Finja3D.play(id)` spielt Phase A und dann B als Schleife, `finish(id)` schaltet auf C und gibt die Restdauer zurück, `stop()` blendet aus. Die Pose der Animation liegt über der normalen Haltung, das Ein- und Ausblenden dauert etwa 0,1–0,3 s (`ACTION_RATE`). Winkel werden dabei auf ±180° gebracht, damit eine ganze Rolle (360°) beim Ausblenden nicht rückwärts dreht. Der VPet nutzt `fly`, `raised`, `ceiling`, `peek` und die Szenen weiter unten. Zu `fly`: Nach dem Klettern fliegt sie in 65 % der Fälle ab (`FLY_*` in `vpet_app.py`). Sie stößt sich kräftig ab, mit 15 px pro Takt und einem kleinen Hopser, und geht dann in den Gleitflug über (7 px pro Takt). Beim Landen rollt sie sich ab und rutscht noch etwas weiter. Käme die andere Wand vor dem Boden, sinkt sie steiler, damit sie trotzdem mit Rolle landet. Wie hoch sie klettert, hängt von der freien Wand ab (`WALL_CLIMB_SHARE`, 55–95 %, mindestens 190 px). Früher waren es fest 190 px, passend zur alten 600er-Bühne.

**Decke (`ceiling`):** In 40 % der Kletterpartien (`CEILING_CHANCE`) klettert sie die ganze Wand hoch und hangelt an der Bildschirmkante weiter. Sie hängt locker an gestreckten Armen und greift Hand über Hand. Die Beine baumeln mit leicht gebeugten Knien und schwingen wie ein Pendel nach. Die Schleife dauert drei Griffe (3,6 s): einmal ruhig, einmal kurz strampeln, einmal mit gekreuzten Füßen. Die Schweife hängen dabei nach unten (`droop` 0,8). Das Tempo von 0,33 Modell-Metern pro Sekunde passt zum Griff-Rhythmus von 1,2 s. Nach 25–70 % der Bühnenbreite oder an der anderen Wand lässt sie los und gleitet weiter (`FLY_CHANCE`) oder fällt. Das OG krabbelt auf dem Rücken an der Decke. In 3D zeigt da das Gesicht zur Decke und die vier Schweife verdecken den Körper, deshalb hangelt sie hier.

**Hervorlugen (`peek`, OG SideHide):** 20 % der Spaziergänge (`PEEK_CHANCE`) führen zum näheren Rand. Dort steht sie halb dahinter, dreht sich um und lehnt den Oberkörper heraus. Eine Hand hält die Kante, der Kopf folgt der Maus. Zwischendurch zieht sie sich kurz zurück. Nach 5–10 s kommt sie heraus und läuft wieder ein Stück in den Bildschirm. Ihre Schweife verraten sie manchmal; das ist Absicht.

**Spiegeln:** Mod-Animationen sind für Blickrichtung rechts gebaut. Bei `direction = -1` spiegelt `actions.mirror` die abgetasteten Kanäle: Seiten tauschen, x von `hips`/`aim` und y/z von `body`/`turn` negieren. Vorher drehte nur die Figur, und eine einseitige Pose blieb auf derselben Körperseite.

**Humpeln:** `Finja3D.set_limp(0..1)` lässt sie auf dem rechten Bein humpeln. Der VPet setzt 1,0 bei krank und 0,55 bei schlechtem Zustand (`LIMP_ILL`, `LIMP_POOR`). Dabei passiert:
- Der Lauf-Clip läuft schneller, solange das kranke Bein trägt.
- Die Hüfte sackt dann ab und der Oberkörper neigt sich dorthin.
- Das Knie beugt beim Durchschwingen weniger.
- Sie geht leicht gebeugt.
- Sie läuft bis zu 45 % langsamer (`LIMP_SLOW`).

Wann welches Bein trägt, misst `_stance_phase` einmal am Clip, über die Höhe der Füße. Krank ruht sie meist weiter, humpelt aber in 12 % der Entscheidungen ein kurzes Stück (`ILL_WALK_*` in `pet_logic.py`).

**Szenen (Start, Beenden, Schlafen, Streicheln, Idle-Gesten):** `vpet_app._play_scene(id, loop_s)` spielt A, hält B `loop_s` Sekunden und spielt dann C. Danach geht sie zurück ins Idle oder ruft `on_end`.
- **Start:** Sie springt aus der Hocke hoch und winkt.
- **Beenden:** Sie winkt und verbeugt sich, dann schließt das Fenster (spätestens nach 8 s).
- **Schlafen:** Die drei Schlaf-Zustände steuern `sleep`: hinlegen, auf der Seite schlafen, aufstehen. `STATE_SLEEP_END` wartet, bis sie steht.
- **Streicheln:** Ein Klick ins obere Bilddrittel ist der Kopf (ducken und wiegen), weiter unten der Körper (verlegen wegdrehen). Weitere Klicks verlängern die Reaktion.
- **Wange kneifen:** Auf eine Wange drücken und ziehen (oder kurz halten). Die Wange hängt am Zeiger, der Kopf gibt nach
  und sie zappelt (`pinch_left`/`pinch_right`). Loslassen: Die Wange flitscht zurück, Finja reibt sie sich und schmollt.
  Zieht man zu weit, rutscht sie aus den Fingern. Ein kurzer Klick streichelt wie bisher, und wer an einer anderen Stelle
  zieht, hebt Finja hoch. Über der Wange wird der Mauszeiger zur Hand. Geht nur in 3D und nur, solange sie steht.
- **Idle-Gesten:** Statt nur zu stehen, macht sie in 30 % der Fälle eine Geste (`IDLE_ANIMATIONS`): gähnen, hocken, sitzen, nachdenken, Katzenpfoten. Krank oder müde gähnt oder sitzt sie nur.
- **Ohne 3D:** Alles bleibt wie bisher. Der 2D-Cache hat für Start und Beenden ohnehin keine Bilder.
- **Überblenden:** Startet eine Animation, während eine andere noch läuft, hält `play()` deren aktuelle Pose fest und blendet sie aus, während die neue einblendet (`_prev_action`). Vorher sprang die Pose.
- **Sprechen (OG Say):** Solange ihre Stimme hörbar läuft (`lipsync.speaking()`) und sie nur steht, redet sie mit den Händen mit. Gut gelaunt nimmt sie `say_shining`, traurig, krank oder müde `say_shy`, sonst `say_self`. `_play_scene(..., hold=)` hält B, solange `hold()` wahr ist, plus 0,4 s.
- **Reaktionen (OG Switch):** Meckert sie über Hunger oder Durst, hält sie sich den Bauch bzw. die Kehle; müde gähnt sie. Wird die Stimmung besser oder schlechter (krank < schlecht < normal < gut), spielt `mood_up` bzw. `mood_down`. Ein neues Level spielt `levelup`. Das alles nur, wenn sie steht oder gerade eine Idle-Geste macht (`_scene_slot_free`), nie beim Laufen, Schlafen oder Arbeiten.
- **Tanzen zur Musik:** `audio_meter.py` liest über Windows Core Audio (`IAudioMeterInformation`, nur ctypes) alle 100 ms den Spitzenpegel der Tonausgabe. Es wird nichts aufgenommen. Sind 92 % der letzten 5 s laut (Pegel ab 0,02), tanzt sie, solange noch 70 % laut sind, höchstens 40 s, danach 60 s Pause. Sprache hat mehr Pausen als Musik und löst es deshalb meist nicht aus. Ihre eigene Stimme zählt nicht. Ausschalten: Einstellung `dance_to_music`. Ohne 3D läuft weder Timer noch Messung. Fehler: `VPET-609`, dann bleibt Tanzen bis zum Neustart aus.
- **Rennen und Krabbeln:** Bei manchen Spaziergängen rennt sie: gut gelaunt 30 %, normal 12 %, gelangweilt 8 %, nie krank, im schlechten Zustand oder erschöpft (`RUN_CHANCE`). Dann blendet `Finja3D.set_run` auf den Clip `Running` über, und sie ist 1,6-mal so schnell wie beim Gehen (`run_factor`, aus den Clips gemessen). Kurze Wege krabbelt sie in 8 % der Fälle (`crawl`, ein Viertel des Gehtempos). Sie bewegt sich erst nach dem Hinknien und steht am Ziel wieder auf.
- **Still gehalten (OG Raised_Static):** Hochgehoben zappelt sie, solange sich die Maus bewegt. Steht die Maus 0,6 s still, hängt sie ruhig (`raised_still`).
- **Debug-Tasten:** Mit eingeschalteter Debug-Anzeige (Taste D) spielen 1–9 und 0 die ersten zehn Szenen aus `DEBUG_SCENES` sofort ab, Umschalt + Ziffer die nächsten. Das sind Seifenblasen, Herz, Umschauen, Langeweile, Neujahr, Hinsetzen und Co. (jeder Druck die nächste Geste), Ernst reden, Knie umarmen, Level-up, Tanzen und dann Sprechen ×3, Hunger, Durst, Stimmung hoch/runter, Krabbeln, Arbeiten (jeder Druck der nächste Job) und die Tür.

**Nähte im Textur-Atlas:** Meshy packt die UV-Inseln ohne Abstand aneinander. Grobe Mip-Stufen und das Verkleinern auf 2K mischten deshalb an den Nähten Nachbarfarben ein: blaue und graue Linien auf den Beinen, sobald sie gebeugt sind. Behoben durch zwei Dinge:
- Im Modell sind die Inseln an ihren Rändern um 4–8 Texel nach innen gerückt, die Textur selbst blieb gleich. Das macht `werkzeuge/uv_inset.py` für Körper, Hände und Schweife. Nach einem neuen Export aus Blender muss das Skript erneut laufen.
- Der Renderer nutzt höchstens die erste Mip-Stufe (`TEXTURE_MAX_LOD`).

Die hellen Streifen hinten am Oberschenkel und das Rosa am Knie hatte Meshy in die Textur gemalt. Sie wanderten mit dem Bein wie falsches Licht. `werkzeuge/skin_flatten.py` glättet sie auf den Grundton der Haut, und zwar nur zwischen Sockenrand und Rock (Bein-Bones, Ruhepose-Höhe 0,265–0,56 m). 30 % der Hautstruktur bleiben. Nach einem neuen Export aus Blender läuft das Skript nach `uv_inset.py`.

**Props in der Hand:** `Finja3D.play(anim, item=...)` lädt die Props aus `hold` (beim ersten Gebrauch) und lädt sie in den Renderer hoch. Jedes Bild rechnet `_held_props()` je Teil eine Matrix aus. Die Basis ist ein Handflächen-Rahmen, den `_palm_rig` einmal aus der Ruhepose bildet (Hand-, Mittel-, Zeige- und Kleinfinger-Knochen): x zum Handgelenk, y zum Daumen, z aus der Handfläche. Der linke Rahmen ist das Spiegelbild des rechten (Determinante −1). Für ein Prop in der linken Hand setzt der Renderer deshalb `glFrontFace(GL_CW)`, sonst wäre das Licht invertiert. Props werden vor den Augen-Ebenen gezeichnet: Hält sie etwas vors Gesicht, verdeckt es auch die Augen. Den Shop zeichnet `shop_icons.py` mit `GlRenderer(..., draw_model=False)` und legt die Bilder in `cache/shop_icons/` ab.

**Props auf dem Boden:** `stage` in einer Animation stellt Props neben Finja, z. B. Tisch und Stuhl. Sie gehen durch dasselbe `_held_props()`, nur ist die Basis `_stage_frame()`: Bodenraum, gedreht um `facing` der Animation und bei Blick nach links gespiegelt. Er folgt absichtlich dem Ziel der Drehung und nicht der federnden Figur, sonst rutscht der Tisch beim Umdrehen mit.

**Freie Props und Auftritt:** `Finja3D.set_free_props([(id, Matrix, {Teil: lokal})])` zeichnet Props, die niemand hält, im Bodenraum (Ursprung zwischen den Füßen, ohne ihre Drehung). `set_spawn(scale)` skaliert Finja um die Füße; unter `SPAWN_MIN_SCALE` wird sie gar nicht gezeichnet (`render(..., draw_model=False)` für dieses Bild). Blick und Federn rechnen mit der ungeskalierten Drehung. Beides nutzt das Ball-Intro (`ball_intro.py`, `vpet_app._start_ball_intro`).

**Augen im Profil:** Gesicht und Iris sind Alpha-Masken. Sie schreiben ihre Farbe weich über Alpha-to-Coverage. Das Alpha setzt danach ein eigener Durchgang (`_mask_alpha_pass`) auf 1, überall dort, wo die Maske deckt. Vorher blieb im Profil am Augenrand Alpha 0 unter voller Farbe, weil dahinter kein Kopf mehr liegt. Auf dem Desktop sah man dort durch die Augen hindurch.

Abhängigkeit: `PyOpenGL` (steht in `requirements.txt`).

Messwert (RX 7800 XT, 600×600 px bei 200 % Skalierung): etwa 7 ms pro Bild. Das Laden der Texturen dauert beim Start etwa 2 s.

## Mit Windows starten

Der Schalter *Mit Windows starten* (Einstellungen, *Verhalten*) trägt den VPet unter `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` ein. Das gilt nur für diesen Benutzer auf diesem PC und braucht keine Adminrechte. Gestartet wird ein kleiner lokaler Starter `finja_vpet_autostart.pyw` neben dem `python.exe` des venv. Er wartet bis zu 2 Minuten, bis das Netzlaufwerk verbunden ist, und startet dann `vpet_app.py` ohne Konsolenfenster. Schalter aus: Eintrag und Starter werden wieder entfernt. Code: `autostart.py`.

## License

**MIT** (c) J. Apps — full text: repository root [`LICENSE`](../LICENSE).

## Support & Contact

- **Email:** contact@jappshome.de
- **Website:** [jappshome.de](https://jappshome.de)
- **Support:** [Buy Me a Coffee](https://buymeacoffee.com/J.Apps)
