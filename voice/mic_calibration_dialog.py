"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  voice.mic_calibration_dialog
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Mini-Kalibrier-Fenster fuer die VAD-Energie-Schwelle (voice_vad_threshold).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Mini-Kalibrier-Fenster fuer die VAD-Energie-Schwelle (voice_vad_threshold).

Zeigt den aktuellen Mikro-Pegel live als Balken (faerbt sich gruen sobald er
ueber der Schwelle liegt -- genau der Punkt, an dem die VAD "Sprache!" sagen
wuerde) und einen Slider zum Einstellen der Schwelle. Live-Apply: jede
Slider-Bewegung schreibt sofort in die Settings.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import logging

import numpy as np
import sounddevice as sd
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSlider, QProgressBar, QPushButton,
)

from exceptions import VoiceInputError, report_error
from voice.stt_client import SAMPLE_RATE, BLOCK_SIZE
from ui_text import tr

# Slider arbeitet in Tausendstel (0-150 -> Schwelle 0.000-0.150)
SLIDER_MAX = 150
LEVEL_BAR_SCALE = 500  # RMS * SCALE -> Prozent (0-100), grob kalibriert auf Sprache


class MicCalibrationDialog(QWidget):
    def __init__(self, get_threshold, set_threshold, on_open=None, on_close=None):
        super().__init__(None, Qt.WindowStaysOnTopHint)
        self.setWindowTitle(tr("mic.title"))
        self.setFixedSize(320, 170)
        self._get_threshold = get_threshold
        self._set_threshold = set_threshold
        self._on_open = on_open
        self._on_close = on_close
        self._stream = None
        self._read_failed = False

        layout = QVBoxLayout(self)

        layout.addWidget(QLabel(tr("mic.level_hint")))
        self._level_bar = QProgressBar()
        self._level_bar.setRange(0, 100)
        self._level_bar.setTextVisible(False)
        layout.addWidget(self._level_bar)

        self._level_label = QLabel(tr("mic.level", value="0.000"))
        layout.addWidget(self._level_label)

        layout.addWidget(QLabel(tr("mic.threshold")))
        slider_row = QHBoxLayout()
        self._slider = QSlider(Qt.Horizontal)
        self._slider.setRange(1, SLIDER_MAX)
        self._slider.setValue(int(self._get_threshold() * 1000))
        self._slider.valueChanged.connect(self._on_slider_changed)
        slider_row.addWidget(self._slider)
        self._threshold_label = QLabel(f"{self._get_threshold():.3f}")
        slider_row.addWidget(self._threshold_label)
        layout.addLayout(slider_row)

        close_btn = QPushButton(tr("common.done"))
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_level)

    def _on_slider_changed(self, value):
        threshold = value / 1000.0
        self._threshold_label.setText(f"{threshold:.3f}")
        self._set_threshold(threshold)

    def _update_level(self):
        if self._stream is None:
            return
        try:
            data, _ = self._stream.read(BLOCK_SIZE)
        except (sd.PortAudioError, OSError) as cause:
            if not self._read_failed:      # einmal melden, nicht 30x pro Sekunde
                self._read_failed = True
                report_error(VoiceInputError("Mikrofon-Pegel konnte nicht gelesen werden.",
                                             module="voice.mic_calibration", cause=cause), level=logging.WARNING)
            return
        rms = float(np.sqrt(np.mean(data.flatten() ** 2)))
        self._level_label.setText(tr("mic.level", value=f"{rms:.3f}"))
        pct = max(0, min(100, int(rms * LEVEL_BAR_SCALE)))
        self._level_bar.setValue(pct)
        over = rms >= self._get_threshold()
        color = "#4caf50" if over else "#888"
        self._level_bar.setStyleSheet(f"QProgressBar::chunk {{ background-color: {color}; }}")

    def showEvent(self, event):
        super().showEvent(event)
        if self._on_open:
            self._on_open()
        try:
            self._stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", blocksize=BLOCK_SIZE)
            self._stream.start()
        except Exception as e:
            report_error(VoiceInputError(
                "Mikrofon fuer die Kalibrierung konnte nicht geoeffnet werden.",
                module="voice.calibration",
                cause=e,
            ))
            self._stream = None
        self._timer.start(50)

    def closeEvent(self, event):
        self._timer.stop()
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        if self._on_close:
            self._on_close()
        super().closeEvent(event)
