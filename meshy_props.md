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
| `blanket` | Schlafen: Decke über der liegenden Finja | `soft pastel pink blanket draped over a lying person shape, mound about 1.4 m long, 0.6 m wide, 0.35 m high, hollow underneath, stylized anime, low poly` |

Den Glitch beim Beenden (schwarze Kacheln, OG Shutdown/2) baue ich selbst als Effekt. Dafür braucht es kein Prop.

## 2. Arbeit (ein Prop-Set pro Arbeit in `works.json`)

Im OG trägt Finja einen Schreibtisch herein, setzt sich dahinter und holt das Werkzeug der jeweiligen Arbeit hervor.

| Prop | Für welche Arbeit | Prompt |
|---|---|---|
| `desk` | alle Arbeiten am Tisch | `small cute school desk, pastel pink frame, dark front panel, 1.0 m wide, 0.5 m deep, 0.62 m tall, stylized anime, low poly` |
| `laptop` | Texten, Bugs fixen | `small laptop, open, white with pastel accents, 0.32 m wide, stylized, low poly, screen as separate material` |
| `monitor_keyboard` | Streamen | `desktop monitor with keyboard and small microphone on stand, dark grey, monitor 0.45 m wide, stylized anime, low poly, screen as separate material` |
| `gamepad` | Zocken | `game controller, white and pink, 0.15 m wide, stylized, low poly` |
| `cloth` | Bildschirm putzen | `red cleaning mitten / microfiber cloth, 0.2 m, stylized, low poly` |
| `book_green`, `book_red` | Lernen, Forschen | `hardcover book, open, green cover` / `... red cover`, `0.22 m x 0.3 m, stylized, low poly` |
| `brush`, `scroll` | Kalligraphie | `calligraphy brush 0.22 m` / `paper scroll partly unrolled with ink characters, 0.3 m wide, 1.0 m long` |
| `easel`, `paint_brush` | Malen lernen | `wooden painting easel with blank canvas, 1.3 m tall, stylized` / `small paint brush 0.18 m` |
| `jump_rope` | Seilspringen | `jump rope handles only (two wooden handles, 0.13 m each), stylized, low poly` (das Seil zeichne ich im Code) |

## 3. Essen, Trinken, Geschenk

Pro Shop-Item ein Handprop, mit dem Ursprung in der Mitte des Griffs. Neue Mod-Foods bekommen später ein Feld `prop`.

| Prop | Item | Prompt |
|---|---|---|
| `water` | Wasser | `small water bottle, 0.18 m, clear blue plastic, stylized` |
| `apple` | Apfel | `red apple, 0.08 m, stylized` |
| `coffee` | Kaffee | `coffee mug with steam-free top, white with pink stripe, 0.1 m, stylized` |
| `sushi` | Sushi | `two pieces of salmon nigiri sushi on a small wooden board, 0.15 m, stylized` |
| `pizza` | Super Supreme Pizza | `single pizza slice with toppings, 0.2 m, stylized` |
| `short_ribs` | Pan Fried Short Ribs | `small plate with glazed short ribs, 0.18 m, stylized` |
| `medicine` | Medizin | `small medicine bottle with pills, white and red cross label, 0.08 m, stylized` |
| `gift` | Geschenk | `small wrapped gift box with ribbon bow, pastel pink and white, 0.2 m cube, stylized` |

## 4. Idle-Spielzeug

| Prop | Wofür (OG) | Prompt |
|---|---|---|
| `bubble_wand` | Seifenblasen (IDEL/Bubbles) | `bubble wand with small bottle, pastel, 0.2 m, stylized` (die Blasen mache ich als Effekt) |
| `tennis_racket` + `tennis_ball` | Tennis (IDEL/Tennis) | `tennis racket 0.6 m, white and pink` / `tennis ball 0.065 m` |

## Brauchen kein Meshy (baue ich als Effekt/Sprite)

- Herzchen
- Level-up-Funkeln
- Zzz
- Schweißtropfen und Dampfwölkchen bei Stimmungswechsel
- Seifenblasen
- Musiknoten
- Glitch-Kacheln
