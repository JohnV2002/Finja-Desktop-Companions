"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  shop_icons
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Shop-Bilder: das Prop eines Artikels, einmal mit dem 3D-Renderer gezeichnet und als PNG zwischengespeichert.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Shop-Bilder: das Prop eines Artikels, einmal mit dem 3D-Renderer gezeichnet und als PNG zwischengespeichert.

Ein Artikel braucht dafuer kein eigenes Bild: "prop" im Shop-Eintrag reicht (dasselbe Modell haelt Finja beim
Essen). "icon" (PNG/JPG in der Mod) ersetzt das gerenderte Bild. Ohne beides -- oder wenn das Zeichnen nicht
klappt (kein OpenGL, kaputtes Modell) -- gibt es ein Platzhalter-Symbol je Typ; der Fehler steht als VPET-610 im Log.

Der Cache liegt unter cache/shop_icons/. Der Dateiname ist ein Hash aus GLB-Inhalt, Griff-unabhaengiger
Ansicht und RENDER_VERSION: Aendert sich das Prop, wird neu gezeichnet; alte Dateien stoeren nicht.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from __future__ import annotations

import hashlib
import logging
import os

import numpy as np
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPixmap

from app_paths import data_path
from exceptions import DependencyUnavailableError, Model3DLoadError, Render3DError, ShopIconError, report_error

CACHE_DIR = data_path("cache", "shop_icons")
RENDER_PX = 128            # so gross wird gezeichnet (scharf auch bei 200 % Windows-Skalierung)
RENDER_VERSION = 1         # erhoehen, wenn sich Ansicht/Licht aendern: alle Bilder werden neu gezeichnet
PLACEHOLDER = {"Drink": "\U0001F964", "Meal": "\U0001F371", "Snack": "\U0001F36A", "Food": "\U0001F34E",
               "Gift": "\U0001F381", "Drug": "\U0001F48A", "Functional": "⚡"}
PLACEHOLDER_DEFAULT = "\U0001F37D"
PLACEHOLDER_BACK = QColor(236, 232, 240)


class ShopIcons:
    """pixmap(food) -> QPixmap (RENDER_PX gross). Merkt sich jedes Bild fuer die Laufzeit."""

    def __init__(self, prop_specs):
        self.specs = prop_specs            # Prop-id -> (GLB-Pfad, Griff)
        self._memo = {}

    def pixmap(self, food):
        key = (food.get("icon"), food.get("prop"), food.get("type"))
        if key not in self._memo:
            self._memo[key] = self._make(food)
        return self._memo[key]

    def _make(self, food):
        icon = food.get("icon")
        if icon:
            image = QImage(icon)
            if not image.isNull():
                return QPixmap.fromImage(image.scaled(RENDER_PX, RENDER_PX, Qt.AspectRatioMode.KeepAspectRatio,
                                                      Qt.TransformationMode.SmoothTransformation))
            report_error(ShopIconError("Das Shop-Bild aus der Mod ist nicht lesbar.", item=food.get("id"),
                                       file=os.path.basename(icon)), level=logging.WARNING)
        spec = self.specs.get(food.get("prop"))
        if spec is not None:
            image = self._prop_image(spec[0], food.get("id"))
            if image is not None:
                return QPixmap.fromImage(image)
        return placeholder(food.get("type"))

    def _prop_image(self, path, item_id):
        try:
            with open(path, "rb") as handle:
                digest = hashlib.sha1(handle.read(), usedforsecurity=False)   # nur Cache-Name
        except OSError as cause:
            report_error(ShopIconError("Das Prop fuer das Shop-Bild ist nicht lesbar.", cause=cause, item=item_id),
                         level=logging.WARNING)
            return None
        digest.update(f"v{RENDER_VERSION}:{RENDER_PX}".encode())
        cached = os.path.join(CACHE_DIR, digest.hexdigest()[:20] + ".png")
        if os.path.isfile(cached):
            image = QImage(cached)
            if not image.isNull():
                return image
        try:
            image = render_prop(path, RENDER_PX)
        except (Model3DLoadError, Render3DError, DependencyUnavailableError) as cause:
            report_error(ShopIconError("Das Prop konnte nicht als Shop-Bild gezeichnet werden.", cause=cause,
                                       item=item_id), level=logging.WARNING)
            return None
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            saved = image.save(cached, "PNG")
        except OSError as cause:
            report_error(ShopIconError("Shop-Bild-Cache nicht beschreibbar.", cause=cause), level=logging.WARNING)
            saved = True       # schon gemeldet; das Bild gibt es trotzdem
        if not saved:
            report_error(ShopIconError("Shop-Bild konnte nicht gespeichert werden.", item=item_id),
                         level=logging.WARNING)
        return image


def render_prop(path, size):
    """Prop schraeg von vorn oben, freigestellt (Alpha). Wirft Model3DLoadError / Render3DError /
    DependencyUnavailableError."""
    from render3d import props3d                 # erst hier: der Shop soll auch ohne 3D-Pakete aufgehen
    from render3d.gl_renderer import GlRenderer
    prop = props3d.load_prop(path)
    renderer = GlRenderer(prop.model, max_texture=512, samples=8, draw_model=False)
    try:
        handle = renderer.add_prop(prop)
        model, view = props3d.icon_view(prop)
        placements = [(index, part.rest) for index, part in enumerate(prop.parts)]
        image = renderer.render(size, size, np.eye(4, dtype=np.float32)[None], model, view,
                                props=[(handle, placements)])
    finally:
        renderer.close()
    return image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)


def placeholder(food_type):
    """Schlichtes Symbol je Typ (Emoji auf hellem Kreis)."""
    image = QImage(RENDER_PX, RENDER_PX, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(PLACEHOLDER_BACK)
    inset = RENDER_PX * 0.08
    painter.drawEllipse(QRectF(inset, inset, RENDER_PX - 2 * inset, RENDER_PX - 2 * inset))
    font = QFont("Segoe UI Emoji")
    font.setPixelSize(int(RENDER_PX * 0.5))
    painter.setFont(font)
    painter.setPen(QColor(60, 50, 70))
    painter.drawText(QRectF(0, 0, RENDER_PX, RENDER_PX), Qt.AlignmentFlag.AlignCenter,
                     PLACEHOLDER.get(food_type, PLACEHOLDER_DEFAULT))
    painter.end()
    return QPixmap.fromImage(image)
