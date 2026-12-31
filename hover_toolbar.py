"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  hover_toolbar
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Hover-Toolbar -- Pendant zur ToolBar.xaml.cs im Original-VPet-Simulator (vpet_ref/VPet-Simulator.Core/Display/ToolBar.xaml.cs): erscheint beim ...

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Hover-Toolbar -- Pendant zur ToolBar.xaml.cs im Original-VPet-Simulator
(vpet_ref/VPet-Simulator.Core/Display/ToolBar.xaml.cs): erscheint beim
Drueberhovern ueber Finja, bietet die haeufigsten Aktionen als Buttons statt
nur ueber das Rechtsklick-Menue. Schlichte Text-Buttons statt Icons (keine
Original-Assets vorhanden).

Verhalten wie das Original: erscheint sofort bei Hover, verschwindet erst
nach einer kurzen Verzoegerung, nachdem die Maus WEDER ueber Finja NOCH
ueber der Toolbar selbst ist (sonst wuerde sie beim Hoch-Bewegen zur Toolbar
sofort wieder zuklappen).

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtWidgets import QWidget, QHBoxLayout, QPushButton

from ui_text import tr

HIDE_DELAY_MS = 1500

BUTTON_STYLE = (
    "QPushButton {"
    "  background-color: #3a3a3a; color: #eee; border: 1px solid #555;"
    "  border-radius: 6px; padding: 5px 10px; font-size: 12px;"
    "}"
    "QPushButton:hover { background-color: #4a4a4a; }"
    "QPushButton:disabled { color: #777; border-color: #444; }"
)


class HoverToolbar(QWidget):
    def __init__(self, pet):
        super().__init__(
            None,
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool,
        )
        self.pet = pet
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

        container = QWidget(self)
        container.setStyleSheet(
            "background-color: rgba(30, 30, 30, 230); border-radius: 10px;"
        )
        layout = QHBoxLayout(container)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        self._add_button(layout, tr("toolbar.feed"), self._on_feed)
        self._add_button(layout, tr("toolbar.work"), self._on_work)
        self._add_button(layout, tr("toolbar.pet"), self._on_pet)
        self._add_button(layout, tr("toolbar.sleep"), self._on_sleep)
        # Nur im Debug-Modus sichtbar (siehe show_near).
        self._debug_button = self._add_button(layout, tr("toolbar.debug"), self._on_debug)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(container)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

        self.hide()

    def _add_button(self, layout, label, slot):
        btn = QPushButton(label)
        btn.setStyleSheet(BUTTON_STYLE)
        btn.clicked.connect(slot)
        layout.addWidget(btn)
        return btn

    def _on_feed(self):
        self.pet.open_food_menu()

    def _on_work(self):
        self.pet.open_work_menu()

    def _on_pet(self):
        if self.pet.stats.touch():
            self.pet._say(tr("pet.petted"))
        else:
            self.pet._say("...")

    def _on_sleep(self):
        self.pet.force_sleep()

    def _on_debug(self):
        self.pet.toggle_debug()

    def show_near(self, anchor_x, anchor_y):
        """Zeigt die Leiste unter Finja und beendet das geplante Ausblenden."""
        was_visible = self.isVisible()
        if not was_visible:
            self._debug_button.setVisible(self.pet.show_debug)
            self.adjustSize()
        self.move_near(anchor_x, anchor_y)
        if not was_visible:
            self.show()
            self.raise_()
        self.cancel_hide()

    def move_near(self, anchor_x, anchor_y):
        """Folgt Finjas Unterkante, ohne die Hover-Zeit zu verändern."""
        target = QPoint(int(anchor_x) - self.width() // 2, int(anchor_y) + 8)
        if self.pos() != target:
            self.move(target)

    def cancel_hide(self):
        self._hide_timer.stop()

    def schedule_hide(self):
        # Idempotent: NICHT neu starten wenn schon ein Countdown laeuft,
        # sonst reisst ein 100ms-Poll-Tick den 1.5s-Timer immer wieder neu
        # an und er kommt nie zum Ablaufen (das war der "verschwindet nie"-Bug).
        if not self._hide_timer.isActive():
            self._hide_timer.start(HIDE_DELAY_MS)

    def enterEvent(self, event):
        self.cancel_hide()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.schedule_hide()
        super().leaveEvent(event)
