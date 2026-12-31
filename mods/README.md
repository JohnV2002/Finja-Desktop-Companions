# Mods für Finja v0.10.0

Alles, was Finja hat, kommt aus Mods: ihre 3D-Figur, ihre Animationen, der Shop und die Jobs. Finja selbst ist auch eine Mod (`0000_core`). Eine Mod ist ein Ordner hier unter `mods/` mit einer `mod.json` und Daten-Dateien. Sie enthält **keinen Code**. Du brauchst also kein Python, und eine fremde Mod kann auf deinem PC nichts ausführen.

In den Einstellungen gibt es den Tab **Mods**. Dort siehst du alle Mods und kannst sie an- oder ausschalten. Das wirkt nach einem Neustart. Fehler stehen direkt bei der Mod. Die Figur wählst du im Tab **Pet** unter **3D-Figur**. Sie wechselt sofort.

## Aufbau

```text
mods/
  0000_core/                 Finja selbst (bleibt immer an)
  lisa_snacks/               deine Mod: Ordnername frei wählbar
    mod.json
    shop/foods.json
```

`mod.json`:

```json
{
  "id": "lisa.snacks",
  "name": "Lisas Snacks",
  "version": "1.0.0",
  "author": "Lisa",
  "description": "Mehr Essen im Shop.",
  "load_order": 100,
  "content": {
    "foods": ["shop/foods.json"]
  }
}
```

- `id`: eindeutig, nur `a-z 0-9 _ . -`, am besten `deinname.modname`. Gibt es eine `id` doppelt, gewinnt die zuerst geladene Mod. Die andere wird übersprungen.
- `version`: drei Zahlen, z. B. `1.0.0`.
- `load_order`: Ladereihenfolge, kleiner = früher. Die Standardzahl ist `100`, die Core-Mod hat `0`. Bei gleicher Zahl entscheidet der Ordnername.
- `content`: je Inhaltsart eine Liste von JSON-Dateien. Die Pfade sind relativ zum Mod-Ordner und dürfen nicht aus ihm heraus zeigen.

Jede Inhaltsdatei ist eine **Liste** von Einträgen, und jeder Eintrag hat eine `id`.

## Inhaltsarten

### `characters` – 3D-Figuren

```json
[{ "id": "bob", "name": "Bob", "model": "characters/bob/Bob.glb", "description": "Bob der Fuchs." }]
```

`model` ist eine `.glb`-Datei, relativ zur JSON-Datei. Welche Bones und Shape Keys der VPet nutzt (Finger, Haar-Federn, Blinzeln, Mund A/I/U/E/O, Stimmungen), steht in [render3d/README.md](../render3d/README.md). Was einem Modell fehlt, wird einfach ausgelassen.

`lid_closed` (0.5 bis 1, freiwillig, sonst 1) sagt, bei welchem Blink-Wert die Augen dieses Modells zu sind. Finja hat 0.88: Ganz bei 1 verschwinden ihre Wimpern. Der Wert gilt fürs Blinzeln, Schlafen und für `lids` in Animationen. Ersetzt ein Skin das Modell, gilt wieder 1, bis er selbst einen Wert angibt.

**Rock oder Kleid:** Klappt er beim Hinsetzen hoch, helfen Shape Keys mit Namen wie `ThighUp90_L` und `ThighUp90_R`: So soll die Kleidung aussehen, wenn das Bein um 90° angehoben ist. Mehrere Winkel werden überblendet. Fehlen sie, passiert nichts.

**Wangen:** Damit man ein eigenes Modell in die Wange kneifen kann, braucht es die Shape Keys `Blink_L`, `Blink_R` und `A` und einen Knochen `Head`. Wo die Wangen sitzen, berechnet die App daraus selbst. Fehlt etwas davon, gibt es einfach kein Kneifen.

### `foods` – Shop

```json
[{ "id": "donut", "name": "Donut", "type": "Snack", "price": 12,
   "exp": 4, "strength": 3, "food": 15, "drink": 0, "feeling": 10, "health": -1, "likability": 0 }]
```

`type` ist einer von: `Meal`, `Snack`, `Drink`, `Gift`, `Drug`, `Functional`, `Food`. `price` ist mindestens 0.

Optionale Felder:

| Feld | Bedeutung |
|---|---|
| `prop` | id eines Props (siehe `props`). Finja hält es beim Essen in der Hand, und der Shop zeigt es als Bild. Ein eigenes PNG ist dafür nicht nötig. |
| `icon` | eigenes Shop-Bild (`.png`, `.jpg`, `.webp`, relativ zur JSON-Datei). Ersetzt das gerenderte Prop-Bild. |
| `animation` | eigene Ess-Animation, z. B. `"eat_sushi"`. Ohne Angabe wählt die App nach Typ und Griff: `Drink` → `drink`, `Gift` → `gift`, Prop mit Griff `palm` → `eat_plate`, sonst `eat`. Gibt es die genannte Animation nicht, nimmt sie ebenfalls diese Standardwahl. |

Ohne `prop` und `icon` zeigt der Shop ein Symbol je Typ, und sie isst mit leerer Hand. Die Shop-Bilder werden einmal gezeichnet und unter `cache/shop_icons/` gespeichert. Ändert sich das Prop, wird das Bild neu gezeichnet.

### `props` – Dinge in Finjas Hand

```json
[{ "id": "donut", "name": "Donut", "model": "props/donut.glb", "grip": "fist" }]
```

`model` ist eine `.glb`-Datei ohne Rig, in echten Metern (Finja ist 1,40 m groß) mit Y nach oben. Mehr braucht es nicht: Die App rechnet beim Laden alles Technische selbst um (Knoten-Positionen, Farbraum der Materialfarben) und liest nur Grundfarbe bzw. Grundfarb-Textur. Andere Texturen (Rauheit, Normal) stören nicht, sie werden übersprungen. Wer Platz sparen will, kann sie mit `werkzeuge/prop_slim.py` entfernen; nötig ist das nicht.

`grip` sagt, wie sie es hält:

- `"fist"` (Standard): aufrecht in der Faust, z. B. Flasche, Tasse, Apfel. Prop-Oben zeigt zum Daumen.
- `"palm"`: flach auf der offenen Hand, z. B. Teller, Brett, Buch. Prop-Oben zeigt aus der Handfläche.
- Feinschliff als Objekt: `{"style": "fist", "offset": [x, y, z], "turn": [x, y, z], "scale": 0.7}`. `offset` verschiebt in Metern entlang der Handfläche (x zum Handgelenk, y zum Daumen, z aus der Hand heraus). `turn` dreht das Prop in Grad um seine eigene Mitte. `scale` ändert die Größe (das Geschenk ist z. B. `0.7`).

Das Prop wird automatisch an die Handfläche gelegt: In der Faust liegt seine Mitte, auf der flachen Hand seine Unterseite. Den Ursprung des Modells darfst du also frei setzen.

**Durchsichtig:** Ein Material mit `alphaMode: BLEND` wird durchsichtig gezeichnet, nach allem anderen. Mit der glTF-Erweiterung `KHR_materials_unlit` bleibt es ohne Licht und Schatten, so wie die Seifenblase. Für normale Gegenstände `OPAQUE` nehmen.

**Teile:** Jedes Objekt mit Mesh in der GLB ist ein Teil mit seinem Namen. Eine Animation kann Teile bewegen, drehen, ausblenden oder in die andere Hand geben, z. B. das Sushi-Stück `piece_1` vom Brett nehmen oder den Deckel `lid` eines Geschenks aufklappen. Der Ursprung eines Teils ist sein Drehpunkt, also z. B. die Scharnierkante eines Deckels. Teile sind flach: Bewegst du ein Teil, gehen seine Kinder nicht mit.

### `works` – Arbeit, Lernen, Spielen

```json
[{ "id": "zeichnen", "name": "Zeichnen", "type": "Study", "money_base": 60, "food": 2, "drink": 2,
   "feeling": 2, "time": 40, "bonus": 0.2, "level_limit": 5 }]
```

`type` ist `Work` (bringt Geld), `Study` (bringt EXP) oder `Play` (EXP, hebt die Laune). `time` ist in Minuten (1–1440). `level_limit` ist das Level, ab dem der Job geht (0 = sofort).

Optional: `"animation": "work_laptop"` ist die id einer Animation. Sie läuft, solange Finja daran arbeitet: A beim Anfangen, B als Schleife, C zum Feierabend. Hebst du sie hoch, fängt sie nach dem Landen wieder mit A an. Ohne `animation` steht sie beim Arbeiten nur da.

### `texts` – Oberflächen-Texte und Sprachen

Jeder Text der Oberfläche (Menüs, Einstellungen, Shop, Ladebildschirm, Meldungen, „Über“) kommt aus einer Mod. Finjas eigene stehen in `0000_core/texts/ui.json`, auf Deutsch und Englisch:

```json
[{ "id": "menu.feed", "de": "Kaufen & Füttern …", "en": "Buy & feed …" },
 { "id": "msg.ate", "de": "{name} gegessen ({percent} %)", "en": "Ate {name} ({percent} %)" }]
```

- Jedes Feld außer `id` ist ein Sprachcode aus zwei Kleinbuchstaben (`de`, `en`, `fr`, …), höchstens 2000 Zeichen pro Text.
- `{name}` usw. sind Platzhalter. Die App füllt sie aus; behalte sie in jeder Sprache bei.
- `{pet}` geht in jedem Text und ist der Name, den der Nutzer seinem Pet gegeben hat (Standard: Finja).
- Eine neue Sprache ist eine eigene Mod mit denselben `id`s und z. B. nur `"fr"`. Sie erscheint dann in **Einstellungen → Allgemein → Sprache**. Fehlt einer Sprache ein Text, nimmt die App den deutschen.
- Einzelne Texte ändern geht wie bei allen Einträgen: gleiche `id`, nur das geänderte Feld.
- Fehlt ein Text ganz, zeigt die Oberfläche die `id` (z. B. `menu.feed`) und das Log einmal `VPET-503`. So fällt eine Lücke auf.

Nicht dabei sind Finjas gesprochene Sätze (`pet_dialogue.py`), die Namen im Shop und bei den Jobs (die stehen in `foods`/`works`) und Fehlermeldungen mit Code fürs Log.

### `animations` – Posen und Animationen

Jede Animation hat bis zu drei Phasen wie im OG-VPet: **A** (Anfang, einmal), **B** (Schleife) und **C** (Ende, einmal). Die App startet sie (`play`), lässt B laufen und schaltet bei einem Ereignis auf C, z. B. beim Aufsetzen. Ein- und Ausblenden passiert automatisch. Beispiel: `0000_core/animations/fly.json`. Das ist Finjas Flug von der Wand mit Abrollen beim Landen.

Eine Phase ist entweder ein **Clip aus dem GLB**:

```json
{ "B": { "clip": "Walking", "speed": 1.0, "loop": true } }
```

oder eine Folge von **Schlüsselposen**. Jede Pose nennt nur, was sich ändert, und zwischen den Posen wird weich gerechnet:

```json
[{ "id": "winken", "name": "Winken", "facing": 15, "look": 0.6,
   "phases": { "B": { "duration": 1.0, "keys": [
     { "t": 0.0, "aim": { "LeftArm": [0.6, 0.8, 0.2], "LeftForeArm": [0.2, 1, 0.3] } },
     { "t": 0.5, "aim": { "LeftArm": [0.6, 0.8, 0.2], "LeftForeArm": [0.7, 0.8, 0.2] } } ] } } }]
```

| Feld in einer Pose | Bedeutung |
|---|---|
| `t` | Zeit in Sekunden, aufsteigend |
| `hips` | Hüfte verschieben, `[x, y, z]` in Metern (x = Finjas links, y = oben, z = vorn) |
| `body` | ganzen Körper um die Hüfte drehen, Grad um x/y/z. `[80, 0, 0]` kippt sie nach vorn, flach wie Superman. 360 ist eine ganze Rolle. |
| `turn` | Knochen drehen: `{"Spine01": [10, 0, 0]}`, Grad um die Körperachsen |
| `aim` | Knochen in eine Richtung zeigen lassen: `{"LeftArm": [0, 1, 0]}`. Die Richtung gilt im Körperraum, `[0, 1, 0]` zeigt also immer zum Kopf, egal wie sie liegt. |
| `fingers` | Fingerbeugung 0..1 oder `[links, rechts]` |
| `point` | Zeigefinger strecken, während die anderen gebeugt bleiben: 0..1 oder `[links, rechts]`, z. B. zum Zeigen |
| `lids` | Augen schließen: 0 = normal, 1 = zu (so weit, wie `lid_closed` der Figur es erlaubt). `[links, rechts]` schließt jedes Auge einzeln, z. B. zum Zwinkern. Blinzeln läuft weiter, nur nicht mitten im Zwinkern |
| `mouth` | Mund öffnen: 0 = normal, 1 = weit offen (Shape Key `A`), z. B. zum Abbeißen. Sprechen läuft weiter |
| `eyes` | Augen drehen: `[zur Seite, hoch]`, je -1 bis 1, für Seitenblicke. Seitlich ist + in Blickrichtung. Ohne `eyes` folgen die Augen der Maus (so weit, wie `look` es erlaubt) |
| `pucker` | Mund spitzen: 0 = normal, 1 = ganz (Shape Key `U`), z. B. zum Pusten |
| `size` | Größe der Figur: 1 = normal, 0 = unsichtbar (höchstens 2). Gilt sofort, ohne Einblenden, 0 schaltet um wie `show`, und die Füße bleiben am Boden. `hips` schrumpft mit, Props nicht. So passt Finja durch die Tür und in den Karton. Jede Phase braucht ihre eigenen `size`-Werte |
| `props` | Props in der Hand und auf dem Boden steuern (siehe unten) |

- **Gebaut für Blickrichtung rechts:** Schaut sie nach links, spiegelt die App die Pose automatisch (links ↔ rechts, auch `Schwanz.L…` ↔ `Schwanz.R…`). Eine Animation, in der sie sich nach rechts lehnt, lehnt sich am anderen Rand also nach links. GLB-Clips werden nicht gespiegelt.
- **Beide Seiten auf einmal:** Mit `*` vor dem Knochennamen gilt die Angabe für beide Seiten. `"*Arm"` setzt LeftArm wie angegeben und RightArm gespiegelt.
- **Phasen-Felder:** `duration` (Länge, bei B die Schleifenlänge) und `loop` (Standard: nur B).
- **Animations-Felder:**
  - `facing`: Blickrichtung in Grad, 0 = von vorn, 90 = Seite.
  - `look`: wie stark der Kopf dabei der Maus folgt (0..1).
  - `droop`: lässt die Schweife zusätzlich nach unten hängen (0..1), z. B. beim Hängen an der Decke. Liegt oder krabbelt sie, hängen die Schweife ohnehin, weil das Becken kippt.
  - `hold`: welche Hand was hält, z. B. `{"right": "$item"}` oder `{"left": "pillow"}`. Der Wert ist eine Prop-id oder `"$item"`. `"$item"` ist das, was die App mitgibt, beim Essen also das `prop` des gekauften Artikels. So reicht eine `eat`-Animation für jedes Essen.
  - `stage`: Props, die auf dem Boden stehen, z. B. `{"tisch": "desk", "stuhl": "chair"}`. Die Namen sind frei (klein, `a-z 0-9 _`, nicht `left`/`right`), höchstens 8.
- **Fehlende Knochen:** Knochen, die ein Modell nicht hat, werden übersprungen. Die Namen sind die des Finja-Rigs (Meshy-Namen wie `LeftArm`, `LeftUpLeg`, `Spine02`, `neck`, `Head`).
- **Ändern:** Eine Mod kann eine Animation ganz ersetzen, mit derselben `id` und neuen `phases`. Sie kann auch nur `facing`, `look` oder `droop` ändern.

**Props in Keys:** `props` steuert, was eine Hand hält. „right“ meint immer die Hand auf ihrer Blickseite, auch gespiegelt. Prop-Werte werden nicht gespiegelt, denn das ganze Prop wird mitgespiegelt.

```json
{ "t": 1.2, "props": { "left": {
    "show": 1,
    "move": [0, 0.02, 0], "turn": [0, 0, 20],
    "parts": { "piece_1": { "hand": "right" },
               "lid":     { "turn": [-110, 0, 0] },
               "piece_2": { "show": 0 } } } } }
```

| Feld | Bedeutung |
|---|---|
| `show` | 1 sichtbar, 0 weg (z. B. aufgegessen). Springt ab diesem Key, wird nicht überblendet. |
| `move`, `turn` | ganzes Prop verschieben (Meter, Handflächen-Achsen) bzw. um seine Mitte drehen (Grad); weich wie die Pose |
| `scale` | Größe: 1 = echt, 0 = weg; weich. Damit ploppt ein Prop auf. |
| `parts.<Name>.move`, `.turn` | ein Teil verschieben (Meter, Prop-Achsen) bzw. um seinen Ursprung drehen |
| `parts.<Name>.show` | ein Teil ausblenden, z. B. ein gegessenes Sushi-Stück |
| `parts.<Name>.hand` | Teil in die andere Hand geben (`"left"`/`"right"`) oder zurück ans Prop (`"prop"`). Springt ab diesem Key. |

**Props auf dem Boden (`stage`):** Keys steuern sie unter ihrem Namen, mit denselben Feldern. Nur `move` und `turn` sind anders gemeint: `move` ist der Platz im Raum (Meter; Ursprung zwischen den Füßen, x = Finjas links, y = oben, z = vorn), `turn` dreht um den Ursprung des Props. Der Raum dreht sich mit `facing` mit, und nach links wird alles gespiegelt.

```json
{ "stage": { "tisch": "desk" },
  "phases": { "A": { "keys": [
    { "t": 0,   "props": { "tisch": { "move": [0, 0, 0.35], "turn": [0, 180, 0], "scale": 0 } } },
    { "t": 0.3, "props": { "tisch": { "scale": 0.86 } } } ] } } }
```

Jede Phase fängt neu an: Was in B und C noch stehen soll, braucht dort im ersten Key wieder `move`, `turn` und `scale`. Das Bild ist 1,46 m breit und hoch. Ein Tisch vor ihr passt nur hinein, wenn sie ein Stück nach hinten rückt (`hips`), so wie in `work_laptop`.

Vor dem ersten Key mit `show` oder `hand` gilt der Normalwert, also sichtbar und am Prop. Teile, die ein Prop nicht hat, werden übersprungen. Eine `eat_sushi`-Animation funktioniert deshalb auch mit einem Sushi aus einem Stück, nur bewegen sich dann keine Stücke. Fehlt ein Prop oder ist es kaputt, spielt die Animation mit leerer Hand (VPET-606 im Log).

Diese Animationen spielt die App (alle in `0000_core/animations/`; eine Mod kann jede davon mit derselben `id` ersetzen):

| id | Wann | Phasen |
|---|---|---|
| `fly` | nach dem Klettern, nach dem Loslassen an der Decke und beim seitlichen Werfen | A Abstoßen, B Gleitflug, C Abrollen beim Aufsetzen |
| `raised` | hochgehoben (nur im an den Bildschirm gebundenen Modus) | B Hundepaddeln |
| `ceiling` | ganz oben an der Wand: sie hangelt an der Bildschirmkante weiter | A Greifen, B Hand über Hand mit baumelnden Beinen (drei Griffe: ruhig, strampeln, Füße gekreuzt) |
| `peek` | ab und zu läuft sie an den Rand, versteckt sich dahinter und lugt hervor | A Verstecken, B Hervorlugen (Kopf folgt der Maus), C Rauskommen |
| `startup_door` | beim Start | A eine Tür erscheint und geht auf, Finja lugt hervor und hüpft heraus (`size` 0,62 → 1), B Winken, C die Tür geht zu und verschwindet |
| `startup` | nach dem Ball-Intro, und beim Start, wenn `startup_door` oder die Tür fehlt | A Aufstehen aus der Hocke und Hochspringen, B Winken, C Arm runter |
| `shutdown` | beim Beenden; danach geht das Fenster zu (spätestens nach 8 s) | A Arm hoch, B Winken, C neben ihr klappt ein Karton auf, sie macht Platz, freut sich und springt im Bogen hinein, winkt noch mal, duckt sich, die Klappen gehen zu und er verschwindet. Endet mit `size` 0 |
| `sleep` | Schlafen (müde oder Schlafenszeit) | A gähnt, kniet sich hin, legt sich aufs Kissen, dann rollt sich die Decke von den Füßen zu den Schultern aus; B schläft auf der Seite und atmet ruhig (4 s); C Decke rollt zurück, sie steht auf. Die Decke ist an genau diese Liegepose angepasst |
| `pet_head` | Klick ins obere Drittel, während sie steht | A Ducken, B Wiegen (jeder Klick verlängert), C zurück |
| `pet_body` | Klick weiter unten | A Verlegen wegdrehen, B Zappeln, C zurück |
| `pinch_left`, `pinch_right` | Ziehen an der linken/rechten Wange (Finjas Sicht, wenn sie nach rechts schaut) | A Arme hoch, B Zappeln (solange man festhält), C Wange reiben |
| `yawn`, `squat`, `sit`, `think`, `meow` | Idle-Gesten statt nur Stehen (30 %, Auswahl nach Stimmung) | je A/B/C, `yawn` nur A; `sit` setzt sich auf den Boden, `squat` hockt mit den Händen auf den Knien |
| `bored` | Idle-Geste, vor allem wenn ihr langweilig ist (nie glücklich, krank oder müde); dann sagt sie manchmal etwas dazu (`BORED_LINE_CHANCE`) | A Kopf senken, B tief seufzen, Arme baumeln lassen, ein Steinchen wegkicken und ihm nachschauen, noch mal seufzen (9,7 s, läuft immer genau einmal ganz), C |
| `newyear` | Einmal im Jahr: genau um Mitternacht zum 1. Januar, sonst beim nächsten Mal, wenn sie bis zum 3. Januar läuft und Zeit hat (`NEWYEAR_DAYS`, gemerkt in der Einstellung `newyear_seen`); dazu ein Neujahrsgruß | A Wunderkerze hochnehmen, B anzünden, Kreise malen, zwei Raketen bestaunen, beim großen Feuerwerk jubeln, winken und zwinkern (12 s, läuft immer genau einmal ganz), C |
| `hug_knees` | Idle-Geste: Knie umarmen (vor allem, wenn sie traurig, müde oder krank ist, selten glücklich); manchmal sagt sie etwas dazu (`HUG_KNEES_LINE_CHANCE`) | A Kuscheldecke hochziehen, hinplumpsen, Arme um die Knie legen, B wiegen, mit geschlossenen Augen auf die Knie kuscheln, hochschauen, mit den Füßen wippen (10 s, läuft immer genau einmal ganz), C aufstehen, die Decke gleitet herunter. Die Decke ist an genau diese Bewegung angepasst |
| `look_around` | Idle-Geste: neugierig umschauen (öfter, wenn ihr langweilig ist; nie krank oder müde) | A Ohren spitzen, B Hand an die Stirn und Ausschau halten, zur anderen Seite beugen, Finger ans Kinn mit Seitenblick (8,8 s, läuft immer genau einmal ganz), C |
| `heart` | Idle-Geste, vor allem wenn sie glücklich ist (nie gelangweilt, krank oder müde), und manchmal beim Streicheln mit voller Stimmung (`HEART_PET_CHANCE`) | A Finger heben, B Herz in die Luft malen, zwinkern, das Herz anstupsen, es zerplatzt in kleine Herzen (6,4 s, läuft immer genau einmal ganz), C Arm runter |
| `bubbles` | Idle-Geste: Seifenblasen (öfter, wenn ihr langweilig ist; nie krank oder müde) | A Fläschchen holen und eintauchen, B vier kleine Blasen pusten, zuschauen, noch mal eintauchen, eine große Blase, die vor ihrer Nase platzt (11 s, läuft immer genau einmal ganz), C Stab zurückstecken |
| `say_self`, `say_shining`, `say_shy` | sie spricht, während sie steht: normal, gut gelaunt, traurig/krank/müde | A Hände hoch, B Mitreden (so lange die Stimme läuft), C zurück |
| `say_serious` | sie spricht, während sie steht: manchmal bei normaler Laune, öfter bei Langeweile (`SAY_SERIOUS_CHANCE`) | A Arme verschränken, B nicken, skeptisch zur Seite schauen und mit den Fingern trommeln, mit geschlossenen Augen den Kopf schütteln (5 s, so lange die Stimme läuft), C Arme wieder öffnen |
| `hungry`, `thirsty` | sie meckert über Hunger bzw. Durst (müde: `yawn`) | A, B Bauch halten / Kehle, C |
| `mood_up`, `mood_down` | die Stimmung wird besser bzw. schlechter | `mood_up` A/C, `mood_down` A/B/C |
| `levelup` | neues Level | A Arme hoch, B Jubeln, C |
| `dance` | es läuft länger Musik (Einstellung „Finja tanzt, wenn Musik läuft“) | A, B Tanzen (so lange die Musik läuft, höchstens 40 s), C |
| `crawl` | manche kurzen Spaziergänge (8 %) | A Hinknien, B Krabbeln (die App bewegt sie), C Aufstehen |
| `raised_still` | hochgehoben, die Maus steht still | B ruhig hängen |
| `eat` | nach dem Kaufen, Prop mit Griff `fist` (Apfel) | A zum Mund, B abbeißen, C aufgegessen, Arm runter |
| `drink` | nach dem Kaufen, Typ `Drink` (Wasser, Kaffee) und Medizin | A ansetzen, B schräg trinken (Kopf in den Nacken), C absetzen, dann weg |
| `eat_plate` | nach dem Kaufen, Prop mit Griff `palm` (Pizza) | links Teller, rechts Bissen zum Mund |
| `eat_sushi` | Sushi (`"animation"` im Shop-Eintrag) | wie `eat_plate`, aber B nimmt erst `piece_1`, dann `piece_2` vom Brett in die rechte Hand und isst sie nacheinander |
| `eat_bowl` | Mapo Tofu; passt für jede Schüssel mit einem Teil `spoon` | links Schüssel, rechts `spoon`: zwei Löffel nacheinander |
| `eat_ribs` | Short Ribs | links Teller, rechts nimmt sie eine Rippe nach der anderen am Knochen und nagt sie ab (11,6 s). In der Hand zeigen die Teile `bite_0` (ganz) bis `bite_3` (nur noch Knochen) den Stand, danach liegt `bone_1` bis `bone_3` auf dem Teller. |
| `work_laptop` | Job Texten (`"animation"` in `works.json`); passt für jede Arbeit am Laptop | A auf den Stuhl hüpfen, Tisch und Laptop ploppen auf, B tippen, kurz überlegen, Enter (so lange sie arbeitet), C strecken, abräumen, aufstehen |
| `work_bugfix` | Job Bugs fixen | A und C wie `work_laptop`, B: tippen, nah an den Bildschirm, Schreck, Haare raufen, grübeln, Idee, schnell tippen, Enter, Jubel (10,7 s) |
| `work_stream` | Job Streamen | A und C wie `work_laptop`, aber mit `monitor_keyboard`; B: winken, Chat lesen, erzählen, lachen, neuer Follower, Hände zum Danke zusammen (12,6 s) |
| `work_research` | Job Forschen | A und C wie `work_laptop`, aber mit `book_red`; B: mit dem Finger lesen, umblättern, grübeln, Geistesblitz, schnell weiterlesen, Jubel (12,7 s) |
| `work_study` | Job Lernen | `book_green` steht aufrecht auf dem Tisch; B: lesen, umblättern, auswendig aufsagen, einnicken, hochschrecken (13,1 s) |
| `work_calligraphy` | Job Kalligraphie | Pinsel in der Hand, Schriftrolle hängt über die Tischkante; B: Herz malen, Rolle weiterziehen, 山 schreiben, Tusche holen, überlegen, Fuchs malen, stolz bewundern (13,25 s). Die Zeichen sind Teile der Rolle und wandern mit. |
| `work_paint` | Job Malen lernen | steht an der Staffelei, Pinsel und Palette in den Händen; B: Himmel, Hügel, Sonne und Fuchs malen, vor jeder Farbe eintunken, sich freuen, dann wirbelt die Staffelei herum und das Blatt ist wieder leer (15 s). Das Bild besteht aus Teilen der Staffelei, die nacheinander sichtbar werden; für den Wirbel steht dieselbe Staffelei ein zweites Mal in `stage` (`whirl`). |
| `work_clean` | Job Bildschirm putzen | steht vor dem Bildschirm und schaut dich an; B: tappt mit der freien Hand drei Pfotenabdrücke auf die Scheibe, erschrickt, wischt sie mit dem Putzhandschuh weg, es funkelt, sie hüpft vor Freude (12 s). Abdrücke (`paw_print`) und Sterne (`sparkle`) stehen in `stage` und erscheinen über `scale`. |
| `work_rope` | Job Seilspringen | hält in jeder Hand einen Griff; B: sechs ruhige und vier schnelle Sprünge auf einem Bein, dann bleibt der Fuß im Seil hängen, sie schüttelt den Kopf, hüpft drüber und fängt neu an (9 s). Das Seil ist ein fester Bogen (`rope_arc`), dessen Ursprung die Drehachse zwischen den Händen ist: `turn` lässt ihn kreisen, `move` folgt den Griffen. Weil `turn` höchstens ±1080° kann, wechseln sich drei Bögen ab (`rope1` bis `rope3`). |
| `work_game` | Job Zocken | plumpst mit Kuscheldecke in den Sitzsack und zockt; B: legt sich in die Kurven, drückt wild, verliert, schüttelt den Kopf, spielt Revanche und jubelt (12 s). Der Controller hängt an der rechten Hand, die linke Haltung ist passend dazu ausgerechnet. Die Decke (`lap_blanket`) folgt Hüfte und Oberschenkeln und verdeckt den Rock, der im Sitzen hochrutscht. |
| `gift` | nach dem Kaufen, Typ `Gift` | Geschenk hochhalten, Deckel `lid` klappt auf und bleibt offen, wegstecken |

Essens-Animationen ohne eigenen Eintrag in `FOOD_LOOP_S` (`vpet_app.py`) spielen B genau **einmal**. Wer Bissen für Bissen baut, rollt B deshalb aus (zwei Bissen = B doppelt so lang) statt es zu wiederholen. Teile, die das Prop nicht hat, werden übersprungen: Ein Geschenk ohne `lid` geht einfach nicht auf.

Rennen ist keine Mod-Animation: Dafür nimmt die App den Clip `Running` aus dem GLB der Figur. Hat ein Modell ihn nicht, geht sie eben.

Jede andere Animation, die eine Mod mitbringt, kann die App als „Szene“ abspielen (`_play_scene` in `vpet_app.py`). Neue Idle-Gesten kommen über `IDLE_ANIMATIONS` dazu; als Daten in der Mod geht das noch nicht.

Wo die Hände bei `ceiling` sind, zählt: Die App hängt das Bild so an die Bildschirmkante, dass oben 3 % über den Rand ragen (`CEILING_GRIP_SHARE`). Eine eigene Decken-Animation sollte die Hände deshalb oben im Bild haben, etwa 1,40 m über ihren Füßen. Bei `peek` steht ihre Körpermitte 0,15 m hinter dem Rand (`PEEK_EDGE_M`).

## Ändern und Entfernen

Eine spätere Mod kann Einträge anderer Mods ändern. Dafür gibst du dieselbe `id` an und nur die Felder, die sich ändern sollen:

```json
[{ "id": "apfel", "price": 7 },
 { "id": "medizin", "remove": true },
 { "id": "finja", "model": "Finja-Sommer.glb" }]
```

Der letzte Eintrag ist ein Skin: Finja bekommt ein anderes Modell, Name und Rest bleiben gleich. Neue Einträge brauchen alle Pflichtfelder.

## Fehler

Eine Mod mit Fehlern wird **ganz** übersprungen, nicht nur halb geladen. Die App läuft mit den anderen Mods weiter. Der Fehler steht im Tab **Mods** und im Log als `VPET-503`, mit Datei und Eintrag, z. B. `foods.json[0]: unbekannte Felder ['prize']`. Unbekannte Felder sind Absicht ein Fehler: So fallen Tippfehler sofort auf.

Bekannt: Der Spielstand merkt sich die Essens-Abklingzeit über den **Namen** des Artikels. Benennst du einen Artikel um, beginnt seine Abklingzeit neu.

## Mitgelieferte Props

In `0000_core/props.json` stehen 48 Props: Essen und Trinken (`water`, `apple`, `coffee`, `sushi`, `mapo_tofu`, `pizza`, `short_ribs`, `medicine`, `gift`), Arbeitszeug (`desk`, `chair`, `beanbag`, `lap_blanket`, `laptop`, `monitor_keyboard`, `gamepad`, `sponge`, `paw_print`, `sparkle`, `book_green`, `book_red`, `brush`, `scroll`, `scroll_desk`, `inkstone`, `easel`, `paint_brush`, `palette`, `jump_rope` (ein Griff), `rope_arc`) sowie `door`, `box`, `pillow`, `blanket`, `blanket_roll`, `knee_blanket`, `bubble_bottle`, `bubble_wand`, `bubble`, `heart`, `heart_line`, `pebble`, `sparkler`, `rocket`, `firework`, `tennis_racket`, `tennis_ball` und `j_apps_capsule` (der Ball fürs Intro). Teile: bei `door` das Türblatt `door_leaf` (Scharnier links), bei `box` die Klappen `flap_front`, `flap_back`, `flap_left` und `flap_right`, bei `sushi` `board`, `piece_1` und `piece_2`, bei `mapo_tofu` `bowl` und `spoon`, bei `short_ribs` `plate`, `rib_1` bis `rib_3`, die leeren Knochen `bone_1` bis `bone_3` und die Bissstufen `bite_0` bis `bite_3` (stecken in Ruhe unsichtbar in den Rippen), bei `gift` `box` und `lid` (Scharnier hinten), bei `scroll_desk` `paper`, `glyph_heart`, `glyph_mountain` und `glyph_fox` (alle spiegelgleich, weil Finja nach links gespiegelt wird), bei `easel` `page` und die Bildschichten `paint_sky1` bis `paint_sky3`, `paint_hill`, `paint_sun`, `paint_fox`, `paint_face`, bei `paint_brush` die Farbspitzen `tip_blue`, `tip_green`, `tip_yellow`, `tip_orange` und `tip_white` (immer nur eine zeigen), bei `bubble_bottle` `bottle` und bei `bubble_wand` `wand`, bei `bubble` die heile Blase `bubble` und der Platzer `pop`, bei `heart_line` die gemalte Linie Stück für Stück (`line_01` bis `line_24`), bei `sparkler` `stick` und die zwei Funkenbilder `spark_a` und `spark_b` (drehen sich gegeneinander), bei `rocket` `rocket`, `stripe` und `flame`, bei `firework` die Bilder `pink_1` bis `pink_5`, `gold_1` bis `gold_5` und `blue_1` bis `blue_5` (immer nur eins zeigen), bei `blanket` die Bahnen `strip_01` (Füße) bis `strip_30` (Schultern), bei `blanket_roll` die Rolle in 30 Stufen `roll_01` bis `roll_30` (immer nur eine zeigen), bei `knee_blanket` die Decke in Stufen, beim Hochziehen `rise_01` bis `rise_10` und beim Hinsetzen `wrap_01` (steht) bis `wrap_29` (sitzt, immer nur eine zeigen), beim Ball `bottom` und `top` (Scharnier hinten am Äquator). Benutzt werden die Essens-Props, der Ball, beim Start `door`, beim Beenden `box`, für die Seifenblasen `bubble_wand` und `bubble`, fürs gemalte Herz `heart` und `heart_line`, bei Langeweile `pebble`, beim Knieumarmen `knee_blanket`, an Neujahr `sparkler`, `rocket` und `firework`, zum Schlafen `pillow`, `blanket` und `blanket_roll` und für die Jobs Texten, Bugs fixen, Streamen, Forschen, Lernen, Kalligraphie, Malen lernen, Bildschirm putzen, Seilspringen und Zocken `desk`, `chair`, `laptop`, `monitor_keyboard`, `book_red`, `book_green`, `brush`, `scroll_desk`, `inkstone`, `easel`, `paint_brush`, `palette`, `sponge`, `paw_print`, `sparkle`, `jump_rope`, `rope_arc`, `gamepad`, `beanbag` und `lap_blanket`. Für die anderen Jobs, Start und Idle fehlen noch die Animationen.

**Easter Egg:** Ganz selten (1 zu 2000 pro Start, `ball_intro.CHANCE`) beginnt der Start anders: Eine Sprechblase ruft „Finja, dein Auftritt!“ (Text `intro.call`), `j_apps_capsule` fliegt vom Bildschirmrand in die Mitte, springt auf, wackelt, klappt auf, und Finja wächst mit einem Lichtblitz heraus und winkt. Zum Ansehen: Debug an (Taste **D**), dann **B**. Eine Mod kann den Ball ersetzen (gleiche Prop-id); hat er kein Teil `top`, schrumpft er nur, statt aufzuklappen. Fehlt das Prop ganz, gibt es das Intro nicht.

## Kommt noch

Bewegungen als Daten (wann sie an die Wand geht, abfliegt, an die Decke geht oder sich versteckt; heute stehen Chancen und Tempo als Konstanten in `vpet_app.py`), Krabbeln, die Idle-Gesten wie „Hände vorn“ als Mod-Animationen, Sprechblasen-Texte, Animationen für die übrigen Arbeits- und Start-Props (Staffelei, Tür, Karton).

## License

**MIT** (c) J. Apps — full text: repository root [`LICENSE`](../LICENSE).

## Support & Contact

- **Email:** contact@jappshome.de
- **Website:** [jappshome.de](https://jappshome.de)
- **Support:** [Buy Me a Coffee](https://buymeacoffee.com/J.Apps)
