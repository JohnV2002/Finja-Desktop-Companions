"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  ball_intro
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Easter Egg beim Start: "Finja, dein Auftritt!" -- die J. Apps Capsule (ein Ball) fliegt vom Bildschirmrand herein, springt auf, wackelt, klappt auf ...

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Easter Egg beim Start: "Finja, dein Auftritt!" -- die J. Apps Capsule (ein Ball) fliegt vom Bildschirmrand herein, springt auf,
wackelt, klappt auf, und Finja waechst heraus. Passiert selten (CHANCE pro Start, Debug: D, dann B).

Hier steht nur der Ablauf als reine Rechnung (ohne Qt): BallIntro.at(t) sagt fuer jeden Zeitpunkt, wo der Ball
ist, wie er sich dreht, wie weit der Deckel offen ist und wie gross Finja schon ist. vpet_app setzt das um
(Fenster-Position, Finja3D.set_spawn / set_free_props). Der Ball ist das Mod-Prop BALL_PROP; fehlt es, gibt es
kein Intro. Hat es ein Teil "top" (Ursprung = Scharnier hinten), klappt es auf, sonst schrumpft der Ball nur.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from __future__ import annotations

import math
from dataclasses import dataclass

BALL_PROP = "j_apps_capsule"
CALL_TEXT = "intro.call"   # Text-id (mods/*/texts), {pet} = Name des Pets
CHANCE = 1 / 2000           # pro Start ("nach ein paar tausend Starts")
BALL_SCALE = 3.0            # Ball-Prop (10 cm) so viel groesser zeichnen
BALL_FRONT_M = 0.12         # Ball liegt so weit vor ihren Fuessen (sie waechst dahinter heraus)
LID_PART = "top"

CALL_S = 1.4                # Sprechblase, Buehne noch leer
FLY_S = 0.9                 # Wurf vom Rand bis zum ersten Aufprall
BOUNCES = ((0.42, 0.20), (0.26, 0.07))   # (Dauer s, Hoehe als Anteil von Finjas Bildhoehe)
WOBBLE_S = 0.75
OPEN_S = 0.22
EMERGE_S = 0.75
BALL_GONE_S = (0.12, 0.45)  # nach dem Aufklappen: Ball schrumpft von .. bis (s ab Beginn des Herauswachsens)

ENTRY_LIFT = 0.45           # Ball kommt in dieser Hoehe (Anteil Bildhoehe) ueber den Rand
PEAK_LIFT = 0.75            # Scheitel der Wurfbahn
BOUNCE_DRIFT = 0.25         # so weit (Anteil Bildhoehe) rollt er beim Springen noch zur Mitte
SPIN_TURNS = 3.0            # Umdrehungen im Flug; danach steht er aufrecht (Emblem nach vorn)
WOBBLE_DEG = 14.0
LID_DEG = 105.0
EMERGE_OVERSHOOT = 1.6      # "Back"-Kurve: kurz etwas groesser als 1, dann zurueck
FLASH_RISE_S = 0.12         # Lichtblitz beim Aufklappen: steigt am Ende von "open" an ...
FLASH_FADE_S = 0.45         # ... und klingt nach dem Herauswachsen-Beginn ab

PHASES = ("call", "fly", "bounce", "wobble", "open", "emerge", "done")


@dataclass
class IntroFrame:
    phase: str
    x: float                # Ballmitte, Buehnen-px
    lift: float             # Ball ueber dem Boden, px (0 = liegt auf)
    spin: float             # Drehung um die Blickachse, Grad (positiv = gegen den Uhrzeigersinn)
    lid: float              # Deckel offen, Grad
    ball: float             # Ballgroesse 0..1 (0 = weg)
    finja: float            # Finjas Groesse 0..1+ (0 = noch im Ball)
    visible_ball: bool
    flash: float = 0.0      # Lichtblitz 0..1 (die App malt ihn ueber den Ball)


def _ease_out(u):
    return 1.0 - (1.0 - u) ** 3


def _back(u, s=EMERGE_OVERSHOOT):
    u -= 1.0
    return 1.0 + (s + 1.0) * u ** 3 + s * u ** 2


def _arc(u, start, peak):
    """Wurfparabel von Hoehe start (u=0) nach 0 (u=1) mit Scheitel peak (> start)."""
    # h(u) = a u^2 + b u + start, h(1) = 0, max = peak  ->  a^2 + a (4 peak - 2 start) + start^2 = 0
    p = 4.0 * peak - 2.0 * start
    a = (-p - math.sqrt(max(p * p - 4.0 * start * start, 0.0))) / 2.0
    b = -(a + start)
    return a * u * u + b * u + start


class BallIntro:
    """side = -1: kommt von links, +1: von rechts. Alle Laengen in Buehnen-px."""

    def __init__(self, side, stage_width, land_x, image_height, ball_radius_px):
        self.side = -1 if side < 0 else 1
        self.land_x = float(land_x)
        self.h = float(image_height)
        self.r = float(ball_radius_px)
        self.start_x = -2.0 * self.r if self.side < 0 else stage_width + 2.0 * self.r
        self.touch_x = self.land_x + self.side * BOUNCE_DRIFT * self.h   # erster Aufprall, noch vor der Mitte
        self.t_fly = CALL_S
        self.t_bounce = self.t_fly + FLY_S
        self.t_wobble = self.t_bounce + sum(d for d, _h in BOUNCES)
        self.t_open = self.t_wobble + WOBBLE_S
        self.t_emerge = self.t_open + OPEN_S
        self.t_done = self.t_emerge + max(EMERGE_S, BALL_GONE_S[1], FLASH_FADE_S)

    @property
    def duration(self):
        return self.t_done

    def at(self, t):
        motion_end = self.t_wobble
        spin_left = 1.0 - min(max((t - self.t_fly) / (motion_end - self.t_fly), 0.0), 1.0)
        # Ballrollen: rechtsherum, wenn er nach rechts fliegt; laeuft aus und steht am Ende aufrecht.
        spin = self.side * 360.0 * SPIN_TURNS * spin_left ** 2
        if t < self.t_fly:
            return IntroFrame("call", self.start_x, ENTRY_LIFT * self.h, 0.0, 0.0, 1.0, 0.0, False)
        if t < self.t_bounce:
            u = (t - self.t_fly) / FLY_S
            x = self.start_x + (self.touch_x - self.start_x) * u
            lift = _arc(u, ENTRY_LIFT * self.h, PEAK_LIFT * self.h)
            return IntroFrame("fly", x, max(lift, 0.0), spin, 0.0, 1.0, 0.0, True)
        if t < self.t_wobble:
            u_all = (t - self.t_bounce) / (self.t_wobble - self.t_bounce)
            x = self.touch_x + (self.land_x - self.touch_x) * _ease_out(u_all)
            local, lift = t - self.t_bounce, 0.0
            for dur, height in BOUNCES:
                if local < dur:
                    u = local / dur
                    lift = 4.0 * height * self.h * u * (1.0 - u)
                    break
                local -= dur
            return IntroFrame("bounce", x, lift, spin, 0.0, 1.0, 0.0, True)
        if t < self.t_open:
            u = (t - self.t_wobble) / WOBBLE_S
            rock = WOBBLE_DEG * math.sin(2.0 * math.pi * 2.0 * u) * (1.0 - u)
            return IntroFrame("wobble", self.land_x, 0.0, rock, 0.0, 1.0, 0.0, True)
        if t < self.t_emerge:
            u = (t - self.t_open) / OPEN_S
            flash = min(max((t - (self.t_emerge - FLASH_RISE_S)) / FLASH_RISE_S, 0.0), 1.0)
            return IntroFrame("open", self.land_x, 0.0, 0.0, LID_DEG * _ease_out(u), 1.0, 0.0, True, flash)
        if t < self.t_done:
            local = t - self.t_emerge
            finja = _back(min(local / EMERGE_S, 1.0))
            g0, g1 = BALL_GONE_S
            ball = 1.0 - _ease_out(min(max((local - g0) / (g1 - g0), 0.0), 1.0))
            flash = max(0.0, 1.0 - local / FLASH_FADE_S) ** 2
            return IntroFrame("emerge", self.land_x, 0.0, 0.0, LID_DEG, ball, finja, ball > 0.01, flash)
        return IntroFrame("done", self.land_x, 0.0, 0.0, LID_DEG, 0.0, 1.0, False)
