"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  about_dialog
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Fenster "Über": Name, Version + Build-Hash, Herausgeber, Kontakt, Lizenzen und Nennungen.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Fenster "Über": Name, Version + Build-Hash, Herausgeber, Kontakt, Lizenzen und Nennungen.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

import app_info
from ui_text import tr

STYLE = "background:#2b2b2b; color:#ddd; font-family:Segoe UI;"


def version_label(parent=None):
    """Kleines graues "v0.9.0 · 1a2b3c" fuer die rechte untere Ecke (Einstellungen, Über)."""
    label = QLabel(f"v{app_info.version_label()}", parent)
    label.setStyleSheet("color:#777; font-size:10px;")
    label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    label.setToolTip(tr("about.version_tip"))
    return label


DIALOG_WIDTH = 480


def _link(url):
    return f'<a style="color:#00ff88" href="{url}">{url.removeprefix("https://")}</a>'


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("about.title", app=app_info.APP_NAME))
        self.setStyleSheet(STYLE)
        # Feste Breite: nur so kann Qt die Hoehe der umbrechenden Texte richtig ausrechnen (sonst rutscht der
        # Schliessen-Knopf in den letzten Absatz).
        self.setFixedWidth(DIALOG_WIDTH)

        layout = QVBoxLayout(self)
        title = QLabel(app_info.APP_NAME)
        title.setStyleSheet("font-size:20px; font-weight:bold; color:#00ff88;")
        layout.addWidget(title)
        tagline = QLabel(tr("about.tagline"))
        tagline.setWordWrap(True)
        layout.addWidget(tagline)

        rows = (
            (tr("about.version"), app_info.version_label()),
            (tr("about.publisher"), app_info.PUBLISHER),
            (tr("about.website"), _link(app_info.WEBSITE)),
            (tr("about.support"), _link(app_info.SUPPORT_URL)),
        )
        info = QLabel("<table>" + "".join(
            f"<tr><td style='color:#999; padding-right:12px'>{name}</td><td>{value}</td></tr>"
            for name, value in rows) + "</table>")
        info.setTextFormat(Qt.TextFormat.RichText)
        info.setOpenExternalLinks(True)
        info.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        layout.addWidget(info)

        for key in ("about.contact", "about.license", "about.credits"):
            text = QLabel(tr(key))
            text.setWordWrap(True)
            text.setStyleSheet("color:#bbb; font-size:11px; margin-top:6px;")
            layout.addWidget(text)

        layout.addSpacing(10)
        row = QHBoxLayout()
        close = QPushButton(tr("common.close"))
        close.clicked.connect(self.accept)
        row.addWidget(close)
        row.addStretch(1)
        row.addWidget(version_label(self))
        layout.addLayout(row)
        self.setFixedHeight(layout.totalHeightForWidth(DIALOG_WIDTH))
