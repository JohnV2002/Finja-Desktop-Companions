"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  voice.lipsync
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Lippensync aus dem TTS-Audio: Mundformen A/I/U/E/O pro Bild, ohne Netz und ohne Modell.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Lippensync aus dem TTS-Audio: Mundformen A/I/U/E/O pro Bild, ohne Netz und ohne Modell.

analyze() laeuft einmal ueber das fertige Audio, bevor es abgespielt wird (Sprachsynthese liefert
den ganzen Satz am Stueck). Pro Bild (60 fps) gibt es
  - die Lautstaerke -> wie weit der Mund offen ist,
  - die ersten beiden Formanten (LPC) -> welcher Vokal, als weiche Mischung,
  - die Nulldurchgangsrate -> Zischlaute (s, sch, f) mit fast geschlossenem Mund.
start()/stop()/current() bilden die Uhr: der Renderer fragt pro Bild current() ab und bekommt
{Vokal: Gewicht}. Laeuft nichts, ist das Ergebnis leer (Mund zu).

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import threading
import time
from dataclasses import dataclass

import numpy as np

VOWELS = ("A", "I", "U", "E", "O")
FPS = 60
ANALYSIS_RATE = 16000
WINDOW_S = 0.03
LPC_ORDER = 16
# Formanten (F1, F2) in Hz einer Frauenstimme, deutsche Vokale. F1 von I/U etwas hoeher als im
# Lehrbuch, weil LPC bei hoher Stimme den ersten Formanten Richtung Grundton-Harmonische schiebt.
FORMANTS = {"A": (900, 1520), "E": (520, 2320), "I": (400, 2650), "O": (540, 960), "U": (420, 800)}
FORMANT_SPREAD = (0.28, 0.22)    # Toleranz in ln(Hz) fuer F1 / F2
VOWEL_GAIN = {"A": 1.0, "E": 0.75, "I": 0.65, "O": 0.9, "U": 0.8}
LEVEL_RANGE_DB = 32.0            # so viel unter dem lauten Teil des Satzes ist der Mund zu
SIBILANT_ZCR = 0.3               # Anteil Vorzeichenwechsel pro Sample, ab dem es ein Zischlaut ist
SIBILANT_OPEN = 0.25
ATTACK_S, RELEASE_S = 0.03, 0.07
LEAD_S = 0.03                    # Mund bewegt sich etwas vor dem Ton (wirkt natuerlicher)


@dataclass
class MouthTrack:
    weights: np.ndarray          # (Bilder, 5) in VOWELS-Reihenfolge, 0..1
    fps: int = FPS

    @property
    def duration(self):
        return len(self.weights) / self.fps

    def sample(self, t):
        """Gewichte zur Zeit t (s ab Tonstart), linear zwischen den Bildern."""
        if len(self.weights) == 0 or t < 0 or t >= self.duration:
            return {}
        x = t * self.fps
        i = int(x)
        j = min(i + 1, len(self.weights) - 1)
        w = self.weights[i] * (1 - (x - i)) + self.weights[j] * (x - i)
        return {name: float(v) for name, v in zip(VOWELS, w) if v > 1e-3}


def _mono(data):
    data = np.asarray(data, np.float64)
    return data.mean(axis=1) if data.ndim == 2 else data


def _resample(x, rate, target):
    if rate == target or len(x) == 0:
        return x
    n = int(len(x) * target / rate)
    return np.interp(np.arange(n) * (rate / target), np.arange(len(x)), x)


def _frames(x, hop, width):
    """Fenster um jeden Bildzeitpunkt (Mitte), am Rand mit Nullen aufgefuellt."""
    count = int(np.ceil(len(x) / hop))
    padded = np.concatenate((np.zeros(width // 2), x, np.zeros(width)))
    starts = (np.arange(count) * hop).astype(int)
    return padded[starts[:, None] + np.arange(width)[None, :]]


def _lpc(frames, order):
    """LPC-Koeffizienten aller Fenster auf einmal (Autokorrelation + Levinson-Durbin)."""
    n = frames.shape[1]
    spectrum = np.fft.rfft(frames, 2 * n)
    r = np.fft.irfft(np.abs(spectrum) ** 2)[:, :order + 1]
    r[:, 0] *= 1.0 + 1e-6          # leichte Regularisierung gegen Stille
    r[:, 0] += 1e-12
    a = np.zeros((len(frames), order + 1))
    a[:, 0] = 1.0
    err = r[:, 0].copy()
    for i in range(1, order + 1):
        acc = r[:, i] + np.einsum("fj,fj->f", a[:, 1:i], r[:, i - 1:0:-1])
        k = -acc / err
        a[:, 1:i] = a[:, 1:i] + k[:, None] * a[:, i - 1:0:-1]
        a[:, i] = k
        err = err * (1.0 - k * k)
    return a


def _formants(a, rate):
    """F1/F2 aus den Polen des LPC-Filters (Begleitmatrix, alle Fenster auf einmal)."""
    order = a.shape[1] - 1
    companion = np.zeros((len(a), order, order))
    companion[:, 0, :] = -a[:, 1:]
    companion[:, np.arange(1, order), np.arange(order - 1)] = 1.0
    roots = np.linalg.eigvals(companion)
    freq = np.angle(roots) * rate / (2 * np.pi)
    bandwidth = -np.log(np.maximum(np.abs(roots), 1e-9)) * rate / np.pi
    good = (roots.imag > 0) & (freq > 200) & (freq < 3800) & (bandwidth < 600)
    freq = np.where(good, freq, np.inf)
    freq.sort(axis=1)
    return freq[:, 0], freq[:, 1]


def _smooth(values, fps):
    """Schnell auf, langsamer zu -- je Spalte."""
    up = 1.0 - np.exp(-1.0 / (ATTACK_S * fps))
    down = 1.0 - np.exp(-1.0 / (RELEASE_S * fps))
    out = np.zeros_like(values)
    current = np.zeros(values.shape[1])
    for i, target in enumerate(values):
        rate = np.where(target > current, up, down)
        current = current + (target - current) * rate
        out[i] = current
    return out


def analyze(data, samplerate, fps=FPS):
    """Audio (Samples, ggf. Kanaele) -> MouthTrack. Leeres oder stilles Audio gibt einen stillen Track."""
    x = _resample(_mono(data), samplerate, ANALYSIS_RATE)
    hop = ANALYSIS_RATE / fps
    width = int(WINDOW_S * ANALYSIS_RATE)
    if len(x) < width:
        return MouthTrack(np.zeros((0, len(VOWELS))), fps)
    raw = _frames(x, hop, width)
    rms = np.sqrt(np.mean(raw ** 2, axis=1)) + 1e-9
    db = 20 * np.log10(rms)
    loud = np.percentile(db, 95)
    level = np.clip((db - (loud - LEVEL_RANGE_DB)) / LEVEL_RANGE_DB, 0.0, 1.0) ** 1.3
    signs = np.signbit(raw)
    zcr = np.mean(signs[:, 1:] != signs[:, :-1], axis=1)

    emphasized = np.append(x[0], x[1:] - 0.97 * x[:-1])
    windowed = _frames(emphasized, hop, width) * np.hamming(width)
    f1, f2 = _formants(_lpc(windowed, LPC_ORDER), ANALYSIS_RATE)
    valid = np.isfinite(f1) & np.isfinite(f2)
    lf1, lf2 = np.log(np.where(valid, f1, 1.0)), np.log(np.where(valid, f2, 1.0))
    score = np.stack([
        np.exp(-0.5 * (((lf1 - np.log(FORMANTS[v][0])) / FORMANT_SPREAD[0]) ** 2
                       + ((lf2 - np.log(FORMANTS[v][1])) / FORMANT_SPREAD[1]) ** 2))
        for v in VOWELS], axis=1)
    score[~valid] = 0.0
    total = score.sum(axis=1, keepdims=True)
    # Unklare Fenster (keine Formanten / weit weg von allen Vokalen): neutral halb offen wie "A"/"E".
    neutral = np.array([0.6 if v == "A" else 0.4 if v == "E" else 0.0 for v in VOWELS])
    mix = np.where(total > 0.05, score / np.maximum(total, 1e-9), neutral)
    sibilant = zcr > SIBILANT_ZCR
    teeth = np.array([0.6 if v == "I" else 0.4 if v == "E" else 0.0 for v in VOWELS])
    mix[sibilant] = teeth
    openness = np.where(sibilant, level * SIBILANT_OPEN, level)
    gains = np.array([VOWEL_GAIN[v] for v in VOWELS])
    weights = _smooth(np.clip(mix * openness[:, None] * gains, 0.0, 1.0), fps)
    lead = int(round(LEAD_S * fps))
    if lead:
        weights = np.concatenate((weights[lead:], np.zeros((lead, len(VOWELS)))))
    return MouthTrack(weights, fps)


# -- Uhr: welcher Track spielt gerade --
_lock = threading.Lock()
_active = None    # (MouthTrack, Startzeit monotonic)


def start(track, delay_s=0.0):
    """Track beginnt in delay_s Sekunden (Ausgabelatenz der Soundkarte)."""
    global _active
    with _lock:
        _active = (track, time.monotonic() + max(0.0, delay_s))


def stop():
    global _active
    with _lock:
        _active = None


def current(now=None):
    """{Vokal: Gewicht} fuer jetzt; leer, wenn nichts spricht."""
    with _lock:
        active = _active
    if active is None:
        return {}
    track, start_time = active
    return track.sample((time.monotonic() if now is None else now) - start_time)


def speaking(now=None):
    """True, solange ein Track gerade hoerbar laeuft (nach der Startverzoegerung, vor seinem Ende)."""
    with _lock:
        active = _active
    if active is None:
        return False
    track, start_time = active
    t = (time.monotonic() if now is None else now) - start_time
    return 0.0 <= t < track.duration
