"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  audio_meter
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Pegel der Windows-Tonausgabe (Core Audio, IAudioMeterInformation) -- ohne Zusatzpakete, nur ctypes.

  New in v0.10.0:
    - Pegel je Programm: YouTube-Videos, Filme und Spiele zaehlen nicht mehr als Musik.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Pegel der Windows-Tonausgabe (Core Audio, IAudioMeterInformation) -- ohne Zusatzpakete, nur ctypes.

Finja tanzt, wenn laenger Musik laeuft. Gelesen wird nur der Spitzenpegel (0..1), fuer das ganze Ausgabegeraet
oder je Programm: keine Audiodaten, keine Aufnahme, nichts verlaesst den Rechner.

Was ist Musik? Ein Musikprogramm (MUSIC_APPS) immer. Ein Browser nur, wenn in einem seiner Fenstertitel ein
Musikdienst steht (MUSIC_TITLES, z. B. "YouTube Music") -- ein normales YouTube-Video also nicht. Der Titel wird
nur verglichen, nicht gespeichert.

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
_IID_SESSIONS = "{77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F}"      # IAudioSessionManager2
_IID_SESSION2 = "{BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D}"      # IAudioSessionControl2
_PROCESS_QUERY_LIMITED = 0x1000
_CLSCTX_ALL = 0x17
_E_RENDER, _E_CONSOLE = 0, 0
_COINIT_APARTMENTTHREADED = 0x2
REOPEN_S = 30.0      # so oft neu verbinden: folgt einem Wechsel des Standardgeraets (Kopfhoerer an/aus)
SESSIONS_S = 2.0     # so oft nachsehen, welche Programme Ton ausgeben

# Namen der exe, klein und ohne ".exe"
MUSIC_APPS = frozenset((
    "spotify", "applemusic", "itunes", "amazon music", "deezer", "tidal", "tidalplayer", "qobuz", "soundcloud",
    "youtube music", "youtube-music", "plexamp", "cider", "feishin", "foobar2000", "musicbee", "aimp", "winamp",
    "mediamonkey", "strawberry", "clementine", "microsoft.media.player", "wmplayer"))
BROWSERS = frozenset(("chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "arc", "zen", "librewolf", "waterfox"))
MUSIC_TITLES = ("youtube music", "spotify", "soundcloud", "deezer", "tidal", "apple music", "amazon music", "bandcamp",
                "qobuz")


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


def is_music(program, titles):
    """Spielt dieses Programm Musik? program = exe-Name (klein, ohne .exe), titles = seine Fenstertitel."""
    if program in MUSIC_APPS:
        return True
    return program in BROWSERS and any(name in title.lower() for title in titles for name in MUSIC_TITLES)


def _program_name(pid):
    """exe-Name eines Prozesses (klein, ohne .exe) oder "", wenn Windows ihn nicht verraet."""
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel32.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                    POINTER(wintypes.DWORD))
    handle = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED, False, pid)
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(1024)
        path = ctypes.create_unicode_buffer(size.value)
        if not kernel32.QueryFullProcessImageNameW(handle, 0, path, byref(size)):
            return ""
        return path.value.rsplit("\\", 1)[-1].lower().removesuffix(".exe")
    finally:
        kernel32.CloseHandle(handle)


def _window_titles(program):
    """Titel aller sichtbaren Fenster eines Programms."""
    user32 = ctypes.WinDLL("user32")
    user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, POINTER(wintypes.DWORD))
    user32.IsWindowVisible.argtypes = (wintypes.HWND,)
    titles, names = [], {}

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def collect(window, _param):
        if user32.IsWindowVisible(window):
            text = ctypes.create_unicode_buffer(512)
            if user32.GetWindowTextW(window, text, 512):
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(window, byref(pid))
                if pid.value not in names:
                    names[pid.value] = _program_name(pid.value)
                if names[pid.value] == program:
                    titles.append(text.value)
        return True

    user32.EnumWindows(collect, 0)
    return titles


class PeakMeter:
    """peak() = aktueller Spitzenpegel der Tonausgabe, music_peak() = nur Musik; 0..1. Wirft AudioMeterError."""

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
        self._device = None
        self._players = []           # Pegel-Methoden der Programme, die gerade Musik spielen
        self._player_objects = []
        self._players_at = None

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
        self._device = device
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

    def music_peak(self):
        """Lautester Pegel aller Programme, die Musik spielen (siehe is_music); 0, wenn keines laeuft."""
        now = time.monotonic()
        if self._meter is None or now - self._opened_at >= REOPEN_S:
            self._open()
        if self._players_at is None or now - self._players_at >= SESSIONS_S:
            self._find_players()
            self._players_at = now
        loudest = 0.0
        for read in self._players:
            value = c_float()
            if read(byref(value)) >= 0:             # beendete Programme liefern einen Fehler: zaehlen als still
                loudest = max(loudest, value.value)
        return min(1.0, loudest)

    def _find_players(self):
        self._release(self._player_objects)
        self._players = []
        ole32, keep = self._ole32, []
        try:
            manager = c_void_p()
            _check(_method(self._device, 3, POINTER(_Guid), wintypes.DWORD, c_void_p, POINTER(c_void_p))(
                byref(_guid(ole32, _IID_SESSIONS)), _CLSCTX_ALL, None, byref(manager)), "IAudioSessionManager2")
            keep.append(manager)
            sessions = c_void_p()
            _check(_method(manager, 5, POINTER(c_void_p))(byref(sessions)), "GetSessionEnumerator")
            keep.append(sessions)
            count = ctypes.c_int()
            _check(_method(sessions, 3, POINTER(ctypes.c_int))(byref(count)), "Sitzungen zaehlen")
            titles = {}
            for index in range(count.value):
                session = c_void_p()
                if _method(sessions, 4, ctypes.c_int, POINTER(c_void_p))(index, byref(session)) < 0:
                    continue
                keep.append(session)
                details, meter, pid = c_void_p(), c_void_p(), wintypes.DWORD()
                query = _method(session, 0, POINTER(_Guid), POINTER(c_void_p))
                if query(byref(_guid(ole32, _IID_SESSION2)), byref(details)) < 0:
                    continue
                keep.append(details)
                if _method(details, 14, POINTER(wintypes.DWORD))(byref(pid)) < 0 or not pid.value:
                    continue
                program = _program_name(pid.value)
                if program in BROWSERS and program not in titles:
                    titles[program] = _window_titles(program)
                if not is_music(program, titles.get(program, ())):
                    continue
                if query(byref(_guid(ole32, _IID_METER)), byref(meter)) >= 0:
                    self._player_objects.append(meter)
                    self._players.append(_method(meter, 3, POINTER(c_float)))
        finally:
            self._release(keep)

    def close(self):
        self._meter = self._device = self._players_at = None
        self._players = []
        self._release(self._player_objects)
        self._release(self._objects)

    @staticmethod
    def _release(objects):
        while objects:
            obj = objects.pop()
            if obj.value:
                _method(obj, 2, restype=wintypes.ULONG)()     # IUnknown::Release
