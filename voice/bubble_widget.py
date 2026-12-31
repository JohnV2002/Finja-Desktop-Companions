"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  voice.bubble_widget
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Sprechblase fuer VPet -- Qt-Pendant zu finja-omni-test/bubble.py (dort tkinter, dort auch explizit als Stand-in fuer 'was spaeter das VPet macht' ...

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Sprechblase fuer VPet -- Qt-Pendant zu finja-omni-test/bubble.py (dort
tkinter, dort auch explizit als Stand-in fuer 'was spaeter das VPet macht'
markiert). Eigenes, fokusloses Always-on-Top-Fenster statt eines Kindwidgets
im Pet-Fenster, weil vpet_app.py's Fenster eng um das Sprite herum sitzt und
laengerer Sprechtext mehr Platz braucht als der Pet passt.

Text laeuft wie getippt ein (gleichmaessiges Tempo, holt Rueckstand beim
Streaming schnell auf), die Blase gleitet weich auf ihre neue Groesse. Die
Groesse wird selbst berechnet statt per Layout, damit Windows sie nicht auf
eine Mindestgroesse zwingt (frueher: "Unable to set geometry"-Warnungen).

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import time

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtWidgets import QLabel, QWidget

# Waechst mit dem Text, darf aber nie riesig werden -- alles darueber wird mit
# Ellipsis abgeschnitten statt den Bildschirm zuzumuellen. Hochgesetzt fuer
# Modelle, die deutlich wortreicher antworten.
MAX_WIDTH = 380
MAX_HEIGHT = 340
MAX_CHARS = 700

PADDING_X = 2 * 12 + 2 * 2 + 4   # Innenabstand + Rahmen (siehe Stylesheet) + etwas Luft
TICK_MS = 16
REVEAL_CHARS_PER_S = 45          # Grundtempo, etwas schneller als gesprochen
REVEAL_CATCH_UP_S = 0.6          # Rueckstand wird in hoechstens ~0,6 s aufgeholt
SIZE_EASE_PER_S = 14.0           # wie schnell die Blase auf ihre neue Groesse gleitet


class SpeechBubble(QWidget):
    def __init__(self):
        super().__init__(
            None,
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

        self._label = QLabel(self)
        self._label.setWordWrap(True)
        self._label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self._label.setStyleSheet(
            "QLabel {"
            "  background-color: rgba(255, 255, 255, 235);"
            "  color: #222;"
            "  border: 2px solid #ff8fb1;"
            "  border-radius: 12px;"
            "  padding: 8px 12px;"
            "  font-size: 13px;"
            "}"
        )

        self._target = ""          # ganzer bisher bekannter Text
        self._shown = 0.0          # wie viele Zeichen davon schon sichtbar sind
        self._size = None          # aktuelle (gleitende) Groesse als [w, h]
        self._anchor = (0, 0)
        self._hide_after_ms = None
        self._last_tick = 0.0

        self._tick_timer = QTimer(self)
        self._tick_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._tick_timer.setInterval(TICK_MS)
        self._tick_timer.timeout.connect(self._tick)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._finish)

        self.hide()

    def move_near(self, anchor_x, anchor_y):
        """Folgt Finjas Oberkante, ohne Text oder Anzeigedauer zu ändern."""
        self._anchor = (int(anchor_x), int(anchor_y))
        target = QPoint(self._anchor[0] - self.width() // 2, self._anchor[1] - self.height() - 12)
        if self.pos() != target:
            self.move(target)

    def say(self, text, anchor_x, anchor_y, duration_ms=4000):
        """Fertige Nachricht: tippt sie ein und blendet sie `duration_ms` nach dem
        letzten Zeichen aus. Setzt sie eine laufende Live-Nachricht fort, laeuft
        das Tippen einfach weiter."""
        self._set_text(text, anchor_x, anchor_y, duration_ms)

    def say_live(self, text, anchor_x, anchor_y, force=False):
        """Waehrend des Streamings: neuer Stand des (noch wachsenden) Textes, ohne
        Ausblenden. Kann beliebig oft aufgerufen werden -- getippt wird im eigenen
        Takt. `force` gibt es nur noch aus Kompatibilitaet."""
        self._set_text(text, anchor_x, anchor_y, None)

    def _set_text(self, text, anchor_x, anchor_y, hide_after_ms):
        if not text:
            return
        if len(text) > MAX_CHARS:
            text = text[:MAX_CHARS - 1].rstrip() + "…"
        visible = self._target[:int(self._shown)]
        if not self.isVisible() or not text.startswith(visible):
            self._shown = 0.0  # neue Nachricht statt Fortsetzung
            self._size = None
        self._target = text
        self._anchor = (int(anchor_x), int(anchor_y))
        self._hide_after_ms = hide_after_ms
        self._hide_timer.stop()
        if not self._tick_timer.isActive():
            self._last_tick = time.monotonic()
            self._tick_timer.start()
        self._tick()

    def _wanted_size(self, visible_text):
        """Breite nach dem ganzen bekannten Text (sie steht damit frueh fest), Hoehe nach dem sichtbaren."""
        metrics = self._label.fontMetrics()
        longest = max((metrics.horizontalAdvance(line) for line in self._target.split("\n")), default=0)
        width = min(MAX_WIDTH, longest + PADDING_X)
        height = min(MAX_HEIGHT, self._label.heightForWidth(width) if visible_text else 0)
        return width, max(height, metrics.height() + 20)

    def _tick(self):
        now = time.monotonic()
        dt = min(0.1, now - self._last_tick)
        self._last_tick = now

        backlog = len(self._target) - self._shown
        if backlog > 0:
            rate = max(REVEAL_CHARS_PER_S, backlog / REVEAL_CATCH_UP_S)
            self._shown = min(float(len(self._target)), self._shown + max(1.0, rate * dt))
        visible = self._target[:int(self._shown)]
        if self._label.text() != visible:
            self._label.setText(visible)

        want_w, want_h = self._wanted_size(visible)
        if self._size is None:
            self._size = [float(want_w), float(want_h)]
        else:
            ease = min(1.0, SIZE_EASE_PER_S * dt)
            self._size[0] += (want_w - self._size[0]) * ease
            self._size[1] += (want_h - self._size[1]) * ease
            if abs(want_w - self._size[0]) < 0.5 and abs(want_h - self._size[1]) < 0.5:
                self._size = [float(want_w), float(want_h)]
        width, height = round(self._size[0]), round(self._size[1])
        if (width, height) != (self.width(), self.height()):
            self.setFixedSize(width, height)
            self._label.setGeometry(0, 0, width, height)
        self.move_near(*self._anchor)
        if not self.isVisible():
            self.show()
            self.raise_()

        settled = self._shown >= len(self._target) and (width, height) == (want_w, want_h)
        if settled:
            self._tick_timer.stop()
            if self._hide_after_ms is not None:
                self._hide_timer.start(self._hide_after_ms)

    def _finish(self):
        self._tick_timer.stop()
        self.hide()
        self._target = ""
        self._shown = 0.0
        self._size = None
        self._hide_after_ms = None


if __name__ == "__main__":
    import sys
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    bubble = SpeechBubble()
    bubble.say("Hallo, ich bin Finja! Das ist ein Test der Sprechblase.", 600, 400, duration_ms=5000)
    QTimer.singleShot(7000, app.quit)
    sys.exit(app.exec())
