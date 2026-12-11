"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  audio_meter
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.9.0
  Description: Pegel der Windows-Tonausgabe (Core Audio, IAudioMeterInformation) -- ohne Zusatzpakete, nur ctypes.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Pegel der Windows-Tonausgabe (Core Audio, IAudioMeterInformation) -- ohne Zusatzpakete, nur ctypes.

Finja tanzt, wenn laenger Musik laeuft. Gelesen wird nur der Spitzenpegel (0..1) des
Standard-Ausgabegeraets: keine Audiodaten, keine Aufnahme, nichts verlaesst den Rechner.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""
import ctypes
import sys
import time
from ctypes import POINTER, byref, c_float, c_long, c_void_p, wintypes

from exceptions import AudioMeterError

_CLSID_ENUMERATOR = "{BCDE0395-E52F-467C-8E3D-C4579291692E}"
_IID_ENUMERATOR = "{A95664D2-9614-4F35-A746-DE8DB63617E6}"
_IID_METER = "{C02216F6-8C67-4B5B-9D00-D008E73E0064}"
_CLSCTX_ALL = 0x17
_E_RENDER, _E_CONSOLE = 0, 0
_COINIT_APARTMENTTHREADED = 0x2
REOPEN_S = 30.0      # so oft neu verbinden: folgt einem Wechsel des Standardgeraets (Kopfhoerer an/aus)


class _Guid(ctypes.Structure):
    _fields_ = [("data1", wintypes.DWORD), ("data2", wintypes.WORD), ("data3", wintypes.WORD),
                ("data4", ctypes.c_ubyte * 8)]


def _guid(ole32, text):
    guid = _Guid()
    if ole32.CLSIDFromString(ctypes.c_wchar_p(text), byref(guid)) != 0:
        raise AudioMeterError("Interne GUID ist ungueltig.")
    return guid


def _method(obj, index, *argtypes, restype=c_long):
    """Methode Nr. index aus der vtable eines COM-Objekts."""
    vtable = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
    prototype = ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)
    function = prototype(vtable[index])
    return lambda *args: function(obj, *args)


def _check(hresult, what):
    if hresult < 0:
        raise AudioMeterError(f"{what} ist fehlgeschlagen (HRESULT 0x{hresult & 0xFFFFFFFF:08X}).")


class PeakMeter:
    """peak() = aktueller Spitzenpegel der Tonausgabe, 0..1. Wirft AudioMeterError."""

    def __init__(self):
        if sys.platform != "win32":
            raise AudioMeterError("Der Pegelmesser gibt es nur unter Windows.")
        self._ole32 = ctypes.WinDLL("ole32")
        self._ole32.CoInitializeEx.restype = c_long
        # S_OK/S_FALSE oder "anderes Apartment" (Qt hat COM schon gestartet): alles brauchbar.
        self._ole32.CoInitializeEx(None, _COINIT_APARTMENTTHREADED)
        self._objects = []
        self._meter = None
        self._opened_at = 0.0

    def _open(self):
        self.close()
        ole32 = self._ole32
        enumerator = c_void_p()
        _check(ole32.CoCreateInstance(byref(_guid(ole32, _CLSID_ENUMERATOR)), None, _CLSCTX_ALL,
                                      byref(_guid(ole32, _IID_ENUMERATOR)), byref(enumerator)),
               "CoCreateInstance(MMDeviceEnumerator)")
        self._objects.append(enumerator)
        device = c_void_p()
        _check(_method(enumerator, 4, ctypes.c_int, ctypes.c_int, POINTER(c_void_p))(
            _E_RENDER, _E_CONSOLE, byref(device)), "GetDefaultAudioEndpoint")
        self._objects.append(device)
        meter = c_void_p()
        _check(_method(device, 3, POINTER(_Guid), wintypes.DWORD, c_void_p, POINTER(c_void_p))(
            byref(_guid(ole32, _IID_METER)), _CLSCTX_ALL, None, byref(meter)), "IMMDevice.Activate")
        self._objects.append(meter)
        self._meter = _method(meter, 3, POINTER(c_float))
        self._opened_at = time.monotonic()

    def peak(self):
        if self._meter is None or time.monotonic() - self._opened_at >= REOPEN_S:
            self._open()
        value = c_float()
        _check(self._meter(byref(value)), "GetPeakValue")
        return max(0.0, min(1.0, value.value))

    def close(self):
        self._meter = None
        while self._objects:
            obj = self._objects.pop()
            if obj.value:
                _method(obj, 2, restype=wintypes.ULONG)()     # IUnknown::Release
