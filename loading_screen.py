"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  loading_screen
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Ladebildschirm beim Start: zeigt, was gerade geladen wird (Mods, 3D-Modell, Requisiten, Shop-Bilder).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Ladebildschirm beim Start: zeigt, was gerade geladen wird (Mods, 3D-Modell, Requisiten, Shop-Bilder).

Alles Schwere wird VOR dem ersten Bild geladen (wie im Original-VPet), damit Finja danach ohne Ruckler laeuft.
step(key) setzt den Text (ui_text-id) und schiebt den Balken weiter; processEvents haelt das Fenster lebendig.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget

import app_info
from ui_text import tr

STEPS = ("loading.settings", "loading.mods", "loading.model", "loading.props", "loading.shop", "loading.start")


class LoadingScreen(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setFixedSize(420, 170)
        self.setStyleSheet(
            "QWidget { background:#2b2b2b; color:#ddd; font-family:Segoe UI; }"
            "QProgressBar { border:1px solid #444; border-radius:4px; background:#1e1e1e; height:10px; }"
            "QProgressBar::chunk { background:#00ff88; border-radius:4px; }")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 12)
        title = QLabel(app_info.APP_NAME)
        title.setStyleSheet("font-size:20px; font-weight:bold; color:#00ff88;")
        layout.addWidget(title)
        self._status = QLabel(tr("loading.settings"))
        layout.addWidget(self._status)
        self._detail = QLabel("")
        self._detail.setStyleSheet("color:#888; font-size:11px;")
        layout.addWidget(self._detail)
        self._bar = QProgressBar()
        self._bar.setTextVisible(False)
        self._bar.setRange(0, len(STEPS) * 100)
        layout.addWidget(self._bar)
        bottom = QHBoxLayout()
        publisher = QLabel(app_info.PUBLISHER)
        publisher.setStyleSheet("color:#777; font-size:10px;")
        bottom.addWidget(publisher)
        bottom.addStretch(1)
        version = QLabel(f"v{app_info.VERSION}")
        version.setStyleSheet("color:#777; font-size:10px;")
        bottom.addWidget(version)
        layout.addLayout(bottom)
        self._index = 0

    def step(self, key, done=0, total=0):
        """Schritt key (aus STEPS) mit optionalem Fortschritt done/total innerhalb des Schritts."""
        if key in STEPS:
            self._index = STEPS.index(key)
        self._status.setText(tr(key))
        self._detail.setText(f"{done} / {total}" if total else "")
        inner = int(100 * done / total) if total else 0
        self._bar.setValue(self._index * 100 + inner)
        QApplication.processEvents()

    def show_centered(self):
        screen = QApplication.primaryScreen()
        if screen is not None:
            area = screen.availableGeometry()
            self.move(area.center() - self.rect().center())
        self.show()
        QApplication.processEvents()
