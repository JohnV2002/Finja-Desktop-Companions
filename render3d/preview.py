"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  render3d.preview
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Testfenster fuer Finja in 3D -- ohne Stimme, Omni oder Spielstand.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Testfenster fuer Finja in 3D -- ohne Stimme, Omni oder Spielstand.

Start (im VPet-Ordner):  python -m render3d.preview  [pfad/zum/modell.glb]  [--wav satz.wav]
Tasten: 1 Idle, 2 Laufen, 3 Fallen, 4 Schlafen, 5 Klettern, G naechste Idle-Geste, B blinzeln, J freuen, M naechste Stimmung,
        H Haende: locker -> halb -> Faust -> locker (braucht Finger-Bones, z. B. Finja-Final-Blink-v12.glb),
        L WAV abspielen (Lippensync, nur mit --wav), Leertaste Richtung wechseln, + / - Groesse, Esc schliessen.
        Mit der Maus ziehen verschiebt das Fenster.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import logging
import os
import sys

from PySide6.QtCore import QElapsedTimer, QPoint, Qt, QTimer
from PySide6.QtGui import QCursor, QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from exceptions import DependencyUnavailableError, Model3DLoadError, Render3DError, VoiceOutputError, report_error
from mod_loader import load_mods
from render3d.finja3d import EXPRESSIONS, GESTURES, Finja3D
from voice import lipsync

DEFAULT_MODEL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             "mods", "0000_core", "characters", "finja", "Finja-Final.glb")
HAND_STEPS = (("locker", None), ("halb", 0.5), ("Faust", 1.0))
MODES = {Qt.Key.Key_1: "idle", Qt.Key.Key_2: "walk", Qt.Key.Key_3: "fall", Qt.Key.Key_4: "sleep", Qt.Key.Key_5: "climb"}
WALK_PX_PER_S = 105


class PreviewWindow(QWidget):
    def __init__(self, finja, wav=None):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.finja = finja
        self.wav = wav
        self.size_px = 320
        self.mode, self.direction = "idle", 1
        self.label = QLabel(self)
        self.resize(self.size_px, self.size_px)
        self._drag = None
        self._last_pos = None
        self._gesture_index = 0
        self._mood_index = 0
        self._clock = QElapsedTimer()
        self._clock.start()
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000 // 30)

    def tick(self):
        dt = self._clock.restart() / 1000.0
        if self.mode in ("walk", "climb") and self._drag is None:
            self._move_auto(dt)
        origin = self.mapToGlobal(QPoint(0, 0))
        last, self._last_pos = self._last_pos, origin
        delta = (0.0, 0.0) if last is None else (origin.x() - last.x(), origin.y() - last.y())
        cursor = QCursor.pos() - origin
        try:
            image = self.finja.frame(dt, self.mode, self.direction, (self.size_px, self.size_px), delta,
                                     (cursor.x(), cursor.y()), self.devicePixelRatioF(), mouth=lipsync.current())
        except Render3DError as error:
            report_error(error)
            self.close()
            return
        self.label.setPixmap(QPixmap.fromImage(image))
        self.label.resize(self.size_px, self.size_px)

    def _move_auto(self, dt):
        screen = self.screen().availableGeometry()
        step = WALK_PX_PER_S * dt
        if self.mode == "walk":
            x = self.x() + self.direction * step
            if x < screen.left() or x + self.width() > screen.right():
                self.direction = -self.direction
            self.move(int(x), self.y())
        else:
            y = self.y() - step * 0.6
            self.move(self.x(), int(y) if y > screen.top() else screen.bottom() - self.height())

    def keyPressEvent(self, event):
        key = event.key()
        if key in MODES:
            self.mode = MODES[key]
        elif key == Qt.Key.Key_G:
            name, (low, high) = GESTURES[self._gesture_index % len(GESTURES)]
            self._gesture_index += 1
            self.mode = "idle"
            self.finja.start_gesture(name, high)
        elif key == Qt.Key.Key_H:
            self._hand_index = (getattr(self, "_hand_index", 0) + 1) % len(HAND_STEPS)
            label, amount = HAND_STEPS[self._hand_index]
            if amount is None:
                self.finja.release()
            else:
                self.finja.grip("both", amount)
            self.setWindowTitle("Haende: " + label)
        elif key == Qt.Key.Key_B:
            self.finja.blink()
        elif key == Qt.Key.Key_J:
            self.finja.joy()
        elif key == Qt.Key.Key_M:
            moods = [name for name in EXPRESSIONS if name != "joy"]
            self._mood_index = (self._mood_index + 1) % len(moods)
            self.finja.set_mood(moods[self._mood_index])
            self.setWindowTitle("Stimmung: " + moods[self._mood_index])
        elif key == Qt.Key.Key_L and self.wav:
            self._speak_wav()
        elif key == Qt.Key.Key_Space:
            self.direction = -self.direction
        elif key in (Qt.Key.Key_Plus, Qt.Key.Key_Minus):
            self.size_px = max(160, min(900, self.size_px + (40 if key == Qt.Key.Key_Plus else -40)))
            self.resize(self.size_px, self.size_px)
        elif key == Qt.Key.Key_Escape:
            self.close()

    def _speak_wav(self):
        import sounddevice as sd
        import soundfile as sf
        try:
            data, rate = sf.read(self.wav, dtype="float32")
            track = lipsync.analyze(data, rate)   # vor dem Abspielen, damit Ton und Mund gleich starten
            sd.play(data, rate)
        except (OSError, RuntimeError, sf.LibsndfileError, sd.PortAudioError) as cause:
            report_error(VoiceOutputError("Test-WAV konnte nicht abgespielt werden.", module="render3d.preview",
                                          cause=cause))
            return
        lipsync.start(track, getattr(sd.get_stream(), "latency", 0.08))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event):
        if self._drag is not None:
            self.move(event.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, event):
        self._drag = None

    def closeEvent(self, event):
        self.timer.stop()
        try:
            self.finja.close()
        except Render3DError as error:
            report_error(error, level=logging.WARNING)
        event.accept()


def main(argv):
    logging.basicConfig(level=logging.INFO)
    app = QApplication(argv[:1])
    args = list(argv[1:])
    wav = None
    if "--wav" in args:
        at = args.index("--wav")
        wav = args[at + 1] if at + 1 < len(args) else None
        del args[at:at + 2]
    path = args[0] if args else DEFAULT_MODEL
    figure = None if args else load_mods().character("finja")    # ohne Angabe: Finja mit ihren Mod-Werten
    try:
        finja = Finja3D(path, lid_closed=figure.lid_closed if figure is not None else 1.0)
    except (Model3DLoadError, Render3DError, DependencyUnavailableError) as error:
        report_error(error)
        return 1
    window = PreviewWindow(finja, wav)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
