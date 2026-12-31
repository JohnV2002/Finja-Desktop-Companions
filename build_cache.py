"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  build_cache
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Baut den 2D-Sprite-Cache (cache/*.png + cache_manifest.json) aus den Einzelbildern in Model/.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Baut den 2D-Sprite-Cache (cache/*.png + cache_manifest.json) aus den Einzelbildern in Model/.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import sys
import os
import re
import json
import logging
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPixmap, QPainter
from PySide6.QtCore import QSize, Qt

from exceptions import CacheBuildError, report_error

logger = logging.getLogger("cache.builder")

# --- Konfiguration ---
MODEL_ORDNER = "Model"
CACHE_ORDNER = "Cache"
MANIFEST_DATEI = os.path.join(CACHE_ORDNER, "cache_manifest.json")

# -------------------------------------------------------------
# SMART A/B/C ERKENNUNG
# -------------------------------------------------------------

def detect_segment_type(folder_name: str):
    """Erkennt automatisch A-, B- oder C-Animationen."""
    f = folder_name.lower()

    # A = Start/Oneshot
    # NEU: Auch Ordner "1" als Typ "A" erkennen
    if re.match(r"^a[_\d-]*", f) or f == "1":
        return "A"

    # C = Stop/Oneshot
    # NEU: Auch Ordner "3" als Typ "C" erkennen
    if re.match(r"^c[_\d-]*", f) or f == "3":
        return "C"

    # B = Loop
    # NEU: Auch Ordner "2" als Typ "B" erkennen
    if re.match(r"^b[_\d-]*", f) or f == "2":
        return "B"

    return None


def get_animation_type(anim_key: str, folder_name: str):
    """Bestimme Animationstyp aus A/B/C Segment und Kategorie."""
    

    # Teile anhand von "." auf: ['Move', 'climb', 'top', 'right', 'B_Nomal']
    parts = anim_key.split('.')

    if len(parts) < 2:
        # Fallback (sollte dank neuer Logik seltener sein)
        seg = detect_segment_type(folder_name)
        category = "idle" # Standard
        if "walk" in anim_key.lower():
            category = "walk"
        elif "move" in anim_key.lower():
            category = "walk" 
        elif "sleep" in anim_key.lower():
            category = "sleep"
        elif "work" in anim_key.lower():
            category = "work"
        elif "eat" in anim_key.lower():
            category = "eat"
        elif "play" in anim_key.lower():
            category = "play"
        else:
            category = "idle"

        segment_type = "loop" # Standard, wenn kein A/B/C
        if seg == "A" or seg == "C":
            segment_type = "oneshot"
        elif seg == "B":
            segment_type = "loop"
        return f"{category}_{segment_type}"

    # Neue Logik: Erste Komponente ist Kategorie, zweite ist Aktion
    # z.B. "Move.climb.top.right" -> category="Move", action="climb"
    category = parts[0].lower()
    action = parts[1].lower() if len(parts) > 1 else ""

    # Kategorien in VPet-Standard umwandeln (basierend auf bekannter Struktur)
    cat_map = {
        "idel": "idle", # NEU: 'Idel' (mit e) explizit als idle
        "idle": "idle",
        "default": "idle", # Default ist auch idle
        "move": "walk",  # 'Move' wird als Basis für 'walk'/'climb'/etc. behandelt
        "walk": "walk",
        "sleep": "sleep",
        "work": "work",
        "eat": "eat",
        "drink": "eat", # Drink ist wie Eat
        "play": "play",
        "sit": "sit",
        "state": "idle", # State ist oft idle
        "startup": "idle", # Startup wird separat behandelt
        "shutdown": "idle", # Shutdown wird separat behandelt
        "stand": "idle", # Stand kann als Idle betrachtet werden
        "interact": "interact", # Interaktionen
        "touch": "interact", # Berührungen
        "click": "interact", # Klicks
        "speak": "speak", # Sprechblasen, wenn vorhanden
        "say": "speak", # Sprechblasen, wenn vorhanden
    }
    final_category = cat_map.get(category, "idle") # Fallback auf "idle"

    # NEUER FILTER (basierend auf deinem Brainstorming):
    # Stuft 'Move'-Aktionen korrekt ein, anstatt sie alle 'walk' zu nennen.
    if final_category == "walk": # (Kommt von "move" oder "walk" Ordnern)
        if "walk" in action or "crawl" in action:
            final_category = "walk" # Bleibt 'walk'
        elif "climb" in action:
            final_category = "climb" # NEU
        elif "fall" in action:
            final_category = "fall" # NEU
        elif "fly" in action: # Für deine "Superman"-Idee
            final_category = "fly" # NEU
        else:
            # z.B. Move.A_Nomal (unbekannte Aktion) -> Sicherer Fallback
            final_category = "idle" 

    # Segment-Typ bestimmen (A/B/C oder 1/2/3)
    seg = detect_segment_type(folder_name)
    if seg == "A" or seg == "C":
        segment_type = "oneshot"
    elif seg == "B":
        segment_type = "loop"
    else:
        # Kein A/B/C im *Ordnernamen* gefunden.
        # Prüfe, ob A/B/C Teil des *anim_key* ist (z.B. Move.walk.left.A_Nomal)
        last_part_key = parts[-1].lower()
        seg_from_key = detect_segment_type(last_part_key)

        if seg_from_key == "A" or seg_from_key == "C":
            segment_type = "oneshot"
        elif seg_from_key == "B":
            segment_type = "loop"
        else:
             # Standard ist Loop, wenn nichts anderes erkannt wird
            segment_type = "loop"


    return f"{final_category}_{segment_type}"


# -------------------------------------------------------------
# HILFSFUNKTIONEN
# -------------------------------------------------------------

def find_frame_number(filename):
    """Extract frame numbers like _000_125.png → 000"""
    # Findet alle Zahlen
    numbers = re.findall(r'(\d+)', filename)
    if not numbers:
        return None
    # Nimmt die letzte Zahl, wenn es nur eine gibt (z.B. frame1.png)
    # Nimmt die vorletzte Zahl, wenn es mehrere gibt (z.B. anim_000_125.png -> 000)
    # Dies ist eine Heuristik, die für VPet-Strukturen gut funktioniert
    return numbers[-1] if len(numbers) == 1 else numbers[-2]


# -------------------------------------------------------------
# CACHE BUILDER
# -------------------------------------------------------------

def build_animation_cache():
    logger.info("Starte Cache-Build... Lese aus '%s'...", MODEL_ORDNER)

    if not os.path.exists(CACHE_ORDNER):
        os.makedirs(CACHE_ORDNER)
        logger.info("Cache-Ordner erstellt: '%s'", CACHE_ORDNER)

    manifest = {}
    
    # Hinzugefügte App-Instanz, da QPixmap sie benötigt
    app_instance = QApplication.instance() or QApplication(sys.argv)

    for root, dirs, files in os.walk(MODEL_ORDNER):
        png_files = [f for f in files if f.lower().endswith('.png')]

        # Nur Ordner ohne Unterordner sind Animationen
        if not dirs and png_files:
            logger.info("--- Verarbeite Ordner: %s", root)

            # Frames sortieren
            frame_list = []
            for f in png_files:
                frame_num_str = find_frame_number(f)
                if frame_num_str:
                    try:
                        frame_list.append((f, int(frame_num_str)))
                    except ValueError as cause:
                        report_error(CacheBuildError("Framenummer nicht lesbar.", module="cache.builder",
                                                     cause=cause, frame=f), level=logging.WARNING)
                else:
                    report_error(CacheBuildError("Keine Framenummer im Dateinamen.", module="cache.builder",
                                                 frame=f), level=logging.WARNING)

            if not frame_list:
                logger.info("Keine nummerierten PNGs -> uebersprungen")
                continue

            frame_list.sort(key=lambda x: x[1])
            sorted_files = [f for f, _ in frame_list]
            frame_count = len(sorted_files)

            # Lade alle Frames
            pixmaps = []
            max_w = max_h = 0

            for f in sorted_files:
                pm = QPixmap(os.path.join(root, f))
                if pm.isNull():
                    report_error(CacheBuildError("Frame konnte nicht geladen werden.", module="cache.builder",
                                                 frame=f), level=logging.WARNING)
                    continue
                pixmaps.append(pm)
                max_w = max(max_w, pm.width())
                max_h = max(max_h, pm.height())

            if not pixmaps:
                logger.info("Keine Bilder geladen -> uebersprungen")
                continue

            rel_path = os.path.relpath(root, MODEL_ORDNER)
            anim_key = rel_path.replace(os.sep, ".")
            folder_name = os.path.basename(root) # NEU: Gebe den Ordnernamen weiter

            logger.info("%s: %d Frames, Groesse: %dx%d", anim_key, frame_count, max_w, max_h)

            # Sprite Sheet erstellen
            spritesheet_path = os.path.join(CACHE_ORDNER, f"{anim_key}.png")
            
            # QPixmap braucht eine App-Instanz
            try:
                sheet = QPixmap(max_w * frame_count, max_h)
                sheet.fill(Qt.GlobalColor.transparent)

                painter = QPainter(sheet)
                for i, pm in enumerate(pixmaps):
                    # Zentriere das Frame vertikal im Spritesheet
                    painter.drawPixmap(i * max_w, (max_h - pm.height()) // 2, pm)
                painter.end()

                if not sheet.save(spritesheet_path, "PNG"):
                    report_error(CacheBuildError(
                        "Spritesheet konnte nicht gespeichert werden.",
                        module="cache.builder",
                        spritesheet=spritesheet_path,
                    ))
                    continue
            except Exception as e:
                report_error(CacheBuildError(
                    "Spritesheet konnte nicht erzeugt werden.",
                    module="cache.builder",
                    cause=e,
                    animation=anim_key,
                ))
                continue


            # Automatische Erkennung A/B/C
            # KORREKTUR: Übergebe den anim_key (mit Punkten) und den Ordnernamen
            anim_type = get_animation_type(anim_key, folder_name)

            # Eintrag speichern
            manifest[anim_key] = {
                "type": anim_type,
                "frames": frame_count,
                "frame_width": max_w,
                "frame_height": max_h,
                "spritesheet_path": spritesheet_path
            }

            logger.info(">>> %s gespeichert als '%s'", anim_key, anim_type)

    # Manifest speichern
    with open(MANIFEST_DATEI, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=4, ensure_ascii=False)

    logger.info("Cache-Build abgeschlossen: %d Animationen, Manifest unter %s", len(manifest), MANIFEST_DATEI)


# -------------------------------------------------------------
# MAIN
# -------------------------------------------------------------

if __name__ == "__main__":
    # QApplication ist für QPixmap zwingend erforderlich
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    app = QApplication(sys.argv)
    build_animation_cache()
    logger.info("Cache-Build beendet.")
    app.quit() # Beendet die App nach dem Build
