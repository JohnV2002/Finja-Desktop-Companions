"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  vsync_clock
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Takt im Gleichschritt mit dem Bildschirm (VSync) fuer die 3D-Figur.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Takt im Gleichschritt mit dem Bildschirm (VSync) fuer die 3D-Figur.

Ein QTimer mit 33 ms laeuft nie genau im Bildschirmtakt: Bei 60 Hz (2 x 16,7 ms = 33,3 ms) rutscht
alle ~1,5 s ein Takt ueber eine Bildgrenze -> ein Bild faellt aus, das naechste steht doppelt (Ruck
nach ein paar ruhigen Schritten). Bei 165 Hz sind 33 ms = 5,45 Bilder -> abwechselnd 5 und 6
(Dauer-Ruckeln). Darum wartet hier ein Thread auf den echten VBlank des Bildschirms, auf dem Finja
steht, und gibt jeden n-ten als Takt weiter (n = Bildwiederholrate / Ziel-FPS, ganzzahlig).

Wege, der Reihe nach: D3DKMTWaitForVerticalBlankEvent (VBlank genau des Monitors), sonst DwmFlush
(naechste Bildschirm-Komposition). Klappt von Anfang an keiner (VM, Remote Desktop, Treiber), meldet
failed() und der VPet bleibt beim QTimer (VPET-608). Hat es schon geklappt und die VBlanks bleiben
aus (Monitor schlaeft, Treiber-Reset), versucht der Thread es weiter; der Wachhund im VPet laesst
Finja solange mit dem Timer laufen. Nur Windows; anderswo ist available() False.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import ctypes
import math
import sys
import threading
import time
from collections import deque
from ctypes import wintypes

from PySide6.QtCore import QObject, Signal

_MONITOR_DEFAULTTONEAREST = 2
_MAX_FAILURES = 5            # so viele Fehlschlaege in Folge -> aufgeben
_INSTANT_S = 0.0003          # so kurz wartet kein echtes VBlank-Warten (der Thread ruft gleich danach wieder)
_RETRY_S = 0.5               # Pause, bevor nach einer Stoerung neu versucht wird


class _Luid(ctypes.Structure):
    _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]


class _OpenAdapterFromHdc(ctypes.Structure):
    _fields_ = [("hDc", wintypes.HDC), ("hAdapter", wintypes.UINT), ("AdapterLuid", _Luid),
                ("VidPnSourceId", wintypes.UINT)]


class _WaitForVBlank(ctypes.Structure):
    _fields_ = [("hAdapter", wintypes.UINT), ("hDevice", wintypes.UINT), ("VidPnSourceId", wintypes.UINT)]


class _CloseAdapter(ctypes.Structure):
    _fields_ = [("hAdapter", wintypes.UINT)]


class _MonitorInfoEx(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD), ("szDevice", wintypes.WCHAR * 32)]


def available():
    return sys.platform == "win32"


def tick_divider(refresh_hz, fps):
    """Jeden wievielten VBlank als Takt: ganzzahlig, damit jedes Bild gleich lange steht.
    60 Hz -> 2 (30 FPS), 120 -> 4, 144 -> 5 (28,8), 165 -> 5 (33), 75 -> 2 (37,5)."""
    return max(1, math.floor(refresh_hz / fps + 0.45))   # x,5 -> abrunden (lieber etwas mehr FPS)


class VSyncClock(QObject):
    """tick(): ein Takt (im Hauptthread verbunden). failed(str): Sync aufgegeben -- der VPet meldet dann
    VPET-608 (DisplaySyncError) und laeuft mit dem QTimer weiter."""

    tick = Signal()
    failed = Signal(str)

    def __init__(self, fps, parent=None):
        super().__init__(parent)
        self._fps = fps
        self._point = (0, 0)
        self._stop = threading.Event()
        self._consumed = threading.Event()
        self._consumed.set()
        self._thread = None
        self.refresh_hz = 0.0
        self.divider = 0
        self.method = "-"

    # -- Hauptthread --
    def start(self):
        if self._thread is not None or not available():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="vsync-clock", daemon=True)
        self._thread.start()

    def stop(self):
        thread, self._thread = self._thread, None
        if thread is not None:
            self._stop.set()
            thread.join(timeout=0.5)

    def follow(self, x, y):
        """Bildschirmpunkt (global, px), dessen Monitor den Takt vorgibt -- Finjas Mitte."""
        self._point = (int(x), int(y))

    def consumed(self):
        """Vom Takt-Slot aufrufen: erst dann kommt der naechste (kein Stau, wenn ein Takt mal laenger dauert)."""
        self._consumed.set()

    def describe(self):
        if not self.divider:
            return f"Sync:   {self.method}"
        return (f"Sync:   {self.method} {self.refresh_hz:5.1f} Hz / {self.divider}"
                f" = {self.refresh_hz / self.divider:4.1f} FPS")

    # -- Thread --
    def _run(self):
        try:
            waiter = _Waiter()
        except OSError as error:
            self.failed.emit(f"VBlank-API nicht ladbar: {error}")
            return
        intervals = deque(maxlen=60)
        failures, count, last, had_vblank = 0, 0, None, False
        try:
            while not self._stop.is_set():
                called = time.perf_counter()
                ok = waiter.wait(self._point)
                now = time.perf_counter()
                if ok and now - called < _INSTANT_S:
                    ok = False   # kehrte sofort zurueck, ohne zu warten: das ist kein VBlank
                    time.sleep(0.001)
                elif not ok:
                    last = None
                if not ok:
                    failures += 1
                    if failures < _MAX_FAILURES:
                        if last is None:
                            time.sleep(1.0 / self._fps)
                        continue
                    failures = 0
                    if not had_vblank:
                        # Lief noch nie: erst DwmFlush probieren, sonst aufgeben (VM, Remote Desktop ...)
                        if waiter.fall_back():
                            continue
                        self.failed.emit("Kein brauchbarer VBlank (D3DKMT und DwmFlush).")
                        return
                    # Lief schon: Monitor schlaeft, Treiber-Reset, Aufloesung wechselt. Kurz warten, neu
                    # oeffnen, weiter versuchen -- der Wachhund im VPet haelt Finja so lange am Laufen.
                    self._stop.wait(_RETRY_S)
                    waiter.reset()
                    last = None
                    continue
                had_vblank = True
                failures = 0
                self.method = waiter.method
                if last is not None and now - last < 0.1:
                    intervals.append(now - last)
                last = now
                if len(intervals) >= 8:
                    period = sorted(intervals)[len(intervals) // 2]
                    self.refresh_hz = 1.0 / period
                    self.divider = tick_divider(self.refresh_hz, self._fps)
                count += 1
                if count >= max(1, self.divider or 2) and self._consumed.is_set():
                    count = 0
                    self._consumed.clear()
                    self.tick.emit()
        finally:
            waiter.close()


class _Waiter:
    """Wartet auf den naechsten VBlank des Monitors unter einem Punkt (D3DKMT), sonst auf DwmFlush."""

    def __init__(self):
        self._gdi = ctypes.WinDLL("gdi32")
        self._user = ctypes.WinDLL("user32")
        self._dwm = ctypes.WinDLL("dwmapi")
        self._user.MonitorFromPoint.restype = wintypes.HMONITOR
        self._user.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        self._user.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MonitorInfoEx)]
        self._gdi.CreateDCW.restype = wintypes.HDC
        self._gdi.CreateDCW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p]
        self._gdi.DeleteDC.argtypes = [wintypes.HDC]
        self._monitor = None
        self._adapter = None       # _WaitForVBlank oder None
        self._d3dkmt = True
        self.method = "VBlank"

    def wait(self, point):
        if self._d3dkmt:
            monitor = self._user.MonitorFromPoint(wintypes.POINT(*point), _MONITOR_DEFAULTTONEAREST)
            if monitor != self._monitor:
                self._open(monitor)
            if self._adapter is not None:
                if self._gdi.D3DKMTWaitForVerticalBlankEvent(ctypes.byref(self._adapter)) == 0:
                    self.method = "VBlank"
                    return True
                self._close_adapter()
                self._monitor = None   # naechstes Mal neu oeffnen (Treiber-Reset, Monitor weg)
        self.method = "DwmFlush"   # dieses Mal (oder dauerhaft nach fall_back) ueber die Komposition
        return self._dwm.DwmFlush() == 0

    def fall_back(self):
        """Von D3DKMT auf DwmFlush wechseln; False, wenn schon DwmFlush lief."""
        if not self._d3dkmt:
            return False
        self._d3dkmt = False
        self._close_adapter()
        return True

    def reset(self):
        """Nach einer Stoerung: Adapter neu oeffnen und D3DKMT wieder versuchen."""
        self._close_adapter()
        self._monitor = None
        self._d3dkmt = True

    def _open(self, monitor):
        self._close_adapter()
        self._monitor = monitor
        info = _MonitorInfoEx()
        info.cbSize = ctypes.sizeof(_MonitorInfoEx)
        if not self._user.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return
        hdc = self._gdi.CreateDCW(None, info.szDevice, None, None)
        if not hdc:
            return
        try:
            request = _OpenAdapterFromHdc(hDc=hdc)
            if self._gdi.D3DKMTOpenAdapterFromHdc(ctypes.byref(request)) == 0:
                self._adapter = _WaitForVBlank(hAdapter=request.hAdapter, hDevice=0,
                                               VidPnSourceId=request.VidPnSourceId)
        finally:
            self._gdi.DeleteDC(hdc)

    def _close_adapter(self):
        if self._adapter is not None:
            self._gdi.D3DKMTCloseAdapter(ctypes.byref(_CloseAdapter(hAdapter=self._adapter.hAdapter)))
            self._adapter = None

    def close(self):
        self._close_adapter()
