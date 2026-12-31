# Props für Meshy

Requisiten, die Finja für die OG-Animationen braucht. Die Liste ist sortiert nach Wichtigkeit. Die Prompts sind auf Englisch, weil Meshy damit am besten arbeitet.

## Für alle Props gleich

- **Format:** GLB, ohne Rig und ohne Animation. Bewegliche Teile (Türblatt, Kartonklappen) als **eigene Meshes**, damit wir sie im Code drehen können.
- **Maßstab:** echte Meter. Finja ist **1,40 m** groß (mit Ohren). Ein Schreibtisch für sie ist also kleiner als ein echter.
- **Ursprung (Pivot):**
  - Handprops: dort, wo die Hand greift.
  - Möbel: Mitte unten auf dem Boden.
  - Türblatt: an der Scharnierkante.
- **Stil:** passend zu Finja, also Anime/Toon mit weichen Farben. Kein Fotorealismus.
- **Größe:**
  - unter 15k Dreiecke (Handprops unter 3k);
  - eine Textur mit 1024 px (Möbel bis 2048 px);
  - PBR ist ok.
- **Ablage:** `mods/0000_core/props/<name>.glb`. Das Prop-System baue ich noch. Bis dahin sammeln wir nur.

## 1. Start und Beenden

| Prop | Wofür (OG) | Prompt |
|---|---|---|
| `door` | Start: eine Tür geht auf, Finja hüpft heraus (StartUP) | `stylized anime door with frame, pastel pink, simple panel door with round knob, door leaf as separate mesh hinged on the left edge, 1.9 m tall, 0.9 m wide, low poly, clean toon texture` |
| `box` | Beenden: Finja springt in einen Karton und rollt sich ein (Shutdown) | `open cardboard moving box, four top flaps as separate meshes, 0.6 m wide, 0.45 m deep, 0.45 m tall, slightly worn brown cardboard, stylized, low poly` |
| `pillow` | Schlafen (Sleep A/B/C), krank im Bett | `soft rectangular pillow, white with pale pink trim, 0.5 m x 0.35 m, stylized anime, low poly` |
| `blanket` | Schlafen: Decke über der liegenden Finja | `soft pastel pink blanket draped over a lying person shape, mound about 1.4 m long, 0.6 m wide, 0.35 m high, hollow underneath, stylized anime, low poly` Am 23.12.2026 per Skript neu gebaut (Karomuster, Falten) und an Finjas Liegepose in `sleep` angepasst: 0,9 m lang, 0,45 m tief, 0,35 m hoch, vorn bis zum Boden, hinten offen, 30 Bahnen als Teile. Ein neuer Export passt nicht mehr. |
| `blanket_roll` | Schlafen: Decke rollt sich aus | Nicht aus Meshy, sondern per Skript passend zu `blanket` gebaut (eine Rolle in 30 Stufen). |

Den Glitch beim Beenden (schwarze Kacheln, OG Shutdown/2) baue ich selbst als Effekt. Dafür braucht es kein Prop.

## 2. Arbeit (ein Prop-Set pro Arbeit in `works.json`)

Im OG trägt Finja einen Schreibtisch herein, setzt sich dahinter und holt das Werkzeug der jeweiligen Arbeit hervor.

| Prop | Für welche Arbeit | Prompt |
|---|---|---|
| `desk` | alle Arbeiten am Tisch | `small cute school desk, pastel pink frame, dark front panel, 1.0 m wide, 0.5 m deep, 0.62 m tall, stylized anime, low poly` |
| `laptop` | Texten, Bugs fixen | `small laptop, open, white with pastel accents, 0.32 m wide, stylized, low poly, screen as separate material` |
| `monitor_keyboard` | Streamen | `desktop monitor with keyboard and small microphone on stand, dark grey, monitor 0.45 m wide, stylized anime, low poly, screen as separate material` |
| `gamepad` | Zocken | `game controller, white and pink, 0.15 m wide, stylized, low poly` Am 23.12.2026 per Skript neu gebaut (Sticks, Steuerkreuz, bunte Tasten, Pfoten). Der Griff in `props.json` ist auf seine Maße ausgerechnet. Ein neuer Export verliert das. |
| `sponge` | Bildschirm putzen | per Skript gebaut: gelber Schwamm mit grüner Scheuerseite und Poren. Ersetzt seit 31.12.2026 den roten Putzhandschuh `cloth` |
| `paw_print`, `sparkle` | Bildschirm putzen | Nicht aus Meshy, sondern per Skript gebaut. |
| `book_green`, `book_red` | Lernen, Forschen | `hardcover book, open, green cover` / `... red cover`, `0.22 m x 0.3 m, stylized, low poly`. Danach von Hand ergänzt: das Teil `page`, eine lose Seite zum Umblättern (Ursprung am Buchrücken; `parts.page.turn` um z: 172 = rechts, 8 = links, sonst `show` 0). |
| `brush`, `scroll` | Kalligraphie | `calligraphy brush 0.22 m` / `paper scroll partly unrolled with ink characters, 0.3 m wide, 1.0 m long` |
| `scroll_desk`, `inkstone` | Kalligraphie | Nicht aus Meshy, sondern per Skript gebaut: Rolle, die über die Tischkante hängt, mit Zeichen als eigenen Teilen, und ein Tuschestein. |
| `easel`, `paint_brush` | Malen lernen | `wooden painting easel with blank canvas, 1.3 m tall, stylized` / `small paint brush 0.18 m` Danach per Skript ergänzt: das hintere Bein der Staffelei lehnt jetzt an, das Bild (`page`, `paint_…`) und die Farbspitzen (`tip_…`). Ein neuer Export verliert das. |
| `palette` | Malen lernen | Nicht aus Meshy, sondern per Skript gebaut. |
| `jump_rope` | Seilspringen | `jump rope handles only (two wooden handles, 0.13 m each), stylized, low poly` Danach per Skript auf einen Griff gekürzt, den sie in beiden Händen hält. Ein neuer Export verliert das. |
| `rope_arc` | Seilspringen | Nicht aus Meshy, sondern per Skript gebaut (der Seilbogen). |
| `beanbag` | Zocken | Nicht aus Meshy, sondern per Skript gebaut (lila Sitzsack mit Sitzmulde). |
| `lap_blanket` | Zocken | Nicht aus Meshy, sondern per Skript an Finjas Beine im Sitzen angepasst (Kuscheldecke mit Karomuster). |

## 3. Essen, Trinken, Geschenk

Pro Shop-Item ein Handprop, mit dem Ursprung in der Mitte des Griffs. Neue Mod-Foods bekommen später ein Feld `prop`.

| Prop | Item | Prompt |
|---|---|---|
| `water` | Wasser | `small water bottle, 0.18 m, clear blue plastic, stylized` |
| `apple` | Apfel | `red apple, 0.08 m, stylized` |
| `coffee` | Kaffee | `coffee mug with steam-free top, white with pink stripe, 0.1 m, stylized` |
| `sushi` | Sushi | `two pieces of salmon nigiri sushi on a small wooden board, 0.15 m, stylized` |
| `pizza` | Super Supreme Pizza | `single pizza slice with toppings, 0.2 m, stylized` |
| `short_ribs` | Pan Fried Short Ribs | `small plate with glazed short ribs, 0.18 m, stylized` Am 23.12.2026 per Skript neu gebaut (Grillstreifen, Knochen, Salat). Teile: `plate`, `rib_1` bis `rib_3`, dazu Knochen `bone_1` bis `bone_3` und Bissstufen `bite_0` bis `bite_3` für `eat_ribs`. Ein neuer Export verliert das. |
| `medicine` | Medizin | `small medicine bottle with pills, white and red cross label, 0.08 m, stylized` |
| `gift` | Geschenk | `small wrapped gift box with ribbon bow, pastel pink and white, 0.2 m cube, stylized` |

## 4. Idle-Spielzeug

| Prop | Wofür (OG) | Prompt |
|---|---|---|
| `bubble_bottle`, `bubble_wand` | Seifenblasen | per Skript gebaut: offene Flasche mit Taille für die Faust, Stab mit Ring, der in die Öffnung passt. Griffpunkt ist bei beiden der Ursprung (seit 31.12.2026 zwei Props) |
| `bubble` | Seifenblasen | Nicht aus Meshy: zwei Bilder auf Scheiben (Blase und Platzer), per Skript gemalt, durchsichtig |
| `heart` | Herz malen | Nicht aus Meshy: per Skript gebaut, links und rechts gleich, damit es auch gespiegelt passt (nur der Glanzfleck sitzt auf einer Seite) |
| `heart_line` | Herz malen | Nicht aus Meshy: die gemalte Linie in 24 Teilen `line_01` bis `line_24`, die nacheinander am Finger erscheinen |
| `pebble` | Langeweile | Nicht aus Meshy: kleines graues Steinchen, per Skript gebaut |
| `knee_blanket` | Knie umarmen | Nicht aus Meshy: Kuscheldecke in 39 Stufen (`rise_01` bis `rise_10`, `wrap_01` bis `wrap_29`), per Skript an Finjas Hinsetzen angepasst |
| `sparkler` | Neujahr | Nicht aus Meshy: Wunderkerze mit zwei Funkenbildern, per Skript gebaut |
| `rocket` | Neujahr | Nicht aus Meshy: kleine Silvesterrakete mit Flamme, per Skript gebaut |
| `firework` | Neujahr | Nicht aus Meshy: Feuerwerk in Pink, Gold und Blau, je fünf Bilder, per Skript gebaut |
| `tennis_racket` + `tennis_ball` | Tennis (IDEL/Tennis) | `tennis racket 0.6 m, white and pink` / `tennis ball 0.065 m` |

## Brauchen kein Meshy (baue ich als Effekt/Sprite)

- Herzchen
- Level-up-Funkeln
- Zzz
- Schweißtropfen und Dampfwölkchen bei Stimmungswechsel
- Seifenblasen
- Musiknoten
- Glitch-Kacheln
