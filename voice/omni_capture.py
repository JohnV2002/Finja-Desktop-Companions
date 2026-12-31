"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  voice.omni_capture
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Wiederverwendbare Aktive-Fenster-Capture (Modul fuer omni_service.py).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Wiederverwendbare Aktive-Fenster-Capture (Modul fuer omni_service.py).

Portiert aus finja-omni-test/capture.py (dort bereits gegen echten Betrieb
getestet -- siehe ROADMAP.md Abschnitt B/B2). Liefert pro Aufruf das
fokussierte Fenster als PIL-Image + Metadaten (Titel, content-Typ, Vollbild,
Chrome-Crop).

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""
from PIL import Image
import pygetwindow as gw

import app_info

BROWSER_TITLE_HINTS = ["google chrome", "mozilla firefox", "microsoft edge",
                       "brave", "opera", "chromium", "vivaldi"]
BROWSER_TOP_CROP = 130

VIDEO_TITLE_HINTS = ["youtube", "aniworld", "crunchyroll", "netflix", "twitch",
                     "wakanim", "vimeo", "- vlc", "mpv", "dailymotion", "disney+"]
IDE_TITLE_HINTS   = ["visual studio", "antigravity ide", "pycharm", "intellij",
                     "vs code", "vscode", "- code -", "sublime", "neovim"]

# Finjas eigenes Fenster (vpet_app.py: Titel = app_info.APP_NAME) laeuft
# bei manchen Setups auf einem eigenen virtuellen Stream-Monitor (Greenscreen-
# Box in OBS). Wird das kurz aktiv (z.B. Klick/Rechtsklick auf Finja), soll
# Omni sich nicht selbst zusehen -- gleiche Idee wie die VAD-Stummschaltung
# waehrend TTS-Wiedergabe, nur fuers Sehen statt Hoeren.
# Genau der Titel, nicht "enthaelt": ein Browser-Tab mit dem App-Namen (Store-Seite) ist nicht Finja.
SELF_WINDOW_TITLES = {app_info.APP_NAME.casefold()}


def is_own_window(title):
    return (title or "").strip().casefold() in SELF_WINDOW_TITLES


def classify(title):
    t = (title or "").lower()
    if any(h in t for h in VIDEO_TITLE_HINTS):
        return "video"
    if any(h in t for h in IDE_TITLE_HINTS):
        return "ide"
    return "other"


def is_browser(title):
    t = (title or "").lower()
    return any(h in t for h in BROWSER_TITLE_HINTS)


def app_from_title(title):
    if not title:
        return "?"
    parts = [p.strip() for p in title.split(" - ")]
    return parts[-1] if len(parts) > 1 else title.strip()


def _monitor_for_window(sct, win):
    """Findet den PHYSISCHEN Monitor, auf dem das Fenster (ueberwiegend) sitzt.

    Wichtig bei Mehrschirm-Setups mit unterschiedlichen Aufloesungen (z.B.
    Laptop 15,6" 1080p + 2x 27" QHD am PC): vorher war hier fest sct.monitors[1]
    verdrahtet, egal auf welchem Schirm das Fenster tatsaechlich lief. Dadurch
    wurde die Region gegen die Grenzen des FALSCHEN Monitors geclampt -> Crop
    landete irgendwo auf einem beliebigen Bildausschnitt (Symptom: "nur noch
    Haare"), und die Vollbild-Erkennung verglich gegen die falsche Aufloesung.
    """
    monitors = sct.monitors[1:] or [sct.monitors[0]]
    if not win:
        return monitors[0]
    wx = int(win.left) + int(win.width) // 2
    wy = int(win.top) + int(win.height) // 2
    for mon in monitors:
        if (mon["left"] <= wx < mon["left"] + mon["width"]
                and mon["top"] <= wy < mon["top"] + mon["height"]):
            return mon
    return monitors[0]


def grab_active(sct):
    """Greift das aktive Fenster. Liefert dict:
       image (PIL), title, app, content, fullscreen, wants_fullscreen.
    """
    try:
        win = gw.getActiveWindow()
    except (gw.PyGetWindowException, OSError):
        win = None      # kein greifbares aktives Fenster (Sperrbildschirm, UAC): ganzer Bildschirm; der Rest
                        # (unerwartete Fehler) geht an omni_service, das ihn als VPET-Code meldet
    title = (getattr(win, "title", "") or "").strip()

    if is_own_window(title):
        return {"image": None, "title": title, "app": app_from_title(title),
                "content": "other", "fullscreen": False, "wants_fullscreen": False,
                "is_own_window": True}

    full = _monitor_for_window(sct, win)

    if win and win.width > 0 and win.height > 0:
        mon_right = full["left"] + full["width"]
        mon_bottom = full["top"] + full["height"]
        top = max(int(win.top), full["top"])
        left = max(int(win.left), full["left"])
        region = {
            "top": top, "left": left,
            "width": min(int(win.left) + int(win.width), mon_right) - left,
            "height": min(int(win.top) + int(win.height), mon_bottom) - top,
        }
        if region["width"] <= 0 or region["height"] <= 0:
            region = dict(full)
    else:
        region = dict(full)

    content = classify(title)
    # Vollbild VOR dem Crop bestimmen
    fullscreen = (region["height"] >= full["height"] - 5 and
                  region["width"] >= full["width"] - 5)
    wants_fullscreen = (content == "video" and not fullscreen)

    # Browser-Top-Crop (Tabs/Lesezeichen weg)
    if is_browser(title) and region["height"] > BROWSER_TOP_CROP + 50:
        region = {
            "top": region["top"] + BROWSER_TOP_CROP, "left": region["left"],
            "width": region["width"], "height": region["height"] - BROWSER_TOP_CROP,
        }

    shot = sct.grab(region)
    img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")

    return {
        "image": img, "title": title, "app": app_from_title(title),
        "content": content, "fullscreen": fullscreen,
        "wants_fullscreen": wants_fullscreen, "is_own_window": False,
    }
