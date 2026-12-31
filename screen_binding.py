"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  screen_binding
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Finja an einen Bildschirm binden.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Finja an einen Bildschirm binden.

Gebunden fuellt die Buehne den ganzen Arbeitsbereich des Bildschirms (ohne Taskleiste),
Finja steht auf der Taskleiste. Die Groesse in den Einstellungen gilt fuer einen
1080p-Bildschirm und wird an die Hoehe des gewaehlten Bildschirms angepasst, damit
Finja auf jedem Bildschirm gleich gross wirkt.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from PySide6.QtGui import QGuiApplication

from ui_text import tr

REFERENCE_HEIGHT = 1080
PRIMARY = "primary"   # immer der aktuelle Hauptbildschirm (Standard: Vollbild)


def find_screen(name):
    """Bildschirm mit diesem Namen. Leer = nicht gebunden (None).

    Ist der Bildschirm gerade nicht angeschlossen (oder gehoert der Name zum anderen PC),
    wird der Hauptbildschirm genommen, ohne die Einstellung zu aendern.
    """
    if not name:
        return None
    if name == PRIMARY:
        return QGuiApplication.primaryScreen()
    for screen in QGuiApplication.screens():
        if screen.name() == name:
            return screen
    return QGuiApplication.primaryScreen()


def is_connected(name):
    if name == PRIMARY:
        return QGuiApplication.primaryScreen() is not None
    return any(screen.name() == name for screen in QGuiApplication.screens())


def size_factor(screen):
    """Wie stark Finja auf diesem Bildschirm skaliert wird (1.0 = 1080p oder nicht gebunden)."""
    if screen is None:
        return 1.0
    return screen.geometry().height() / REFERENCE_HEIGHT


def describe(screen, index):
    """Anzeigename fuer die Auswahl, z. B. 'Bildschirm 2: 2560×1440 – DELL U2724D (Hauptbildschirm)'."""
    size = screen.geometry()
    ratio = screen.devicePixelRatio()
    label = tr("settings.monitor_item", number=index + 1, width=round(size.width() * ratio),
               height=round(size.height() * ratio))
    model = screen.model().strip() or screen.manufacturer().strip()
    if model:
        label += f" – {model}"
    primary = QGuiApplication.primaryScreen()
    if primary is not None and primary.name() == screen.name():
        label += " " + tr("settings.monitor_is_primary")
    return label
