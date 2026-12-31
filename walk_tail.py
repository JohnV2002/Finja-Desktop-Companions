"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  walk_tail
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Layer for Finja's two authored tails, drawn behind the moving sprite.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Layer for Finja's two authored tails, drawn behind the moving sprite.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import QPainter, QPixmap, QTransform
from PySide6.QtWidgets import QWidget

from exceptions import AnimationLoadError, report_error


class WalkTail(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        art = QPixmap(str(Path(__file__).with_name("assets") / "tail getting right.png"))
        self._tails = ()
        if art.width() < 602 or art.height() < 719:
            report_error(AnimationLoadError("Finjas Schwanzzeichnung konnte nicht geladen werden.",
                                           module="animation.walk"))
        else:
            far = art.copy(QRect(48, 338, 300, 381)).transformed(QTransform.fromScale(-1, 1))
            near = art.copy(QRect(365, 338, 237, 381))
            self._tails = (far, near)
        self._pose = None
        self.hide()

    def follow(self, geometry, mirror, elapsed_ms):
        if not self._tails:
            return
        phase = elapsed_ms * math.tau / 780
        pose = (mirror, round(7 * math.sin(phase - 1)), round(9 * math.sin(phase)))
        if self.geometry() != geometry:
            self.setGeometry(geometry)
        if pose != self._pose:
            self._pose = pose
            self.update()
        if self.isHidden():
            self.show()

    def paintEvent(self, event):
        if self._pose is None:
            return
        mirror, far_angle, near_angle = self._pose
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            if mirror:
                painter.translate(self.width(), 0)
                painter.scale(-1, 1)
            painter.translate(self.width() * 0.55, self.height() * 0.65)
            painter.scale(self.width() / 1000, self.height() / 1000)
            far, near = self._tails
            painter.save()
            painter.translate(5, -12)
            painter.rotate(-27 + far_angle)
            painter.scale(0.79, 0.79)
            painter.drawPixmap(QPointF(-6, -249), far)
            painter.restore()
            painter.rotate(13 + near_angle)
            painter.scale(0.92, 0.92)
            painter.drawPixmap(QPointF(-9, -238), near)
