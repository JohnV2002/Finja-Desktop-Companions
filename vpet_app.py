"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  vpet_app
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Hauptprogramm: das Pet-Fenster mit Bewegung, Physik, Szenen, Menues, Stimme und 3D-Darstellung.

  New in v0.10.0:
    - Arbeiten mit "animation": Finja sitzt so lange am Schreibtisch (Texten, Bugs fixen, Streamen, Forschen, Lernen, Kalligraphie),
      beim Malen lernen steht sie an der Staffelei, beim Bildschirm putzen wischt sie
      Pfotenabdruecke von der Scheibe, beim Seilspringen kreist ein Seil um ihre Haende
      und beim Zocken sitzt sie mit Kuscheldecke im Sitzsack.
    - Neue Idle-Geste: Seifenblasen pusten.
    - Wange kneifen: auf ihre Wange druecken und ziehen.
    - Langeweile: Kuemmert sich laenger niemand um sie, seufzt sie und kickt ein Steinchen weg.
    - Umschauen: Beim Herumstehen haelt sie manchmal Ausschau, vor allem gelangweilt.
    - Herz: Ist sie gluecklich, malt sie manchmal ein Herz in die Luft und zwinkert (auch beim Streicheln).
    - Neujahr: Um Mitternacht (oder beim ersten Start im Januar) feiert sie mit Wunderkerze und Feuerwerk.
    - Ernst reden: Beim Sprechen verschraenkt sie manchmal die Arme und schaut skeptisch.
    - Hinsetzen und Hocken neu: Fuesse bleiben im Bild, der Rock legt sich auf die Beine.
    - Weichere Animationen: keine zuckenden Arme, sanfte Uebergaenge. Behoben: Fehlermeldung beim Start.
    - Seifenblasen: Stab wird eingetunkt, beides liegt richtig in der Hand. Gaehnen mit Mund, Schwamm statt Handschuh.
    - Tanzen nur noch zu Musik, nicht mehr zu YouTube-Videos, Filmen und Spielen (einstellbar).
    - Finjas Modell: saubere Streifen an Kragen und Aermeln, keine Dellen in den Aermeln, Scheitel und Haar ausgebessert.
    - Knie umarmen: Manchmal kuschelt sie sich mit angezogenen Knien in eine Decke, vor allem traurig oder muede.
    - Start: Finja kommt durch eine Tuer. Beenden: Neben ihr klappt ein Karton auf, und sie springt hinein.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Hauptprogramm: das Pet-Fenster mit Bewegung, Physik, Szenen, Menues, Stimme und 3D-Darstellung.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import sys
import os
import math
import datetime
import json
import logging
import random
import threading
import time
from collections import deque

if __name__ == "__main__":
    # Cache, Einstellungen, Spielstand usw. liegen relativ zum Programmordner: so startet sie von ueberall
    # (Verknuepfung, Explorer, anderer Arbeitsordner) gleich.
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
from PySide6.QtWidgets import QApplication, QMainWindow, QLabel, QWidget, QMenu, QMessageBox
from PySide6.QtGui import QIcon, QPixmap, QTransform, QAction, QColor, QCursor, QPainter, QRadialGradient
from PySide6.QtCore import Qt, QTimer, QRect, QThread, Signal, QPoint, QPointF, QElapsedTimer

from exceptions import (
    AnimationDecisionError,
    AudioMeterError,
    AnimationLoadError,
    ApplicationStartupError,
    ConfigurationSaveError,
    DependencyUnavailableError,
    DisplaySyncError,
    Model3DLoadError,
    OmniCommentError,
    Render3DError,
    RuntimeTickError,
    report_error,
)

# NEU: Stat-Engine (Level, EXP, Geld, Beduerfnisse) -- 1:1 nach Original-VPet
from pet_stats import PetStats, TIME_PASS, TICK_SECONDS, FEELING_MAX, MODE_HAPPY, MODE_ILL, MODE_POOR
import pet_stats
import mod_loader
from pet_menus import FoodMenu, WorkMenu
from dynamic_animation import DynamicAnimations, WALL_CLIMB_FPS, WALL_CLIMB_KEY, WALL_SOURCE_KEY

# NEU: Sleep States importieren
from pet_logic import DecisionContext, PetLogic, STATE_IDLE_SAFE_LOOP, STATE_IDLE_ONE_SHOT, \
    STATE_START_ANIM, STATE_SHUTDOWN_ANIM, \
    STATE_FALLING, STATE_LANDING, STATE_WALKING, STATE_CLIMBING_WALL, \
    STATE_CLIMBING_CEILING, STATE_FLYING, DEFAULT_ANIMATION_SPEED, \
    STATE_ACTION_START, STATE_ACTION_LOOP, STATE_ACTION_END, \
    STATE_JUMPING, STATE_SLEEP_START, STATE_SLEEP_LOOP, STATE_SLEEP_END

# NEU: Stimme (Whisper -> Fake-Finja -> Qwen3-TTS)
from pet_settings import FPS_CHOICES, NAME_MAX, PetSettings, STAGE_LIMITS
import pet_dialogue
import audio_meter
from voice import tts_client, stt_client, brain, lipsync
from voice.bubble_widget import SpeechBubble
from voice.mic_calibration_dialog import MicCalibrationDialog
from voice.workers import SpeakOnceWorker, VoiceTurn, VoiceWorker
from hover_toolbar import HoverToolbar
from settings_dialog import SettingsDialog
from about_dialog import AboutDialog
from loading_screen import LoadingScreen
from shop_icons import ShopIcons
import analytics
import app_info
import ui_text
from ui_text import tr
from walk_tail import WalkTail
from render3d.finja3d import Finja3D, VIEW_HEIGHT_M, FEET_MARGIN
from render3d import props3d
import ball_intro
import vsync_clock
import app_paths
import autostart
import screen_binding

# Omni (Bildschirm-Bewusstsein) braucht zusaetzliche Abhaengigkeiten
# (mss/pygetwindow/rapidocr) -- fehlen die, soll das Pet trotzdem starten,
# nur ohne Omni-Feature (siehe Settings-Dialog: Sektion zeigt dann nur einen Hinweis).
try:
    from voice.omni_service import OmniService
    from voice import omni_ocr
    from voice.omni_log import log as omni_log
    OMNI_AVAILABLE = True
except ImportError as e:
    OmniService = None
    OMNI_AVAILABLE = False
    report_error(DependencyUnavailableError(
        "Omni ist wegen einer fehlenden optionalen Abhaengigkeit nicht verfuegbar.",
        module="omni.import",
        cause=e,
    ))

MIN_CHATTER_INTERVAL_MS = 90_000
MAX_CHATTER_INTERVAL_MS = 240_000
logger = logging.getLogger(__name__)


class OmniCommentWorker(QThread):
    """Beobachtet die Omni-Timeline (finja_screen.db) und laesst Finja
    spontan kommentieren -- Ersatz fuer finja-omni-test/bubble.py, aber ohne
    eigenes TTS/Bubble-Handling: erzeugt nur den Text, VPetWindow._on_omni_comment
    macht daraus Sprache+Sprechblase ueber die bereits bestehenden Bausteine.

    Trigger-Logik 1:1 aus bubble.py uebernommen: 'switch' (App gewechselt,
    snappy) oder 'ambient' (gleiche App, aber lange nichts gesagt)."""

    comment = Signal(object, str)

    POLL_SEC = 4
    AMBIENT_SEC = 35
    RECENT_SEC = 22
    BACKOFF_SEC = 30
    MAX_BACKOFF_SEC = 600

    def __init__(self, omni_service, get_enabled, get_provider, get_model, get_lang, parent=None):
        super().__init__(parent)
        self._omni_service = omni_service
        self._get_enabled = get_enabled
        self._get_provider = get_provider
        self._get_model = get_model
        self._get_lang = get_lang
        self._stop = threading.Event()
        self._pause_count = 0
        self._last_app = None
        self._last_comment = None
        self._last_comment_time = 0.0
        self._last_wants_fullscreen = False
        self._fail_count = 0          # Fehler in Folge -> wachsende Pause
        self._fail_text = None        # letzte gemeldete Fehlermeldung (keine Wiederholung im Log)
        self._retry_after = 0.0
        self._fail_key = None

    def _note_failure(self, provider, error):
        """Fehlgeschlagener Kommentar: Pause verlaengern (30 s, 60 s, ... max 10 min) und nur neue Fehler melden."""
        self._fail_count += 1
        pause = min(self.MAX_BACKOFF_SEC, self.BACKOFF_SEC * 2 ** (self._fail_count - 1))
        self._retry_after = time.time() + pause
        self._fail_key = (provider, self._get_model())
        self._last_comment_time = time.time()
        text = str(error.cause)
        if text != self._fail_text:
            self._fail_text = text
            error.context["retry_in_s"] = int(pause)
            report_error(error)
        else:
            omni_log("FEHLER", f"gleicher Fehler wie zuvor ({self._fail_count}x), naechster Versuch in {int(pause)} s")

    def stop(self):
        self._stop.set()

    def pause(self):
        self._pause_count += 1

    def resume(self):
        self._pause_count = max(0, self._pause_count - 1)

    @property
    def _paused(self):
        return self._pause_count > 0

    def run(self):
        previous_session = None
        while not self._stop.wait(self.POLL_SEC):
            if self._paused or not self._get_enabled():
                continue
            session = self._omni_service.active_session()
            if session is None:
                continue
            if session is not previous_session:
                previous_session = session
                self._last_app = None
                self._last_comment = None
                self._last_comment_time = 0.0
                self._last_wants_fullscreen = False
            app = self._omni_service.peek_last_app()
            if self._retry_after and (self._get_provider(), self._get_model()) != self._fail_key:
                self._fail_count, self._fail_text, self._retry_after = 0, None, 0.0   # anderes Modell: sofort neu
            if not app or time.time() < self._retry_after:
                continue

            # Fullscreen-Nag hat Vorrang: steigendes Signal (aus->an), nicht
            # bei jedem Tick -- sonst nervt Finja dauerhaft statt einmal.
            wants_fs = self._omni_service.peek_wants_fullscreen()
            fullscreen_nag = wants_fs and not self._last_wants_fullscreen
            self._last_wants_fullscreen = wants_fs

            if fullscreen_nag:
                reason = "fullscreen_nag"
            elif app != self._last_app:
                reason = "switch"
            elif time.time() - self._last_comment_time >= self.AMBIENT_SEC:
                reason = "ambient"
            else:
                reason = None
            if not reason:
                continue
            omni_log("TRIGGER", f"{reason} app={app}")

            ctx = self._omni_service.get_context(seconds=self.RECENT_SEC)
            # Direkt nach einem App-Wechsel steht in der DB oft erstmal nur die
            # Kopfzeile "[HH:MM] AppTitel" (OCR/Vision fuer die neue App sind
            # noch nicht durchgelaufen) -- das passiert den <8-Zeichen-Check
            # locker, ist aber KEINE echte Beobachtung. Ohne die zwingt die
            # "greif ein konkretes Detail auf"-Anweisung das Modell, sich
            # Zahlen/Farben/Details aus dem Nichts auszudenken.
            has_observation = ctx and ("(gesehen)" in ctx or "(gelesen)" in ctx)
            if not has_observation:
                omni_log("SKIP", f"Noch keine echte Beobachtung, nur App-Wechsel (app={app})")
                self._last_app = app
                continue
            omni_log("KONTEXT", f"[{reason}] {len(ctx)}Z -> ...{ctx[-150:].strip()}")

            nudge = None
            if reason == "fullscreen_nag":
                nudge = ("Der Nutzer schaut das Video gerade NICHT im Vollbild -- nerv "
                         "kurz und suess, dass auf Vollbild gewechselt werden soll (du "
                         "willst mitschauen!).")

            provider = self._get_provider()
            model = self._get_model()
            # avoid nur bei 'ambient' (gleicher Screen, nur lange nichts gesagt) --
            # bei 'switch'/'fullscreen_nag' ist der Screen-Kontext schon frisch,
            # ein Anti-Repeat-Hinweis wuerde da nur unnoetig aufs alte Thema
            # anchoren (siehe _screen_context_block).
            avoid = self._last_comment if reason == "ambient" else None
            if self._stop.is_set() or self._omni_service.active_session() is not session:
                continue
            try:
                text = brain.ask(
                    "", screen_context=ctx, avoid=avoid, lang=self._get_lang(),
                    provider=provider, model=model, nudge=nudge,
                    stream_mode=self._omni_service.effective_stream_mode(),
                )
            except Exception as cause:
                self._note_failure(provider, OmniCommentError("Bildschirm-Kommentar fehlgeschlagen.",
                                                              provider=provider, cause=cause))
                self._last_app = app
                continue

            if self._stop.is_set() or self._omni_service.active_session() is not session:
                continue
            self._fail_count = 0
            self._fail_text = None
            omni_log("FINJA", f"[{provider}/{model or 'default'}] {text}")
            self._last_comment = text
            self._last_app = app
            self._last_comment_time = time.time()
            self.comment.emit(session, text)


# --- Konfiguration ---
CACHE_ORDNER = "Cache"
MANIFEST_DATEI = os.path.join(CACHE_ORDNER, "cache_manifest.json")
SCALE_FACTOR = 0.3 # HIER GEÄNDERT AUF 0.3!
FPS = 30   # Schritte der Spiel-Logik pro Sekunde (Physik, Laufen, 2D-Bilder) -- fest, egal wie schnell gezeichnet wird
SIM_DT = 1.0 / FPS
SIM_CATCH_UP = 5   # hing der Hauptthread, werden hoechstens so viele Schritte nachgeholt (dann weiter ab jetzt)

# Globale "Bühnen"-Dimensionen
BUEHNEN_BREITE = 800
BUEHNEN_HOEHE = 600

# Pet-Dimensionen (Startwerte)
SCALED_PET_WIDTH = 400 
SCALED_PET_HEIGHT = 400
SCALED_PET_CENTER_X = SCALED_PET_WIDTH // 2
SCALED_PET_CENTER_Y = SCALED_PET_HEIGHT // 2

# --- Pacing ---
MIN_IDLE_TIME_BEFORE_DECISION = 5000 
MAX_IDLE_TIME_BEFORE_DECISION = 10000
MIN_IDLE_TIME_FIRST_DECISION = 5000
MAX_IDLE_TIME_FIRST_DECISION = 10000
MIN_ACTION_LOOP_DURATION = 5000  
MAX_ACTION_LOOP_DURATION = 10000 

# --- Welt ---
MARGIN = 50 
GROUND_Y = 400 
CEILING_Y = MARGIN - SCALED_PET_CENTER_Y 
WALL_LEFT_X = MARGIN - SCALED_PET_CENTER_X 
WALL_RIGHT_X = BUEHNEN_BREITE - SCALED_PET_CENTER_X - MARGIN 

GRAVITY = 2
WALK_SPEED = 1.6
WALK_ANIMATION_FPS = 12
CLIMB_SPEED = 2
WALL_APPROACH_SPEED = 6
WALL_CLIMB_DISTANCE = 190         # Mindesthoehe (px); frueher die feste Hoehe fuer die 600er-Buehne
WALL_CLIMB_SHARE = (0.55, 0.95)   # so viel der freien Wandhoehe klettert sie (zufaellig je Mal)
WALL_CLIP_WAIT_MS = 1500
WALL_GRIP_X = 0.26
FLOOR_OFFSET = 300
JUMP_FORCE_X = 5

# --- Echtzeit-3D ---
# Das 3D-Modell kommt aus der gewaehlten Figur (Einstellung "character", Mods unter mods/).
# Im 3D-Modus laeuft sie schneller, damit die Fuesse beim Lauf-Clip nicht rutschen.
WALK_SPEED_3D = 3.5
# Fliegen von der Wand (3D, Mod-Animation "fly"): wie im OG-VPet gleitet sie schraeg nach unten statt
# zu fallen und rollt sich beim Landen ab (Phase C), dabei rutscht sie noch etwas weiter.
FLY_ANIMATION = "fly"
CEILING_ANIMATION = "ceiling"
PEEK_ANIMATION = "peek"
LIMP_ILL, LIMP_POOR = 1.0, 0.55   # wie stark sie humpelt: krank / schlechter Zustand (nur 3D)
LIMP_SLOW = 0.45             # so viel langsamer laeuft sie bei vollem Humpeln
# Mod-Animationen ohne eigene Bewegung ("Szenen": A, B eine Weile, C). Alle nur in 3D, ohne 3D bleibt alles wie bisher.
STARTUP_ANIMATION, SHUTDOWN_ANIMATION, SLEEP_ANIMATION = "startup", "shutdown", "sleep"
STARTUP_DOOR_ANIMATION = "startup_door"   # normaler Start: sie kommt durch eine Tuer ("startup" gehoert zum Ball-Intro)
STARTUP_WAVE_S = 1.8         # so lange winkt sie beim Start
STARTUP_DOOR_WAVE_S = 1.3    # ... und nachdem sie aus der Tuer gehuepft ist
SHUTDOWN_WAVE_S = 0.9        # ... und beim Beenden, bevor sie in den Karton springt und das Fenster zugeht
SHUTDOWN_MAX_MS = 8000       # spaetestens dann geht das Fenster zu, auch wenn die Animation haengt
PET_HEAD_ANIMATION, PET_BODY_ANIMATION = "pet_head", "pet_body"
PET_HEAD_SHARE = 0.30        # Klick im oberen Bilddrittel = Kopf streicheln, darunter = Koerper
PET_LOOP_S = 1.6             # so lange haelt die Streichel-Reaktion (jeder Klick verlaengert)
# Wange kneifen: auf die Wange druecken und ziehen (oder halten). Der Name der Animation sagt, welche Wange sie sich
# reibt, wenn sie nach rechts schaut; nach links wird gespiegelt (_pinch_animation).
PINCH_ANIMATIONS = {"L": "pinch_left", "R": "pinch_right"}
PINCH_SLIP_M = 0.35          # weiter weg gezogen rutscht einem die Wange aus den Fingern
PINCH_POUT_S = 2.4           # so lange schmollt sie danach
# Debug-Anzeige an (Taste D): Tasten 1-9 und 0 spielen diese Szenen sofort ab, mit Umschalt die zweite Reihe.
DEBUG_SCENES = ("bubbles", "heart", "look_around", "bored", "newyear", "idle", "say_serious", "hug_knees", "levelup", "dance",
                "say_self", "say_shining", "say_shy", "hungry", "thirsty", "mood_up", "mood_down", "crawl",
                "work", STARTUP_DOOR_ANIMATION)
DEBUG_IDLE = "idle"          # ebenso: jeder Druck spielt die naechste Geste aus DEBUG_IDLE_ANIMATIONS
DEBUG_IDLE_ANIMATIONS = ("sit", "squat", "yawn", "think", "meow")
DEBUG_WORK = "work"          # kein Animationsname: jeder Druck spielt die naechste Arbeits-Animation aus works.json
HOLD_TAIL_S = 0.4            # Szene mit hold(): so lange nach dem letzten "ja" geht es noch weiter
# Sprech-Gesten (OG "Say"), solange ihre Stimme zu hoeren ist und sie sonst nur steht.
SAY_ANIMATIONS = {"happy": "say_shining", "sad": "say_shy", "ill": "say_shy", "tired": "say_shy"}
SAY_DEFAULT_ANIMATION = "say_self"
SAY_SERIOUS_ANIMATION = "say_serious"   # Arme verschraenkt, skeptischer Blick
SAY_SERIOUS_CHANCE = {"normal": 0.3, "bored": 0.5}   # so oft statt der normalen Geste, nach 3D-Stimmung; sonst nie
# Reaktionen (OG "Switch"): beim Meckern ueber ein Beduerfnis und wenn die Stimmung kippt.
NEED_ANIMATIONS = {"hungry": "hungry", "thirsty": "thirsty", "tired": "yawn"}
NEED_LOOP_S = 2.5
MOOD_UP_ANIMATION, MOOD_DOWN_ANIMATION = "mood_up", "mood_down"
MOOD_DOWN_LOOP_S = 2.0
MOOD_ORDER = (MODE_ILL, MODE_POOR, "Nomal", MODE_HAPPY)   # schlecht -> gut
LEVELUP_ANIMATION, LEVELUP_LOOP_S = "levelup", 2.0
# Tanzen zur Musik: nur der Spitzenpegel der Tonausgabe wird gelesen (audio_meter), alle MUSIC_POLL_MS.
DANCE_ANIMATION = "dance"
MUSIC_POLL_MS = 100
MUSIC_PEAK = 0.02            # ab diesem Pegel (0..1) zaehlt ein Messwert als "Ton laeuft"
MUSIC_WINDOW_S = 5.0         # ueber so viele Sekunden wird geschaut ...
MUSIC_START_SHARE = 0.92     # ... und so viel davon muss laut sein (Sprache hat mehr Pausen als Musik)
MUSIC_KEEP_SHARE = 0.7       # weitertanzen, solange es noch so viel ist
DANCE_MAX_S = 40.0           # laengstens so lange am Stueck ...
DANCE_COOLDOWN_S = 60.0      # ... dann so lange Pause, bevor sie wieder anfaengt
# Gangarten (nur 3D): manchmal rennen (Clip "Running") oder krabbeln (Animation "crawl") statt gehen.
RUN_CHANCE = {"happy": 0.3, "normal": 0.12, "bored": 0.08}   # nach 3D-Stimmung; sonst nie
CRAWL_ANIMATION = "crawl"
CRAWL_CHANCE = 0.08
CRAWL_MAX_SHARE = 0.35       # nur kurze Wege (Anteil der Buehnenbreite) -- Krabbeln ist langsam
CRAWL_SPEED_SHARE = 0.25     # Krabbeltempo im Vergleich zum Gehen
RAISE_STILL_ANIMATION = "raised_still"
RAISE_STILL_S = 0.6          # so lange die Maus still -> sie haengt ruhig statt zu zappeln
# Essen/Trinken nach dem Kaufen (3D): Animation aus dem Shop-Eintrag ("animation"), sonst nach Typ und Griff.
# Das Prop ("prop") liegt dabei in ihrer Hand; ohne Prop spielt die Animation mit leerer Hand.
EAT_ANIMATION, EAT_PLATE_ANIMATION, DRINK_ANIMATION, GIFT_ANIMATION = "eat", "eat_plate", "drink", "gift"
FOOD_LOOP_S = {EAT_ANIMATION: 3.2, EAT_PLATE_ANIMATION: 4.4, DRINK_ANIMATION: 2.8}
FOOD_LOOP_DEFAULT_S = 3.0
FOOD_LOOP_TRIM_S = 0.1       # andere Essens-Animationen: B genau einmal (Bissen fuer Bissen), knapp vor dem Ende nach C
IDLE_ANIM_CHANCE = 0.3       # so oft wird aus "einfach stehen" eine Idle-Geste
# id: (Gewicht, Schleifendauer B in s oder None = B genau einmal ganz, 3D-Reaktion dazu)
IDLE_ANIMATIONS = {
    "yawn": (1.0, None, "tired"),
    "squat": (1.0, (4.0, 9.0), None),
    "sit": (1.0, (8.0, 16.0), None),
    "think": (0.8, (3.0, 6.0), None),
    "meow": (0.8, (2.0, 4.0), "joy"),
    "look_around": (0.9, None, None),
    "bored": (0.4, None, None),
    "hug_knees": (0.5, None, None),
    "heart": (0.3, None, None),
    "bubbles": (0.6, None, "joy"),       # Seifenblasen: nie mitten in der Schleife aufhoeren, sonst verschwinden sie
}
NEWYEAR_ANIMATION = "newyear"   # Wunderkerze, Raketen, Feuerwerk: einmal im Jahr
NEWYEAR_DAYS = 3             # war sie um Mitternacht aus, holt sie es bis zum 3. Januar nach
NEWYEAR_RETRY_MS = 1000      # faellig, aber gerade beschaeftigt: so oft neu versuchen
NEWYEAR_CHECK_MS = 3600000   # sonst schaut sie stuendlich auf den Kalender (und genau um Mitternacht)
BORED_ANIMATION = "bored"    # seufzt, laesst die Arme baumeln und kickt ein Steinchen weg
BORED_LINE_CHANCE = 0.4      # so oft sagt sie dabei etwas (nur, wenn ihr wirklich langweilig ist)
HUG_KNEES_ANIMATION = "hug_knees"   # sitzt mit angezogenen Knien in der Kuscheldecke
HUG_KNEES_LINE_CHANCE = 0.3  # so oft sagt sie dabei etwas
HEART_ANIMATION = "heart"    # malt ein Herz in die Luft und zwinkert
HEART_PET_CHANCE = 0.35      # so oft kommt das Herz, wenn man sie bei voller Stimmung streichelt
PEEK_CHANCE = 0.2            # so oft wird aus einem Spaziergang "zum Rand und hervorlugen" (nur 3D)
PEEK_EDGE_M = 0.15           # so weit (Modell-Meter) steht ihre Mitte hinter dem Rand
PEEK_SECONDS = (5.0, 10.0)   # so lange lugt sie, bevor sie wieder rauskommt
CEILING_CHANCE = 0.4         # so oft klettert sie ganz hoch und hangelt an der Decke weiter (nur 3D)
CEILING_SPEED_M = 0.33       # Hangel-Tempo in Modell-Metern pro Sekunde (passt zur Hand-ueber-Hand-Schleife)
CEILING_SHARE = (0.25, 0.7)  # so weit (Anteil der Buehnenbreite) hangelt sie, dann laesst sie los
CEILING_GRIP_SHARE = 0.03    # Haende ein Stueck ueber dem Bildschirmrand -> sie haelt sich an der Kante fest
CEILING_SETTLE_PX = 4        # so schnell rutscht das Bild vom Kletter-Ende an die Kante (px pro Takt)
CEILING_START_S = 0.4        # Phase A (Greifen) -- erst danach geht es seitwaerts
FLY_CHANCE = 0.65            # so oft fliegt sie nach dem Klettern ab, sonst faellt sie wie bisher
FLY_SPEED_X = 7.0            # Gleittempo, px pro Takt
FLY_PUSH_X = 15.0            # Abstoss von der Wand: Anfangstempo, bremst auf FLY_SPEED_X ab
FLY_PUSH_UP = 5.0            # ... und ein kleiner Hopser nach oben (px pro Takt)
FLY_PUSH_DECAY = 0.93        # pro Takt: wie schnell der Abstoss ins Gleiten uebergeht
FLY_GRAVITY_SHARE = 0.12     # Anteil der Schwerkraft im Gleitflug
FLY_MAX_SINK = 3.2           # hoechste Sinkgeschwindigkeit (px pro Takt)
LAND_SLIDE_SHARE = 0.6       # so viel Tempo nimmt sie in die Rolle mit
LAND_FRICTION = 0.9          # Abbremsen waehrend der Rolle (pro Takt)
# Hochheben (wie Raise im OG-VPet): auf Finja druecken und halten (pickup_hold_ms) oder gleich ziehen.
# Sie haengt dann am Mauszeiger und zappelt (Animation "raised"); loslassen wirft sie mit dem Mausschwung.
STATE_RAISED = "STATE_RAISED"
STATE_PEEKING = "STATE_PEEKING"   # hinter dem Bildschirmrand versteckt, lugt hervor (OG SideHide)
STATE_ANIM_3D = "STATE_ANIM_3D"   # spielt eine Mod-Animation als Szene (Start, Gesten, Streicheln)
STATE_BALL_INTRO = "STATE_BALL_INTRO"   # Easter Egg beim Start: Ball fliegt herein, Finja kommt heraus (ball_intro)
RAISE_ANIMATION = "raised"
RAISE_DRAG_PX = 5            # ab so viel Ziehen (Manhattan-Abstand) wird aus dem Klick ein Hochheben
THROW_WINDOW_S = 0.09        # Wurf-Tempo aus den letzten so vielen Sekunden Mausbewegung
VSYNC_WATCHDOG_MS = 100      # so oft schaut der Wachhund nach, ob noch VBlanks kommen
VSYNC_STALL_S = 0.25         # so lange ohne VBlank-Takt -> Ersatz-Timer, bis sie wiederkommen
# Texturqualitaet "Automatisch": bis zu dieser Bildhoehe (echte Pixel) reicht 2K bzw. 4K.
TEXTURE_AUTO_TIERS = ((700, 2048), (1400, 4096))
TEXTURE_MAX = 8192
TEXTURE_RELOAD_DELAY_MS = 900
SCREEN_REFIT_DELAY_MS = 300
SCALE_RANGE = (0.1, 1.0)  # wie der Groessenregler (10-100)
VOICE_RELEASE_RETRY_MS = 1000
BORED_AFTER_MIN = 8.0   # so lange ohne Interaktion -> Finja wirkt gelangweilt (3D)

# In welchen Zustaenden eine Mod-Animation laufen darf; sonst blendet sie aus.
ANIMATION_STATES = {FLY_ANIMATION: (STATE_FLYING, STATE_LANDING), RAISE_ANIMATION: (STATE_RAISED,),
                    RAISE_STILL_ANIMATION: (STATE_RAISED,), CRAWL_ANIMATION: (STATE_WALKING, STATE_ANIM_3D),
                    CEILING_ANIMATION: (STATE_CLIMBING_CEILING,), PEEK_ANIMATION: (STATE_PEEKING,),
                    SHUTDOWN_ANIMATION: (STATE_SHUTDOWN_ANIM,),
                    SLEEP_ANIMATION: (STATE_SLEEP_START, STATE_SLEEP_LOOP, STATE_SLEEP_END)}
# Alle anderen Animationen laufen als Szene in STATE_ANIM_3D.

STATE_3D_MODES = {
    STATE_WALKING: "walk",
    STATE_FALLING: "fall",
    STATE_JUMPING: "fall",
    STATE_FLYING: "fall",        # die Pose kommt aus der Animation "fly"
    STATE_RAISED: "fall",        # ... bzw. "raised"
    STATE_CLIMBING_WALL: "climb",
    STATE_CLIMBING_CEILING: "fall",   # Pose aus der Animation "ceiling"
    STATE_SLEEP_START: "sleep",
    STATE_SLEEP_LOOP: "sleep",
    STATE_SLEEP_END: "sleep",
}


class VPetWindow(QMainWindow):
    def __init__(self, manifest, settings=None, mods=None, progress=None):
        """settings/mods: schon geladen (Ladebildschirm in __main__), sonst hier. progress(key, done, total):
        Fortschritt fuer den Ladebildschirm."""
        super().__init__()
        self._progress = progress or (lambda key, done=0, total=0: None)
        self.setWindowTitle(tr("window.title", app=app_info.APP_NAME))

        self.settings = settings or PetSettings.load()
        # Mods zuerst: Shop, Jobs und Figur kommen daraus (mods/0000_core ist Finja selbst).
        self.mods = mods or mod_loader.load_mods(disabled=self.settings.get("mods_disabled"))
        pet_stats.use_content(self.mods.foods(), self.mods.works())
        brain.configure(persona=self.settings.get("persona_prompt"), name=self.settings.get("name"))
        self.resize(self.settings.get("stage_width"), self.settings.get("stage_height"))
        self._settings_save_timer = QTimer(self)
        self._settings_save_timer.setSingleShot(True)
        self._settings_save_timer.setInterval(350)
        self._settings_save_timer.timeout.connect(self._flush_settings)

        self.mood = "Nomal"
        self.current_scale_factor = self.settings.get("scale") * screen_binding.size_factor(self.monitor_screen())
        self._scale_target = self.current_scale_factor
        self.current_gravity = GRAVITY
        self.current_walk_speed = WALK_SPEED
        self.current_opacity = self.settings.get("opacity")
        self.bg_color = (0, 255, 0) if self.settings.get("streamer_mode") else (85, 85, 85)

        self.BUEHNEN_BREITE = self.settings.get("stage_width")
        self.BUEHNEN_HOEHE = self.settings.get("stage_height")
        
        self.ground_y = self.BUEHNEN_HOEHE - FLOOR_OFFSET
        
        self.ceiling_y = MARGIN - SCALED_PET_CENTER_Y
        self.wall_left_x = MARGIN - SCALED_PET_CENTER_X
        self.wall_right_x = self.BUEHNEN_BREITE - MARGIN - SCALED_PET_CENTER_X
        
        self.pet_width = SCALED_PET_WIDTH
        self.pet_height = SCALED_PET_HEIGHT
        
        self.WALL_LEFT_X = self.wall_left_x
        self.WALL_RIGHT_X = self.wall_right_x
        self.SCALED_PET_WIDTH = self.pet_width

        self.manifest = manifest
        self.animations_data = manifest
        self.logic = PetLogic(manifest, self.mood)
        self.dynamic_animations = DynamicAnimations(app_paths.data_path("cache", "generated"))
        self._wall_clock = QElapsedTimer()
        self._wall_clip_started = False

        # NEU: Stats laden (oder neues Spiel bei Level 1)
        self.stats = PetStats.load()
        self._landing_until = None    # Ende der 3D-Landerolle (monotonic) oder None
        self._raise_candidate = False   # Maus auf Finja gedrueckt, noch nicht hochgehoben
        self._pinch_candidate = None    # (Wange, x, y): Maus auf ihre Wange gedrueckt, noch nicht gezogen
        self._pinch_held = False        # gekniffen; bleibt True bis zum Loslassen der Maustaste
        self._raise_offset = (0.0, 0.0)
        self._raise_track = deque(maxlen=12)   # (Zeit, x, y) fuer den Wurf
        self._wall_climb_distance = WALL_CLIMB_DISTANCE   # je Klettern neu (Anteil der freien Wand)
        self._wall_to_ceiling = False     # dieses Mal ganz hoch und an der Decke weiter
        self._ceiling_left = 0.0          # so viele px hangelt sie noch
        self._ceiling_clock = QElapsedTimer()
        self._peek_pending = False        # laeuft gerade zum Versteck am Rand
        self._peek_side = 1               # an welchem Rand (-1 links, 1 rechts)
        self._peek_until = 0.0            # bis dahin lugt sie (time.monotonic)
        self._peek_leave_at = None        # Phase C laeuft, danach geht sie wieder rein
        self._scene = None                # laufende Szene (_play_scene)
        self._debug_work = 0              # Debug: welche Arbeits-Animation als naechste drankommt
        self._debug_idle = 0              # ... und welche Geste aus DEBUG_IDLE_ANIMATIONS
        self._intro = None                # laufendes Ball-Intro (ball_intro), sonst None
        self._mood_seen = False           # erster Mood-Abgleich nach dem Start spielt keine Reaktion
        self._gait = "walk"               # walk / run / crawl (nur 3D)
        self._gait_wait_until = 0.0       # Krabbeln: erst hinknien (Phase A), dann losbewegen
        self._raise_moved_at = 0.0        # letzte Mausbewegung beim Hochheben
        self._music_meter = None          # audio_meter.PeakMeter, solange Tanzen zur Musik an ist
        self._music_samples = deque(maxlen=max(1, round(MUSIC_WINDOW_S * 1000 / MUSIC_POLL_MS)))
        self._dance_after = 0.0           # vorher nicht wieder anfangen zu tanzen
        self._music_timer = QTimer(self)
        self._music_timer.timeout.connect(self._poll_music)
        self._autosave_counter = 0
        self._last_interaction = time.monotonic()  # fuer Mood-Drift
        self.work_menu = None
        self.food_menu = None
        self._say_text = ""           # kleine transiente Statusmeldung (HUD)
        self._say_until = 0.0
        self._last_complaint_time = {}  # Kategorie -> monotonic-Zeitstempel (Anti-Spam)

        self.current_walk_target_x = None
        self.current_walk_direction = 1
        self.is_walking_to_climb = False
        self.current_action_base = None
        
        # NEU: Phase für das Laufen (A=Start, B=Loop, C=Ende)
        self.current_walk_phase = None 

        self.pixmap_cache = {}
        self.frame_cache = {}
        self._last_frame_sig = None

        window_flags = Qt.WindowType.FramelessWindowHint
        if self.settings.get("always_on_top"):
            window_flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(window_flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        if self.settings.get("click_through"):
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        
        self.stage_widget = QWidget()
        self.setCentralWidget(self.stage_widget)
        self.update_background_opacity()

        self.walk_tail = WalkTail(self.stage_widget)
        self._walk_tail_clock = QElapsedTimer()
        self._walk_tail_clock.start()
        self.pet_label = QLabel(self.stage_widget)
        self.walk_tail.stackUnder(self.pet_label)
        self.pet_label.setStyleSheet("border: 0px; background: transparent;")
        self.pet_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hover_toolbar = HoverToolbar(self)
        self.bubble = SpeechBubble()

        # --- DEBUG HUD ---
        # Nach pet_label erstellt -> liegt im Z-Stack darüber.
        self.show_debug = self.settings.get("debug_mode")
        self.debug_label = QLabel(self.stage_widget)
        self.debug_label.setStyleSheet(
            "color: #00ff88; background-color: rgba(0,0,0,180);"
            "font-family: Consolas, monospace; font-size: 12px; padding: 6px;"
        )
        self.debug_label.move(4, 4)
        self.debug_label.setVisible(self.show_debug)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        # FPS-Messung (gleitendes Fenster über ~0.5s)
        self._fps_clock = QElapsedTimer()
        self._fps_clock.start()
        self._fps_frames = 0
        self._fps_value = 0.0

        self.pet_x = (self.BUEHNEN_BREITE - self.pet_width) // 2
        self.pet_y = self.ground_y # Startet am Boden
        self.pet_x_mid = self.pet_x + (self.pet_width // 2)
        self.pet_y_mid = self.pet_y + (self.pet_height // 2)
        self.pet_vx = 0
        self.pet_vy = 0
        self.pet_direction = 1
        self.is_on_ground = True

        self.animation_index = 0
        self.animation_counter = 0
        self.current_anim_key = None 

        self.current_state = STATE_START_ANIM
        self.current_animation_speed = DEFAULT_ANIMATION_SPEED
        
        start_key = self.logic.get_start_animation()
        initial_key = start_key if start_key else self.logic.get_safe_loop()
        
        if not initial_key: sys.exit(1)

        self.current_anim_key = initial_key
        if not start_key: self.current_state = STATE_IDLE_SAFE_LOOP

        self._set_animation(self.current_anim_key)
        self.finja3d = None
        self._prop_specs = {}          # Prop-id -> (GLB-Pfad, Griff), aus den Mods (beim 3D-Start)
        self._3d_texture = None
        self._3d_clock = QElapsedTimer()
        self._3d_last_pos = None
        # Bildtakt-Messung fuer das Debug-HUD (Taste D): Abstand der Bilder und 3D-Bildzeit, letzte Bilder
        self._tick_ms = deque(maxlen=300)
        self._render_ms = deque(maxlen=300)
        # Feste Logik-Schritte (SIM_DT) unabhaengig von der Bildrate; gezeichnet wird dazwischen interpoliert.
        self._frame_last = None        # perf_counter des letzten Bildes
        self._sim_acc = 0.0            # noch nicht gerechnete Zeit (s)
        self._sim_prev = None          # Position vor dem letzten Logik-Schritt (fuer die Interpolation)
        self._in_sim_step = False      # waehrend eines Schritts wird nicht gezeichnet (einmal pro Bild danach)
        # 3D: Takt vom Bildschirm (VSync) statt QTimer; fertiges Bild wird erst im naechsten Takt gezeigt
        self._vsync = None
        self._vsync_last = 0.0
        self._vsync_watchdog = QTimer(self)
        self._vsync_watchdog.setInterval(VSYNC_WATCHDOG_MS)
        self._vsync_watchdog.timeout.connect(self._check_vsync)
        self._3d_pending = None
        self._texture_timer = QTimer(self)
        self._texture_timer.setSingleShot(True)
        self._texture_timer.setInterval(TEXTURE_RELOAD_DELAY_MS)
        self._texture_timer.timeout.connect(self._reload_3d_if_texture_changed)
        self.settings_dialog = None       # _refit_monitor fragt danach und kann schon beim Laden kommen
        # Bildschirm angeschlossen/abgezogen, Aufloesung oder Taskleiste geaendert -> neu einpassen.
        self._screen_timer = QTimer(self)
        self._screen_timer.setSingleShot(True)
        self._screen_timer.setInterval(SCREEN_REFIT_DELAY_MS)
        self._screen_timer.timeout.connect(self._refit_monitor)
        app = QApplication.instance()
        app.screenAdded.connect(self._watch_screen)
        app.screenRemoved.connect(lambda _screen: self._screen_timer.start())
        for screen in app.screens():
            self._watch_screen(screen)
        self._window_screen_watched = False
        if self.settings.get("monitor"):
            self._fit_stage()  # frei laesst Windows das Fenster wie bisher selbst platzieren
        if self.settings.get("render_3d"):
            self._progress("loading.model")
            self._start_3d(preload=True)
        self._preload_shop_icons()
        self._progress("loading.start")
        self._update_pet_display()

        self.animation_timer = QTimer(self)
        # WICHTIG: PreciseTimer! Sonst rundet Windows die 33ms auf ~46ms
        # (Vielfaches der 15.6ms-Systemauflösung) -> Deckel bei ~21 FPS.
        self.animation_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.animation_timer.timeout.connect(self.update_game_state)
        self.animation_timer.start(self._frame_interval_ms())
        if self.finja3d is not None:
            self._start_vsync()

        self.brain_timer = QTimer(self)
        self.brain_timer.timeout.connect(self.brain_make_decision)
        self.action_timer = QTimer(self)
        self.action_timer.setSingleShot(True)
        self.action_timer.timeout.connect(self.stop_action_loop)
        self._raise_timer = QTimer(self)
        self._raise_timer.setSingleShot(True)
        self._raise_timer.timeout.connect(self._on_raise_hold)

        # NEU: Stat-Tick wie im Original (alle 15s ein FunctionSpend(0.05))
        self.stats_timer = QTimer(self)
        self.stats_timer.timeout.connect(self.update_stats)
        self.stats_timer.start(TICK_SECONDS * 1000)

        if self.current_state == STATE_IDLE_SAFE_LOOP:
             self.brain_timer.start(random.randint(MIN_IDLE_TIME_FIRST_DECISION, MAX_IDLE_TIME_FIRST_DECISION))
        if self.current_state in (STATE_IDLE_SAFE_LOOP, STATE_START_ANIM) and not self._start_ball_intro():
            self._play_startup()

        self.newyear_timer = QTimer(self)
        self.newyear_timer.setSingleShot(True)
        self.newyear_timer.timeout.connect(self._newyear_tick)
        self.newyear_timer.start(NEWYEAR_RETRY_MS)

        # Hover auch mit stillstehender Maus erkennen, wenn Finja vorbeiläuft.
        self.hover_check_timer = QTimer(self)
        self.hover_check_timer.timeout.connect(self._update_hover_toolbar)
        self.hover_check_timer.start(100)

        # --- NEU: Stimme (self.settings wurde schon ganz oben in __init__ geladen) ---
        self.voice_history = []

        # Geteilter Lock: Finjas echte Antwort (VoiceWorker) wartet notfalls
        # (blockierend), bis Chatter/Beschwerden/Omni-Kommentare fertig sind --
        # umgekehrt verschlucken sich Chatter/Beschwerden/Omni (nicht-blockierend),
        # wenn Finja gerade schon "richtig" spricht. Siehe _speak_and_mute().
        self._tts_lock = threading.Lock()
        self._speak_workers = []  # haelt Referenzen auf laufende SpeakOnceWorker (sonst GC-Risiko)

        self.chatter_timer = QTimer(self)
        self.chatter_timer.timeout.connect(self._chatter_tick)
        if self.settings.get("idle_chatter"):
            self.chatter_timer.start(random.randint(MIN_CHATTER_INTERVAL_MS, MAX_CHATTER_INTERVAL_MS))

        self.voice_worker = VoiceWorker(
            get_turn=self._voice_turn,
            get_volume=lambda: self.settings.get("voice_volume"),
            get_vad_threshold=lambda: self.settings.get("voice_vad_threshold"),
            tts_lock=self._tts_lock,
            get_listen_enabled=lambda: self.settings.get("voice_input_enabled"),
            get_speak_enabled=lambda: self.settings.get("voice_output_enabled"),
        )
        # Stimme aus: TTS-Server erst beenden, wenn gerade niemand mehr spricht.
        self._tts_release_timer = QTimer(self)
        self._tts_release_timer.setSingleShot(True)
        self._tts_release_timer.setInterval(VOICE_RELEASE_RETRY_MS)
        self._tts_release_timer.timeout.connect(self._release_tts_server)
        self.mic_dialog = None
        self.voice_worker.exchange.connect(self._on_voice_exchange)
        self.voice_worker.partial.connect(self._on_voice_partial)
        self.voice_worker.status.connect(lambda message: logger.debug("[Voice] %s", message))

        # --- NEU: Omni (Bildschirm-Bewusstsein) -- komplett opt-in, siehe Settings ---
        self.omni_service = None
        self.omni_worker = None
        if OMNI_AVAILABLE:
            omni_ocr.configure(self.settings.get("ocr_model"))
            self.omni_service = OmniService(
                get_vlm_backend=lambda: self.settings.get("omni_vlm_backend"),
                get_vision_enabled=lambda: self.settings.get("omni_vision_enabled"),
                get_stream_mode=lambda: self.settings.get("omni_stream_mode"),
                get_auto_detect_obs=lambda: self.settings.get("omni_auto_detect_obs"),
                get_blocklist=lambda: self.settings.get("omni_stream_blocklist"),
            )
            self.omni_worker = OmniCommentWorker(
                omni_service=self.omni_service,
                # "Von selbst reden" aus -> keine spontanen Kommentare (Omni beobachtet trotzdem weiter).
                get_enabled=lambda: self.settings.get("omni_enabled") and self.settings.get("idle_chatter"),
                get_provider=self.brain_provider,
                get_model=self._get_brain_model,
                get_lang=self._omni_lang,
            )
            self.omni_worker.comment.connect(self._on_omni_comment)
            if self.settings.get("omni_enabled"):
                self.omni_service.start()
            self.omni_worker.start()
        self.voice_worker.start()

    def _overlay_anchor(self, *, below=False):
        if self._intro is not None and not below and self.current_state == STATE_BALL_INTRO:
            # Ruf beim Ball-Intro: Die Sprechblase bleibt ueber dem Landeplatz, statt dem Ball nachzufliegen.
            land = QPoint(int(self._intro["timeline"].land_x), int(self.ground_y))
            return self.stage_widget.mapToGlobal(land)
        y = self.pet_label.height() if below else 0
        return self.pet_label.mapToGlobal(QPoint(self.pet_label.width() // 2, y))

    def _sync_overlay_positions(self):
        if self.bubble.isVisible():
            anchor = self._overlay_anchor()
            self.bubble.move_near(anchor.x(), anchor.y())
        if self.hover_toolbar.isVisible():
            anchor = self._overlay_anchor(below=True)
            self.hover_toolbar.move_near(anchor.x(), anchor.y())

    def _bubble_ms(self, text=""):
        base = int(self.settings.get("bubble_seconds") * 1000)
        # Skaliert mit Textlaenge -- Finjas Antworten (je nach Modell) koennen
        # deutlich laenger sein als die feste Einstellung erlaubt; sonst
        # verschwindet die Bubble, waehrend sie noch laengst nicht fertig geredet hat.
        reading_ms = len(text) * 65 + 1500
        return max(base, reading_ms)

    def _current_voice_lang(self):
        """Sprache fuer autonome Sprachausgabe (Geplapper/Beduerfnis-Meldungen):
        folgt der Haupt-Stimme, d.h. der zuletzt gesprochenen Sprache; vorher der
        Sprache der Oberflaeche, sonst Englisch."""
        worker = getattr(self, "voice_worker", None)
        lang = getattr(worker, "last_lang", None) if worker else None
        lang = lang or ui_text.language()
        return lang if lang in ("de", "en") else "en"

    def _release_tts_lock(self):
        try:
            self._tts_lock.release()
        except RuntimeError:
            pass  # schon frei -- kann bei Doppel-Timern passieren, harmlos

    def _speak_and_mute(self, text, lang="de"):
        """Spricht `text` off-thread (TTS-Synthese ist ein blockierender HTTP-
        Call -- bei Finjas langen Antworten friert das sonst den Qt-Main-Thread
        spuerbar ein) und pausiert VAD + Omni-Kommentator fuer die Dauer der
        Wiedergabe (+ kurze Nachlaufzeit).

        Verschluckt sich selbst (liefert False, spricht NICHT), wenn Finjas
        "echte" Antwort (VoiceWorker) gerade schon laeuft -- die hat immer
        Vorrang und wird nie unterbrochen. Aufrufer sollten die Sprechblase nur
        zeigen, wenn hier True zurueckkommt (sonst zeigt/ueberschreibt man die
        Blase fuer Text, der gar nicht gesprochen wird)."""
        if not self._tts_lock.acquire(blocking=False):
            return False
        if not self.settings.get("voice_output_enabled"):
            self._tts_lock.release()
            return True  # Stimme aus: nur die Sprechblase zeigen
        self.voice_worker.pause()
        if self.omni_worker is not None:
            self.omni_worker.pause()

        worker = SpeakOnceWorker(text, lang, self.settings.get("voice_volume"), parent=self)

        def _on_done(duration):
            resume_ms = int((duration or 0) * 1000) + 300
            QTimer.singleShot(resume_ms, self.voice_worker.resume)
            if self.omni_worker is not None:
                QTimer.singleShot(resume_ms, self.omni_worker.resume)
            QTimer.singleShot(resume_ms, self._release_tts_lock)

        worker.done.connect(_on_done)
        worker.finished.connect(lambda: self._speak_workers.remove(worker) if worker in self._speak_workers else None)
        self._speak_workers.append(worker)
        worker.start()
        return True

    def _chatter_tick(self):
        if self.settings.get("idle_chatter"):
            lang = self._current_voice_lang()
            line = pet_dialogue.pick_idle(mood=self.mood, lang=lang)
            if line and self._speak_and_mute(line, lang=lang):
                anchor = self._overlay_anchor()
                self.bubble.say(line, anchor.x(), anchor.y(), duration_ms=self._bubble_ms(line))
        self.chatter_timer.start(random.randint(MIN_CHATTER_INTERVAL_MS, MAX_CHATTER_INTERVAL_MS))

    def _on_voice_partial(self, text_so_far):
        """Waehrend VoiceWorker streamt: Bubble live mitwachsen lassen (kein
        Hide-Timer, die Nachricht ist noch nicht fertig) -- man sieht sofort
        was, statt bis zum kompletten Satz+TTS zu warten. Erst-Erscheinen wird
        erzwungen (nicht gedrosselt), damit die Bubble nicht erst nach 150ms
        aufploppt."""
        anchor = self._overlay_anchor()
        self.bubble.say_live(text_so_far, anchor.x(), anchor.y(), force=not self.bubble.isVisible())

    def _on_voice_exchange(self, user_text, response_text):
        self.voice_history.append(("user", user_text))
        self.voice_history.append(("finja", response_text))
        self.voice_history = self.voice_history[-12:]
        anchor = self._overlay_anchor()
        self.bubble.say(response_text, anchor.x(), anchor.y(), duration_ms=self._bubble_ms(response_text))

    def _omni_lang(self):
        """Sprache der Omni-Kommentare: fest gewaehlt, sonst ("auto") wie die Oberflaeche, sonst Englisch."""
        lang = self.settings.get("omni_lang")
        if lang not in ("de", "en"):
            lang = ui_text.language()
        return lang if lang in ("de", "en") else "en"

    def _on_omni_comment(self, session, text):
        """Finjas spontaner Bildschirm-Kommentar (OmniCommentWorker) -- nutzt
        dieselben Sprech-/Sprechblasen-Bausteine wie Idle-Chatter/Voice-Chat.
        Stimme folgt der Sprache, in der der Kommentar geschrieben wurde
        (omni_lang) -- englischer Text -> englische Stimme, sonst deutsch."""
        if self.omni_service is None or self.omni_service.active_session() is not session:
            return
        if not self.settings.get("idle_chatter"):
            return  # inzwischen ausgeschaltet, waehrend der Kommentar noch erzeugt wurde
        if self._speak_and_mute(text, lang=self._omni_lang()):
            anchor = self._overlay_anchor()
            self.bubble.say(text, anchor.x(), anchor.y(), duration_ms=self._bubble_ms(text))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._press_pos = event.globalPosition().toPoint()
            self._last_interaction = time.monotonic()  # Interaktion -> Mood-Drift reset
            self._pinch_held = False
            self._pinch_candidate = self._cheek_under(event.position())
            self._raise_candidate = self._pinch_candidate is None and self._can_raise(event.position())
            if self._raise_candidate or self._pinch_candidate is not None:
                self._raise_timer.start(max(50, self.settings.get("pickup_hold_ms")))
            event.accept()

    def mouseMoveEvent(self, event):
        if self.current_state == STATE_RAISED:
            self._drag_raised(event.position())
            event.accept()
            return
        if self._pinch_held or (self._pinch_candidate is not None and event.buttons() == Qt.MouseButton.LeftButton):
            # An der Wange: ziehen kneift, statt Finja hochzuheben oder das Fenster zu verschieben.
            if (self._pinch_candidate is not None
                    and (event.globalPosition().toPoint() - self._press_pos).manhattanLength() >= RAISE_DRAG_PX):
                self._begin_pinch()
            event.accept()
            return
        if (self._raise_candidate and event.buttons() == Qt.MouseButton.LeftButton and hasattr(self, "_press_pos")
                and (event.globalPosition().toPoint() - self._press_pos).manhattanLength() >= RAISE_DRAG_PX):
            self._begin_raise(event.position())
            event.accept()
            return
        # An einen Bildschirm gebunden: die Buehne ist festgemacht und laesst sich nicht verschieben.
        if event.buttons() == Qt.MouseButton.LeftButton and not self.settings.get("monitor"):
            self.move(event.globalPosition().toPoint() - self.drag_pos)
            if (hasattr(self, "_press_pos")
                    and (event.globalPosition().toPoint() - self._press_pos).manhattanLength() >= 5):
                self._react_3d("surprised", 1.0)   # hochgehoben: haelt an, solange gezogen wird
            event.accept()

    def moveEvent(self, event):
        super().moveEvent(event)
        if hasattr(self, "bubble"):
            self._sync_overlay_positions()

    def _update_hover_toolbar(self):
        """Aktualisiert die Sichtbarkeit der Leiste unabhängig vom Render-Takt."""
        if not self.isVisible():
            return
        self._update_cursor()
        cursor_global = QCursor.pos()
        if (self.current_state != STATE_BALL_INTRO
                and self.pet_label.rect().contains(self.pet_label.mapFromGlobal(cursor_global))):
            if self.hover_toolbar.isVisible():
                self.hover_toolbar.cancel_hide()
            else:
                anchor = self._overlay_anchor(below=True)
                self.hover_toolbar.show_near(anchor.x(), anchor.y())
            return

        over_toolbar = (self.hover_toolbar.isVisible()
                         and self.hover_toolbar.geometry().contains(cursor_global))
        if over_toolbar:
            self.hover_toolbar.cancel_hide()
        elif self.hover_toolbar.isVisible():
            self.hover_toolbar.schedule_hide()

    # -- Hochheben (nur an einen Bildschirm gebunden; frei verschiebbar zieht die Maus die ganze Buehne) --
    def _can_raise(self, pos):
        if not self.settings.get("monitor"):
            return False
        if self.current_state in (STATE_START_ANIM, STATE_SHUTDOWN_ANIM, STATE_RAISED, STATE_BALL_INTRO):
            return False
        return self.pet_label.geometry().contains(pos.toPoint())

    def _on_raise_hold(self):
        if self._pinch_candidate is not None and QApplication.mouseButtons() & Qt.MouseButton.LeftButton:
            self._begin_pinch()
        elif self._raise_candidate and QApplication.mouseButtons() & Qt.MouseButton.LeftButton:
            self._begin_raise(self.mapFromGlobal(QCursor.pos()).toPointF())

    # -- Wange kneifen (nur in 3D, waehrend sie steht) --
    def _cheek_under(self, pos):
        """(Wange, x, y im Bild), wenn unter diesem Punkt eine Wange liegt, die man gerade kneifen kann. Sonst None."""
        if self.finja3d is None or not all(self.finja3d.has_animation(a) for a in PINCH_ANIMATIONS.values()):
            return None
        scene = self._scene["id"] if self._scene is not None and self.current_state == STATE_ANIM_3D else None
        playful = (*IDLE_ANIMATIONS, PET_HEAD_ANIMATION, PET_BODY_ANIMATION, *PINCH_ANIMATIONS.values())
        if self.current_state != STATE_IDLE_SAFE_LOOP and scene not in playful:
            return None
        x, y = pos.x() - self.pet_x, pos.y() - self.pet_y
        side = self.finja3d.cheek_at(x, y, self.pet_height)
        return None if side is None else (side, x, y)

    def _pinch_animation(self, side):
        if self.finja3d.direction < 0:
            side = "R" if side == "L" else "L"
        return PINCH_ANIMATIONS[side]

    def _begin_pinch(self):
        self._raise_timer.stop()
        candidate, self._pinch_candidate = self._pinch_candidate, None
        self._pinch_held = True          # bis zum Loslassen gehoert die Maus der Wange (auch wenn sie abrutscht)
        if self.finja3d is None or not self.finja3d.pinch(*candidate):
            return
        self._play_scene(self._pinch_animation(candidate[0]), hold=self._is_pinched)
        self._bubble_event("pinch")

    def _is_pinched(self):
        return self.finja3d is not None and self.finja3d.pinched is not None

    def _watch_pinch(self):
        """Pro Bild: Wange loslassen, wenn sie abrutscht, die Maustaste oben ist oder etwas anderes passiert."""
        if not self._is_pinched():
            return
        playing = self._scene is not None and self._scene["id"] in PINCH_ANIMATIONS.values()
        pressed = bool(QApplication.mouseButtons() & Qt.MouseButton.LeftButton)
        if not playing or not pressed or self.finja3d.pinch_strain > PINCH_SLIP_M:
            self._end_pinch()

    def _end_pinch(self):
        """Die Wange flitscht zurueck, Finja reibt sie sich und schmollt kurz."""
        if not self._is_pinched():
            return
        self.finja3d.release_pinch()
        if self._scene is not None and self._scene["id"] in PINCH_ANIMATIONS.values():
            self._scene["hold"], self._scene["finish_at"] = None, time.monotonic()
        self._react_3d("pout", PINCH_POUT_S)
        self._bubble_event("pinch_end")

    def _update_cursor(self):
        """Offene Hand ueber der Wange, geschlossene beim Kneifen: So findet man es ueberhaupt."""
        shape = Qt.CursorShape.ArrowCursor
        if self._is_pinched():
            shape = Qt.CursorShape.ClosedHandCursor
        elif self._cheek_under(self.mapFromGlobal(QCursor.pos()).toPointF()) is not None:
            shape = Qt.CursorShape.OpenHandCursor
        if self.pet_label.cursor().shape() != shape:
            self.pet_label.setCursor(shape)

    def _begin_raise(self, pos):
        self._raise_timer.stop()
        self._raise_candidate = False
        self.brain_timer.stop()
        self.action_timer.stop()
        self.is_walking_to_climb = False
        self.current_walk_phase = None
        self.current_action_base = None
        self._landing_until = None
        self.current_state = STATE_RAISED
        self.is_on_ground = False
        self.pet_vx = self.pet_vy = 0
        self._raise_offset = (pos.x() - self.pet_x, pos.y() - self.pet_y)
        self._raise_track.clear()
        self._raise_track.append((time.monotonic(), self.pet_x, self.pet_y))
        self._raise_moved_at = time.monotonic()
        fall = self.logic.get_animation_for_action("fall_loop", self.current_walk_direction)
        self._set_animation(fall if fall in self.animations_data else self.logic.get_safe_loop())
        if self.finja3d is not None:
            self.finja3d.play(RAISE_ANIMATION)
        self._react_3d("surprised", 1.2)
        self._bubble_event("pickup")

    def _drag_raised(self, pos):
        old = (self.pet_x, self.pet_y)
        self.pet_x = max(self.wall_left_x, min(pos.x() - self._raise_offset[0], self.wall_right_x))
        self.pet_y = max(min(self.ceiling_y, 0), min(pos.y() - self._raise_offset[1], self.ground_y))
        if abs(self.pet_x - old[0]) + abs(self.pet_y - old[1]) >= 1.0:
            self._raise_moved_at = time.monotonic()
        self._raise_track.append((time.monotonic(), self.pet_x, self.pet_y))

    def _release_raised(self):
        """Loslassen: mit dem Schwung der letzten Mausbewegung fallen -- schnell seitlich = abfliegen."""
        now = time.monotonic()
        recent = [p for p in self._raise_track if now - p[0] <= THROW_WINDOW_S] or list(self._raise_track)[-1:]
        vx = vy = 0.0
        if len(recent) >= 2 and recent[-1][0] > recent[0][0]:
            span = (recent[-1][0] - recent[0][0]) * FPS     # in Takten
            vx = (recent[-1][1] - recent[0][1]) / span
            vy = (recent[-1][2] - recent[0][2]) / span
        cap = float(self.settings.get("throw_speed"))
        speed = math.hypot(vx, vy)
        if speed > cap > 0:
            vx, vy = vx * cap / speed, vy * cap / speed
        if self.finja3d is not None:
            self.finja3d.stop()
        self.is_on_ground = False
        direction = 1 if vx > 0 else -1
        if abs(vx) >= FLY_SPEED_X and self._start_flying(direction, force=True):
            self.pet_vx, self.pet_vy = vx, min(vy, 0.0)
            self._bubble_event("thrown")
            return
        self.current_state = STATE_FALLING
        self.pet_vx, self.pet_vy = vx, vy
        if speed >= FLY_SPEED_X:
            self._bubble_event("thrown")

    def _bubble_event(self, category, **values):
        line = pet_dialogue.pick(category, lang=self._current_voice_lang(), **values)
        if line:
            anchor = self._overlay_anchor()
            self.bubble.say(line, anchor.x(), anchor.y(), duration_ms=self._bubble_ms(line))

    def mouseReleaseEvent(self, event):
        self._raise_timer.stop()
        self._raise_candidate = False
        self._pinch_candidate = None
        if event.button() == Qt.MouseButton.LeftButton and self._pinch_held:
            self._pinch_held = False
            self._end_pinch()
            self._last_interaction = time.monotonic()
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton and self.current_state == STATE_RAISED:
            self._release_raised()
            self._last_interaction = time.monotonic()
            event.accept()
            return
        # Klick ohne nennenswertes Ziehen = Finja streicheln (Mood +1, Str -2)
        if event.button() == Qt.MouseButton.LeftButton and hasattr(self, "_press_pos"):
            dist = (event.globalPosition().toPoint() - self._press_pos).manhattanLength()
            if dist < 5 and not self._heart_on_pet():
                # Die Reaktion kommt immer -- auch wenn es keine Werte mehr gibt (Mood voll / erschoepft).
                self._pet_reaction(event.position())
                if self.stats.touch():
                    self._say(tr("pet.petted"))
                    self._react_3d("joy")
                else:
                    self._say("...")   # zu erschoepft oder Mood voll
                    self._react_3d("joy" if self.stats.feeling >= FEELING_MAX else "tired", 2.0)
            self._last_interaction = time.monotonic()
            event.accept()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_D:
            self.toggle_debug()
        elif self.show_debug and event.key() == Qt.Key.Key_B:
            if self.current_state in (STATE_IDLE_SAFE_LOOP, STATE_ANIM_3D) and self._start_ball_intro(force=True):
                self._say(tr("debug.ball_intro"), seconds=2.0)
        elif self.show_debug and Qt.Key.Key_0 <= event.key() <= Qt.Key.Key_9:
            # 1..9, 0 = Szene 1-10; mit Umschalt 11-20.
            number = (event.key() - Qt.Key.Key_1) % 10
            shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            self._debug_scene(number + (10 if shift else 0))
        elif (self.show_debug and event.modifiers() & Qt.KeyboardModifier.ShiftModifier
              and 0x30 <= event.nativeVirtualKey() <= 0x39):
            # Umschalt+Ziffer liefert auf deutscher Tastatur "!", '"' usw. -- dann zaehlt die Windows-Tastennummer.
            self._debug_scene((event.nativeVirtualKey() - 0x31) % 10 + 10)
        super().keyPressEvent(event)

    def _debug_scene(self, index):
        """Debug: Szene Nr. index aus DEBUG_SCENES sofort abspielen (nur wenn sie steht oder schon eine Szene laeuft)."""
        if index >= len(DEBUG_SCENES) or self.current_state not in (STATE_IDLE_SAFE_LOOP, STATE_ANIM_3D):
            return
        anim_id = DEBUG_SCENES[index]
        if anim_id == DEBUG_WORK:
            options = list(dict.fromkeys(w["animation"] for w in self.mods.works() if "animation" in w))
            if not options:
                return
            anim_id = options[self._debug_work % len(options)]
            self._debug_work += 1
        elif anim_id == DEBUG_IDLE:
            anim_id = DEBUG_IDLE_ANIMATIONS[self._debug_idle % len(DEBUG_IDLE_ANIMATIONS)]
            self._debug_idle += 1
        loop = IDLE_ANIMATIONS.get(anim_id, (0, None, None))[1]
        if anim_id == CRAWL_ANIMATION:
            self._debug_crawl()
            return
        # Ohne feste Dauer: B einmal ganz zeigen, mindestens 3 s.
        once = self.finja3d.phase_seconds(anim_id, "B") if self.finja3d is not None else None
        if self._play_scene(anim_id, sum(loop) / 2 if loop else max(3.0, once or 0.0)):
            self._say(tr("debug.scene", name=anim_id), seconds=2.0)

    def toggle_debug(self):
        self.set_debug(not self.show_debug)

    def set_debug(self, enabled):
        """Debug-Modus (HUD, Test-Tasten, Debug-Menue). Wird gespeichert; auch im Einstellungsfenster."""
        self.show_debug = bool(enabled)
        self._set_live_setting("debug_mode", self.show_debug)
        self.debug_label.setVisible(self.show_debug)
        if self.show_debug:
            self.debug_label.raise_()
        if self.settings_dialog is not None:
            self.settings_dialog.sync_debug(self.show_debug)

    def _say(self, text, seconds=4.0):
        """Kleine transiente Statusmeldung (erscheint im HUD)."""
        self._say_text = text
        self._say_until = time.monotonic() + seconds
        logger.debug("[FINJA] %s", text)

    def update_background_opacity(self):
        alpha = int(self.current_opacity * 255)
        r, g, b = self.bg_color
        self.stage_widget.setStyleSheet(f"background-color: rgba({r}, {g}, {b}, {alpha});")

    def _add_debug_menu(self, menu):
        """Test-Eintraege (nur im Debug-Modus): Schlaf/Aufwachen erzwingen, Wandklettern, Mood, Schwerkraft."""
        debug = menu.addMenu(tr("menu.debug"))
        sleep_action = QAction(tr("menu.debug.sleep"), self)
        sleep_action.triggered.connect(self.force_sleep)
        debug.addAction(sleep_action)
        wake_action = QAction(tr("menu.debug.wake"), self)
        wake_action.triggered.connect(self.force_wake)
        debug.addAction(wake_action)
        climb_action = QAction(tr("menu.debug.climb"), self)
        climb_action.setEnabled(self._manual_climb_decision() is not None)
        climb_action.triggered.connect(self._try_wall_climb)
        debug.addAction(climb_action)
        debug.addSeparator()
        mood_menu = debug.addMenu(tr("menu.debug.mood"))
        for m in ["Nomal", "Happy", "PoorCondition"]:
            action = QAction(m, self)
            action.setCheckable(True)
            action.setChecked(self.mood == m)
            action.triggered.connect(lambda checked, mood=m: self.change_mood(mood))
            mood_menu.addAction(action)
        grav_menu = debug.addMenu(tr("menu.debug.physics"))
        gravs = [("menu.debug.gravity_moon", 0.5), ("menu.debug.gravity_earth", 2.0), ("menu.debug.gravity_jupiter", 5.0)]
        for label, val in gravs:
            action = QAction(tr(label), self)
            action.setCheckable(True)
            action.setChecked(self.current_gravity == val)
            action.triggered.connect(lambda checked, g=val: self.change_gravity(g))
            grav_menu.addAction(action)

    def contextMenuEvent(self, event):
        """Rechtsklick: Essen, Arbeit, Stimme (Untermenue), Einstellungen, Über, Beenden. Debug nur im Debug-Modus."""
        menu = QMenu(self)
        self._menu_action(menu, tr("menu.feed"), self.open_food_menu)
        self._menu_action(menu, tr("menu.work"), self.open_work_menu)
        if self.stats.now_work is not None:
            self._menu_action(menu, tr("menu.stop_work", name=self.stats.now_work["name"]),
                              lambda: self.stop_work(completed=False))
        if self.show_debug:
            self._add_debug_menu(menu)
        menu.addSeparator()
        voice = menu.addMenu(tr("menu.voice"))
        self._menu_action(voice, tr("menu.voice.output"), self.change_voice_output,
                          checked=self.settings.get("voice_output_enabled"))
        self._menu_action(voice, tr("menu.voice.input"), self.change_voice_input,
                          checked=self.settings.get("voice_input_enabled"))
        self._menu_action(voice, tr("menu.voice.calibrate"), self.open_mic_calibration)
        self._menu_action(menu, tr("menu.settings"), self.open_settings_dialog)
        self._menu_action(menu, tr("menu.about"), self.open_about)
        menu.addSeparator()
        self._menu_action(menu, tr("menu.quit"), QApplication.quit)
        menu.exec(event.globalPos())

    def _menu_action(self, menu, text, slot, checked=None):
        action = QAction(text, self)
        if checked is not None:
            action.setCheckable(True)
            action.setChecked(checked)
        action.triggered.connect(slot)
        menu.addAction(action)
        return action

    def open_about(self):
        if getattr(self, "about_dialog", None) is None:
            self.about_dialog = AboutDialog(self)
        self._show_tool_window(self.about_dialog)

    def force_sleep(self):
        logger.debug("Finja manuell schlafen gelegt.")
        start_key = f"State.Sleep.{self.mood}.A"
        if start_key in self.manifest:
            self.current_state = STATE_SLEEP_START
            self._set_animation(start_key)
            self.brain_timer.start(10000)
        else:
            # Fallback wenn keine Start-Anim da ist
            loop_key = f"State.Sleep.{self.mood}.B"
            if loop_key in self.manifest:
                self.current_state = STATE_SLEEP_LOOP
                self._set_animation(loop_key)
                self.brain_timer.start(10000)

    def force_wake(self):
        logger.debug("Finja manuell geweckt.")
        end_key = f"State.Sleep.{self.mood}.C"
        if end_key in self.manifest:
            self.current_state = STATE_SLEEP_END
            self._set_animation(end_key)
        else:
            # Fallback wenn keine End-Anim da ist
            self.current_state = STATE_IDLE_SAFE_LOOP
            self._set_animation(self.logic.get_safe_loop())
            self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION, MAX_IDLE_TIME_BEFORE_DECISION))

    def change_mood(self, new_mood):
        if self.mood == new_mood: return
        self.mood = new_mood
        self.logic.change_mood(new_mood)
        self.current_state = STATE_IDLE_SAFE_LOOP
        self._set_animation(self.logic.get_safe_loop())

    def change_scale(self, new_scale):
        """Groesse aendern (Wert des Reglers). In 3D gleitet sie weich hin (pro Takt), in 2D sofort."""
        self._set_live_setting("scale", new_scale)
        self._retarget_scale()

    def _retarget_scale(self):
        """Zielgroesse = Einstellung, an den gebundenen Bildschirm angepasst."""
        target = self.settings.get("scale") * screen_binding.size_factor(self.monitor_screen())
        if target == self._scale_target:
            return
        self._scale_target = target
        if self.finja3d is None:
            self._apply_scale(target)
        if not self.settings.get("render_3d_texture"):
            self._texture_timer.start()

    def monitor_screen(self):
        """Gebundener Bildschirm oder None (frei). Nie zwischenspeichern: abgezogene Bildschirme werden geloescht."""
        return screen_binding.find_screen(self.settings.get("monitor"))

    def change_monitor(self, name):
        """Finja an einen Bildschirm binden ("" = frei verschiebbar).

        Beim Binden und Loesen behaelt sie ihre Groesse im Verhaeltnis zum Bildschirm, auf dem sie
        gerade steht. Nur ein anderer Bildschirm (oder eine andere Aufloesung) skaliert sie mit.
        """
        if name == self.settings.get("monitor"):
            return
        was_bound = bool(self.settings.get("monitor"))
        if was_bound:
            relative = self._scale_target  # gebunden -> frei: dieselben Pixel wie jetzt
        else:
            relative = self.settings.get("scale") / screen_binding.size_factor(self.screen())
        if was_bound != bool(name):
            low, high = SCALE_RANGE
            self._set_live_setting("scale", round(max(low, min(relative, high)), 2))
            if self.settings_dialog is not None:
                self.settings_dialog.sync_scale(self.settings.get("scale"))
        self._set_live_setting("monitor", name)
        self._retarget_scale()
        self._fit_stage()
        if name and not screen_binding.is_connected(name):
            self._say(tr("msg.monitor_missing"))

    def _watch_screen(self, screen):
        screen.geometryChanged.connect(lambda _rect: self._screen_timer.start())
        screen.availableGeometryChanged.connect(lambda _rect: self._screen_timer.start())
        self._screen_timer.start()

    def _refit_monitor(self):
        """Bildschirme haben sich geaendert: Groesse und Buehne neu einpassen."""
        self._retarget_scale()
        self._fit_stage()
        if self.settings_dialog is not None:
            self.settings_dialog.refresh_monitors()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._window_screen_watched and self.windowHandle() is not None:
            # Wechsel auf einen Bildschirm mit anderer Skalierung: Qt rechnet die Groesse um,
            # danach noch einmal sauber einpassen.
            self.windowHandle().screenChanged.connect(lambda _screen: self._screen_timer.start())
            self._window_screen_watched = True

    def _apply_scale(self, scale):
        """Setzt die Groesse sofort. Fuesse und Mitte bleiben stehen, die Animation laeuft weiter."""
        if scale == self.current_scale_factor or self.current_anim_data is None:
            return
        center_x = self.pet_x + self.pet_width / 2
        bottom = self.pet_y + self.pet_height
        on_ground = self.is_on_ground and self.pet_y >= self.ground_y - 1
        self.current_scale_factor = scale
        self.frame_cache.clear()  # alte Größen verwerfen, neu cachen lassen
        self.pet_width = int(self.current_anim_data["frame_width"] * scale)
        self.pet_height = int(self.current_anim_data["frame_height"] * scale)
        self._update_world_bounds()
        needed = self.pet_height + MARGIN // 2
        if needed > self.BUEHNEN_HOEHE and not self.settings.get("monitor"):
            # Finja ist groesser als die Buehne: Buehne waechst mit, statt sie oben abzuschneiden.
            # (Gebunden ist die Buehne schon der ganze Bildschirm.)
            self.change_stage_size(height=min(needed, STAGE_LIMITS["stage_height"][1]))
            if self.settings_dialog is not None:
                self.settings_dialog.sync_stage_size(self.BUEHNEN_BREITE, self.BUEHNEN_HOEHE)
        self.pet_x = max(self.wall_left_x, min(center_x - self.pet_width / 2, self.wall_right_x))
        self.pet_y = self.ground_y if on_ground else bottom - self.pet_height
        self.pet_x_mid = self.pet_x + self.pet_width // 2
        self.pet_y_mid = self.pet_y + self.pet_height // 2

    def _step_scale(self, elapsed_ms):
        target = self._scale_target
        if target == self.current_scale_factor:
            return
        current = self.current_scale_factor + (target - self.current_scale_factor) * min(1.0, elapsed_ms / 90.0)
        self._apply_scale(target if abs(target - current) < 0.002 else current)

    def change_autostart(self, enabled):
        """Mit Windows starten an/aus (pro Benutzer und PC). Liefert False, wenn es nicht ging."""
        try:
            if enabled:
                autostart.enable()
            else:
                autostart.disable()
        except (ConfigurationSaveError, DependencyUnavailableError) as error:
            report_error(error)
            self._say(tr("msg.autostart_failed"))
            return False
        self._say(tr("msg.autostart_on" if enabled else "msg.autostart_off"))
        return True

    def _texture_size(self):
        chosen = self.settings.get("render_3d_texture")
        if chosen:
            return chosen
        pixels = self.pet_height * self.devicePixelRatioF()
        for limit, size in TEXTURE_AUTO_TIERS:
            if pixels <= limit:
                return size
        return TEXTURE_MAX

    def change_render_3d_texture(self, size):
        """Texturqualitaet: 0 = automatisch passend zur Groesse, sonst 2048/4096/8192."""
        self._set_live_setting("render_3d_texture", size)
        self._reload_3d_if_texture_changed()

    def change_character(self, character_id):
        """Andere 3D-Figur aus den Mods: Modell sofort neu laden (bei Fehler bleibt sie in 2D)."""
        self._set_live_setting("character", character_id)
        if self.finja3d is not None:
            self._stop_3d()
            if not self._start_3d():
                self._say(tr("msg.no_3d"))
            self._update_pet_display()

    def set_mod_enabled(self, mod_id, enabled):
        """Mod an/aus -- gilt ab dem naechsten Start (Shop und Jobs werden nur beim Start gelesen)."""
        disabled = [m for m in self.settings.get("mods_disabled") if m != mod_id]
        if not enabled:
            disabled.append(mod_id)
        self._set_live_setting("mods_disabled", disabled)

    def _reload_3d_if_texture_changed(self):
        if self.finja3d is not None and self._texture_size() != self._3d_texture:
            self._stop_3d()
            if not self._start_3d():
                self._say(tr("msg.no_3d"))
            self._update_pet_display()

    def change_stage_size(self, width=None, height=None):
        """Buehne live vergroessern/verkleinern (gilt fuer den freien Modus)."""
        if width is not None:
            self._set_live_setting("stage_width", int(width))
        if height is not None:
            self._set_live_setting("stage_height", int(height))
        self._fit_stage()

    def _fit_stage(self):
        """Fenster auf die Buehne setzen.

        Frei: Groesse aus den Einstellungen, die Unterkante (Boden) bleibt am Bildschirm stehen.
        Gebunden: der ganze Arbeitsbereich des Bildschirms, Finja steht auf der Taskleiste.
        """
        frame = self.geometry()
        screen = self.monitor_screen()
        if screen is None:
            width, height = self.settings.get("stage_width"), self.settings.get("stage_height")
            top = frame.y() + frame.height() - height
            if self.screen() is not None:
                top = max(top, self.screen().availableGeometry().top())
            target = QRect(frame.x(), top, width, height)
        else:
            target = screen.availableGeometry()
            width, height = target.width(), target.height()
        if target == frame and (width, height) == (self.BUEHNEN_BREITE, self.BUEHNEN_HOEHE):
            return
        was_on_ground = self.is_on_ground and self.pet_y >= self.ground_y - 1
        self.BUEHNEN_BREITE, self.BUEHNEN_HOEHE = width, height
        self.setGeometry(target)
        self._update_world_bounds()
        self.pet_x = max(self.wall_left_x, min(self.pet_x, self.wall_right_x))
        if was_on_ground or self.pet_y > self.ground_y:
            self.pet_y = self.ground_y
        if self.current_walk_target_x is not None:
            self.current_walk_target_x = max(self.wall_left_x, min(self.current_walk_target_x, self.wall_right_x))
        self._update_pet_display()
        self._sync_overlay_positions()

    def _preload_shop_icons(self):
        """Shop-Bilder jetzt erzeugen (aus dem Cache meist nur PNG laden), damit der Shop sofort aufgeht."""
        self.shop_icons = ShopIcons(self.mods.props())
        foods = self.mods.foods()
        for done, food in enumerate(foods, 1):
            self.shop_icons.pixmap(food)
            self._progress("loading.shop", done, len(foods))

    def _start_3d(self, preload=True):
        """Laedt das 3D-Modell und (preload) alle Props vorab. Bei jedem Fehler bleibt Finja in 2D (Sprites)."""
        try:
            texture = self._texture_size()
            character = self.mods.character(self.settings.get("character"))
            if character is None:
                raise Model3DLoadError("Keine 3D-Figur in den Mods gefunden.")
            self.finja3d = Finja3D(character.model_path, max_texture=texture, animations=self.mods.animations(),
                                   lid_closed=character.lid_closed)
            self._prop_specs = self.mods.props()
            self.finja3d.set_props(self._prop_specs)
            if preload:
                self.finja3d.preload_props(lambda done, total: self._progress("loading.props", done, total))
            self._3d_texture = texture
        except (Model3DLoadError, Render3DError, DependencyUnavailableError) as error:
            report_error(error, level=logging.WARNING)
            self.finja3d = None
            return False
        self.current_walk_speed = WALK_SPEED_3D
        self._3d_clock.start()
        self._sync_music_meter()
        self._3d_last_pos = None
        self._3d_pending = None
        self._last_frame_sig = None
        self._start_vsync()
        return True

    def _stop_3d(self):
        if self.finja3d is None:
            return
        finja3d, self.finja3d = self.finja3d, None
        self._stop_vsync()
        self._sync_music_meter()
        self._3d_pending = None
        self.current_walk_speed = WALK_SPEED
        self._apply_scale(self._scale_target)  # 2D zeigt sofort die Zielgroesse
        self._last_frame_sig = None
        try:
            finja3d.close()
        except Render3DError as error:
            report_error(error, level=logging.WARNING)

    def change_render_3d(self, enabled):
        self._set_live_setting("render_3d", enabled)
        if enabled and self.finja3d is None:
            if not self._start_3d():
                self._say(tr("msg.no_3d"))
        elif not enabled:
            self._stop_3d()
        self._update_pet_display()

    def change_gravity(self, new_grav):
        self.current_gravity = new_grav

    def change_opacity(self, new_opacity):
        self.current_opacity = new_opacity
        self.update_background_opacity()
        self._set_live_setting("opacity", new_opacity)

    def enable_streamer_mode(self):
        self.bg_color = (0, 255, 0)
        self.current_opacity = 1.0
        self.update_background_opacity()
        self.settings.set("streamer_mode", True, save=False)
        self.settings.set("opacity", 1.0)

    def reset_background_color(self):
        self.bg_color = (85, 85, 85)
        self.update_background_opacity()
        self.settings.set("streamer_mode", False)

    def change_voice_volume(self, new_volume):
        self._set_live_setting("voice_volume", new_volume)

    def change_voice_output(self, enabled):
        """Stimme (Sprachausgabe) an/aus. Aus: Finja antwortet nur noch in Sprechblasen."""
        if enabled == self.settings.get("voice_output_enabled"):
            return
        self._set_live_setting("voice_output_enabled", enabled)
        if enabled:
            self._tts_release_timer.stop()
        else:
            tts_client.stop_playback()
            self._release_tts_server()
        self._sync_voice_switches()
        self._say(tr("msg.voice_on" if enabled else "msg.voice_off"))

    def _release_tts_server(self):
        """Beendet den TTS-Server (gibt Grafikspeicher frei), sobald gerade niemand spricht."""
        if self.settings.get("voice_output_enabled"):
            return
        if not self._tts_lock.acquire(blocking=False):
            self._tts_release_timer.start()
            return
        try:
            tts_client.shutdown()
        finally:
            self._tts_lock.release()

    def change_voice_input(self, enabled):
        """Zuhoeren (Mikrofon + Spracherkennung) an/aus. Der VoiceWorker schliesst das Mikro selbst."""
        if enabled == self.settings.get("voice_input_enabled"):
            return
        self._set_live_setting("voice_input_enabled", enabled)
        self._sync_voice_switches()
        self._say(tr("msg.mic_on" if enabled else "msg.mic_off"))

    def _sync_voice_switches(self):
        if self.settings_dialog is not None:
            self.settings_dialog.sync_voice_switches()

    def change_bubble_seconds(self, new_seconds):
        self._set_live_setting("bubble_seconds", new_seconds)

    def _set_live_setting(self, key, value):
        self.settings.set(key, value, save=False)
        if self.settings.dirty:
            self._settings_save_timer.start()

    def _flush_settings(self):
        if self.settings.dirty:
            self.settings.save()

    def change_idle_chatter(self, enabled):
        self.settings.set("idle_chatter", enabled)
        # War der Timer wegen "aus beim Start" nie gestartet, jetzt nachholen,
        # sonst wirkt ein spaeteres Anschalten im Dialog nicht sofort.
        if enabled and not self.chatter_timer.isActive():
            self.chatter_timer.start(random.randint(MIN_CHATTER_INTERVAL_MS, MAX_CHATTER_INTERVAL_MS))

    def change_dance_to_any_sound(self, enabled):
        self.settings.set("dance_to_any_sound", enabled)
        self._music_samples.clear()

    def change_dance_to_music(self, enabled):
        self.settings.set("dance_to_music", enabled)
        self._sync_music_meter()

    def change_needs_paused(self, paused):
        self.settings.set("needs_enabled", not paused)

    def change_brain_provider(self, provider):
        self.settings.set("brain_provider", provider)

    def brain_provider(self):
        """Gewaehlter Provider; gibt es ihn nicht (z. B. ein privates Plugin fehlt), der Standard (Ollama)."""
        provider = self.settings.get("brain_provider")
        return provider if provider in brain.provider_ids() else brain.DEFAULT_PROVIDER

    def change_provider_model(self, provider, model_name):
        """Modell live wechseln. Gilt ab der naechsten Antwort; leer = Standard aus voice/.env."""
        if provider in brain.SWITCHABLE_MODEL_PROVIDERS:
            self.settings.set_model(provider, (model_name or "").strip())

    def _get_brain_model(self, provider=None):
        if provider is None:
            provider = self.brain_provider()
        if provider in brain.SWITCHABLE_MODEL_PROVIDERS:
            return self.settings.model_for(provider) or None
        return None

    def change_persona_prompt(self, text):
        """Eigener System-Prompt ("" = Standard). Gilt ab der naechsten Antwort."""
        text = (text or "").strip()[:brain.MAX_PERSONA_CHARS]
        self.settings.set("persona_prompt", text)
        brain.configure(persona=text)

    def change_name(self, name):
        """Name des Pets (Texte, Prompt). Leer = Finja. Menues sofort, offene Fenster beim naechsten Oeffnen."""
        name = " ".join((name or "").split())[:NAME_MAX] or ui_text.DEFAULT_PET_NAME
        self.settings.set("name", name)
        ui_text.set_pet_name(name)
        brain.configure(name=name)
        return name

    def change_ui_language(self, lang):
        """Oberflaechen-Sprache sofort: Menues, Titel, Toolbar und offene Fenster (neu aufgebaut, gleiche Stelle)."""
        self.settings.set("ui_language", lang)
        ui_text.install(self.mods, lang)
        self.setWindowTitle(tr("window.title", app=app_info.APP_NAME))
        # Erst nach dem Signal der Sprach-Auswahl: das Einstellungsfenster darf sich nicht im eigenen Slot loeschen.
        QTimer.singleShot(0, self._retranslate_windows)

    def _retranslate_windows(self):
        """Fenster mit festen Texten neu bauen. Offene erscheinen wieder an derselben Stelle (Einstellungen: gleicher
        Tab). Laeuft im Einstellungsfenster gerade eine Modell-Pruefung, bleibt es bis zum naechsten Oeffnen alt."""
        old_toolbar, self.hover_toolbar = self.hover_toolbar, HoverToolbar(self)
        old_toolbar.hide()
        old_toolbar.deleteLater()

        dialog = self.settings_dialog
        if dialog is not None and not dialog.busy():
            shown, pos, tab = dialog.isVisible(), dialog.pos(), dialog.current_tab()
            dialog.hide()
            dialog.deleteLater()
            self.settings_dialog = None
            if shown:
                self.open_settings_dialog()
                self.settings_dialog.move(pos)
                self.settings_dialog.set_current_tab(tab)

        for name, reopen in (("about_dialog", self.open_about), ("mic_dialog", self.open_mic_calibration)):
            window = getattr(self, name, None)
            if window is None:
                continue
            shown, pos = window.isVisible(), window.pos()
            if shown and name == "mic_dialog":
                continue      # misst gerade; ein Neuaufbau wuerde die Messung abbrechen
            window.hide()
            window.deleteLater()
            setattr(self, name, None)
            if shown:
                reopen()
                getattr(self, name).move(pos)

    def change_analytics(self, opt_in):
        """Freiwillige Diagnose-Daten an/aus. Liefert den Status (analytics.STATUS_*)."""
        self.settings.set("analytics_opt_in", bool(opt_in))
        return analytics.apply(bool(opt_in))

    def _voice_turn(self):
        provider = self.brain_provider()
        model = self._get_brain_model(provider)
        stats = {**self.stats.to_dict(), "level": self.stats.level}
        stats["food_cooldowns"] = stats["food_cooldowns"].copy()
        stream_mode = (self.omni_service.effective_stream_mode() if self.omni_service
                       else self.settings.get("omni_stream_mode"))
        return VoiceTurn(stats, tuple(self.voice_history), provider, model, stream_mode)

    def change_omni_enabled(self, enabled):
        self.settings.set("omni_enabled", enabled)
        if self.omni_service is None:
            return
        if enabled:
            self.omni_service.start()
        else:
            self.omni_service.stop()

    def change_omni_vision_enabled(self, enabled):
        self.settings.set("omni_vision_enabled", enabled)

    def change_omni_vlm_backend(self, backend):
        self.settings.set("omni_vlm_backend", backend)

    def change_omni_lang(self, lang):
        self.settings.set("omni_lang", lang)

    def change_ocr_model(self, model):
        self.settings.set("ocr_model", model)
        if OMNI_AVAILABLE:
            omni_ocr.configure(model)

    def change_omni_stream_mode(self, enabled):
        self.settings.set("omni_stream_mode", enabled)
        lang = self._current_voice_lang()
        line = pet_dialogue.pick("stream_mode_on" if enabled else "stream_mode_off", lang=lang)
        if line and self._speak_and_mute(line, lang=lang):
            anchor = self._overlay_anchor()
            self.bubble.say(line, anchor.x(), anchor.y(), duration_ms=self._bubble_ms(line))

    def change_omni_auto_detect_obs(self, enabled):
        self.settings.set("omni_auto_detect_obs", enabled)

    def change_omni_blocklist(self, keywords):
        self.settings.set("omni_stream_blocklist", keywords)

    def open_settings_dialog(self):
        if self.settings_dialog is None:
            self.settings_dialog = SettingsDialog(self)
        self._show_tool_window(self.settings_dialog)

    @staticmethod
    def _show_tool_window(window):
        if window.isMinimized():
            window.showNormal()
        else:
            window.show()
        window.raise_()
        window.activateWindow()

    def open_mic_calibration(self):
        if self.mic_dialog is None:
            self.mic_dialog = MicCalibrationDialog(
                get_threshold=lambda: self.settings.get("voice_vad_threshold"),
                set_threshold=lambda v: self._set_live_setting("voice_vad_threshold", v),
                on_open=self.voice_worker.pause,
                on_close=self.voice_worker.resume,
            )
        self.mic_dialog.show()
        self.mic_dialog.raise_()

    # --- NEU: Stats-Tick, Mood-Sync, Kaufen/Arbeiten ---

    def update_stats(self):
        """Alle 15s: ein Original-Tick (FunctionSpend) + Autosave ~jede Minute.
        Komplett abgesichert -- ein Fehler hier darf das Pet nie crashen."""
        try:
            if not self.settings.get("needs_enabled"):
                self._autosave_stats()
                return

            if self.stats.now_work is not None:
                tick_state = "work"
            elif self.current_state in (STATE_SLEEP_START, STATE_SLEEP_LOOP, STATE_SLEEP_END):
                tick_state = "sleep"
            else:
                tick_state = "idle"

            idle_minutes = (time.monotonic() - self._last_interaction) / 60.0
            self.stats.spend(TIME_PASS, state=tick_state,
                             work=self.stats.now_work, idle_minutes=idle_minutes)

            # Mood aus den Stats ableiten (wie PlaySwitchAnimat im Original)
            self._sync_mood_from_stats()

            for level, reward in self.stats.poll_levelup():
                self._say(tr("msg.level_up", level=level, money=f"{reward:.0f}"), seconds=6.0)
                self._react_3d("joy", 2.5)
                if self._scene_slot_free():
                    self._play_scene(LEVELUP_ANIMATION, LEVELUP_LOOP_S)

            # Arbeit fertig? -> abschliessen (mit FinishBonus)
            if tick_state == "work" and self.stats.work_is_complete():
                self.stop_work(completed=True)
            # Krank waehrend Arbeit? -> abbrechen (wie im Original)
            elif tick_state == "work" and self.stats.cal_mode() == "Ill":
                self._say(tr("msg.ill_work_stopped"))
                self.stop_work(completed=False)

            # Beschwert sich hoerbar ueber Needs (nicht im Schlaf -- wuerde komisch wirken)
            if tick_state != "sleep":
                self._check_needs_complaint()

            self._autosave_stats()
            if self.food_menu is not None and self.food_menu.isVisible():
                self.food_menu.refresh()
            if self.work_menu is not None and self.work_menu.isVisible():
                self.work_menu.refresh()
        except Exception as e:
            report_error(RuntimeTickError(
                "Stat-Tick ist fehlgeschlagen; das Pet laeuft weiter.",
                module="runtime.stats",
                cause=e,
            ))

    def _autosave_stats(self):
        self._autosave_counter += 1
        if self._autosave_counter >= 4:   # 4 * 15s = ~60s
            self._autosave_counter = 0
            self.stats.save()

    NEED_COMPLAINT_COOLDOWN = 300  # 5 Min zwischen Beschwerden der gleichen Kategorie

    def _check_needs_complaint(self):
        """Lasst Finja hoerbar meckern, wenn ein Need kritisch ist -- reine
        Beduerfnis-basierte Reaktion, kein Fake-Finja/OpenRouter-Call noetig.
        Prioritaet: krank > hungrig > durstig > erschoepft, max. eine
        Beschwerde pro Tick, pro Kategorie hoechstens alle 5 Min."""
        checks = (
            ("ill", self.stats.cal_mode() == "Ill"),
            ("hungry", self.stats.is_hungry()),
            ("thirsty", self.stats.is_thirsty()),
            ("tired", self.stats.is_exhausted()),
        )
        now = time.monotonic()
        lang = self._current_voice_lang()
        for category, triggered in checks:
            if not triggered:
                continue
            if now - self._last_complaint_time.get(category, 0.0) < self.NEED_COMPLAINT_COOLDOWN:
                continue
            line = pet_dialogue.pick(category, lang=lang)
            if not line:
                continue
            if not self._speak_and_mute(line, lang=lang):
                break  # Finja spricht schon was Wichtigeres -- naechster Tick probiert's wieder
            self._last_complaint_time[category] = now
            self._react_3d({"ill": "ill", "tired": "tired"}.get(category, "sad"), 4.0)
            anim_id = NEED_ANIMATIONS.get(category)
            if anim_id is not None and self._scene_slot_free():
                self._play_scene(anim_id, NEED_LOOP_S)     # Bauch halten / Kehle / Gaehnen
            anchor = self._overlay_anchor()
            self.bubble.say(line, anchor.x(), anchor.y(), duration_ms=self._bubble_ms(line))
            break

    def _sync_mood_from_stats(self):
        """Setzt den Mood aus cal_mode() und wechselt die Idle-Anim live --
        aber nur wenn Finja gerade idlet (nicht laufen/schlafen/arbeiten)."""
        new_mood = self.stats.cal_mode()
        seen, self._mood_seen = self._mood_seen, True     # der erste Abgleich nach dem Start ist kein Wechsel
        if new_mood == self.mood:
            return
        logger.debug("Mood-Wechsel: %s → %s", self.mood, new_mood)
        old_mood, self.mood = self.mood, new_mood
        self.logic.mood = new_mood
        if self.stats.now_work is None and self.current_state == STATE_IDLE_SAFE_LOOP:
            self._set_animation(self.logic.get_safe_loop())
        if seen and old_mood in MOOD_ORDER and new_mood in MOOD_ORDER and self._scene_slot_free():
            if MOOD_ORDER.index(new_mood) > MOOD_ORDER.index(old_mood):
                self._play_scene(MOOD_UP_ANIMATION)
                self._react_3d("joy", 2.0)
            else:
                self._play_scene(MOOD_DOWN_ANIMATION, MOOD_DOWN_LOOP_S)

    # --- KAUFEN / FÜTTERN ---
    def open_food_menu(self):
        if self.food_menu is None:
            self.food_menu = FoodMenu(self)
        if not self.food_menu.isVisible():
            self.food_menu.feedback.hide()
        self.food_menu.refresh()
        self._show_tool_window(self.food_menu)

    def buy_food_action(self, food):
        info = self.stats.buy_food(food)
        if info is None:
            self._say(tr("msg.too_expensive", name=food['name']))
            return None
        self._say(tr("msg.ate", name=info['name'], percent=int(info['preference'] * 100)))
        self._eat_scene(food)
        self._react_3d("joy", 1.0 + 1.5 * info["preference"])
        self._last_interaction = time.monotonic()
        return info

    def _food_animation(self, food):
        wanted = food.get("animation")
        if wanted and self.finja3d.has_animation(wanted):
            return wanted
        if food.get("type") == "Drink":
            return DRINK_ANIMATION
        if food.get("type") == "Gift":
            return GIFT_ANIMATION
        spec = self._prop_specs.get(food.get("prop"))
        return EAT_PLATE_ANIMATION if spec is not None and spec[1].style == "palm" else EAT_ANIMATION

    def _eat_scene(self, food):
        """In 3D sichtbar essen/trinken -- nur wenn sie gerade frei steht (nicht beim Laufen, Schlafen, Arbeiten)."""
        if not self._scene_slot_free():
            return
        anim_id = self._food_animation(food)
        loop = FOOD_LOOP_S.get(anim_id)
        if loop is None:
            once = self.finja3d.phase_seconds(anim_id, "B")
            loop = max(once - FOOD_LOOP_TRIM_S, 0.0) if once else FOOD_LOOP_DEFAULT_S
        self._play_scene(anim_id, loop, item=food.get("prop"))

    # --- ARBEITEN / LERNEN / SPIELEN ---
    def open_work_menu(self):
        if self.work_menu is None:
            self.work_menu = WorkMenu(self)
        self.work_menu.refresh()
        self._show_tool_window(self.work_menu)

    def start_work(self, work):
        ok, reason = self.stats.can_work(work)
        if not ok:
            if reason == "ill":
                self._say(tr("msg.ill_no_work"))
            else:
                self._say(tr("msg.level_too_low", level=work['level_limit']))
            return
        # Toggle: laeuft genau diese Arbeit schon -> stoppen
        if self.stats.now_work is not None and self.stats.now_work["name"] == work["name"]:
            self.stop_work(completed=False)
            return
        # ggf. andere laufende Arbeit zuerst beenden
        if self.stats.now_work is not None:
            self.stop_work(completed=False)

        self.stats.start_work(work)
        self.brain_timer.stop()
        # Erst stehen; hat die Arbeit eine Animation, setzt _sync_work_scene sie im naechsten Schritt hin.
        self._scene = None
        self.current_state = STATE_IDLE_SAFE_LOOP
        self._set_animation(self.logic.get_safe_loop())
        self._say(tr("msg.work_started", name=work['name'], minutes=work['time']))

    def _sync_work_scene(self):
        """Arbeitet sie und steht nur auf dem Boden: die Animation der Arbeit starten ("animation" in works.json).
        Laeuft, bis die Arbeit endet. Wird sie hochgehoben, setzt sie sich nach dem Landen wieder hin.
        Ohne 3D oder ohne Animation bleibt sie in der Idle-Pose."""
        work = self.stats.now_work
        if (work is None or self.finja3d is None or self.current_state != STATE_IDLE_SAFE_LOOP
                or self.pet_y < self.ground_y - 1):
            return
        anim_id = work.get("animation")
        if anim_id is not None:
            self._play_scene(anim_id, hold=lambda: self.stats.now_work is work)

    def stop_work(self, completed):
        if self.stats.now_work is None:
            return
        info = self.stats.finish_work(completed)
        key = "msg.work_done" if completed else "msg.work_stopped"
        unit = tr("unit.money" if info["type"] == "Work" else "unit.exp")
        self._say(tr(key, name=info['name'], gained=f"{info['gained']:.0f}", unit=unit), seconds=6.0)
        self._react_3d("joy" if completed else "sad", 2.0 if completed else 3.0)
        # Brain wieder anwerfen
        if self.current_state == STATE_IDLE_SAFE_LOOP:
            self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION,
                                                  MAX_IDLE_TIME_BEFORE_DECISION))

    def _update_world_bounds(self):
        center_x = self.pet_width // 2
        center_y = self.pet_height // 2
        self.wall_left_x = MARGIN - center_x
        self.wall_right_x = self.BUEHNEN_BREITE - MARGIN - center_x
        self.ceiling_y = MARGIN - center_y
        # Fuesse stehen am unteren Buehnenrand -- auch bei anderer Groesse/Buehnenhoehe.
        self.ground_y = self.BUEHNEN_HOEHE - self.pet_height
        self.pet_x_mid = self.pet_x + center_x
        self.pet_y_mid = self.pet_y + center_y
        self.WALL_LEFT_X = self.wall_left_x
        self.WALL_RIGHT_X = self.wall_right_x
        self.SCALED_PET_WIDTH = self.pet_width

    def _get_cached_pixmap(self, path):
        if path not in self.pixmap_cache:
            pm = QPixmap(path)
            if pm.isNull(): return None
            self.pixmap_cache[path] = pm
        return self.pixmap_cache[path]

    def _set_animation(self, new_key):
        if not new_key or new_key not in self.animations_data:
            new_key = self.logic.get_safe_loop()
            if not new_key: return

        self.current_anim_key = new_key
        self.current_anim_data = self.animations_data[new_key]
        self.current_animation_speed = self.logic.get_animation_speed(new_key)
        self.animation_index = 0
        self.animation_counter = 0
        
        frame_w = self.current_anim_data["frame_width"]
        frame_h = self.current_anim_data["frame_height"]
        self.pet_width = int(frame_w * self.current_scale_factor)
        self.pet_height = int(frame_h * self.current_scale_factor)
        self._update_world_bounds()

    def _get_scaled_frames(self, mirror):
        """Liefert die fertig zugeschnittenen + skalierten (+ ggf. gespiegelten)
        Frames der aktuellen Animation. Das teure copy()/scaled() passiert nur
        EINMAL pro (Animation, Scale, Spiegelung) und wird danach gecacht."""
        key = (self.current_anim_key, round(self.current_scale_factor, 3), mirror)
        cached = self.frame_cache.get(key)
        if cached is not None:
            return cached

        fs = self._get_cached_pixmap(self.current_anim_data["spritesheet_path"])
        if not fs:
            return None

        frame_w = self.current_anim_data["frame_width"]
        frame_h = self.current_anim_data["frame_height"]
        max_idx = fs.width() // frame_w if frame_w else 0

        frames = []
        for i in range(max_idx):
            frame = fs.copy(QRect(i * frame_w, 0, frame_w, frame_h))
            scaled = frame.scaled(
                self.pet_width, self.pet_height,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            if mirror:
                scaled = scaled.transformed(QTransform().scale(-1, 1))
            frames.append(scaled)

        self.frame_cache[key] = frames
        return frames

    def _update_pet_display(self):
        if self._in_sim_step:
            return   # wird nach den Logik-Schritten einmal pro Bild gezeichnet (_render_frame)
        if self.current_anim_key is None: return
        if self.finja3d is not None:
            self._update_pet_display_3d()
            return

        should_mirror = False
        anim_name = self.current_anim_key.lower()
        if self.current_state in [STATE_WALKING, STATE_FALLING, STATE_JUMPING, STATE_CLIMBING_CEILING, STATE_LANDING, STATE_IDLE_ONE_SHOT]:
            if self.current_walk_direction == -1 and "left" not in anim_name: should_mirror = True
            elif self.current_walk_direction == 1 and "left" in anim_name: should_mirror = True
        if self.current_state == STATE_CLIMBING_WALL:
            authored_anchor = self.current_anim_data.get("anchor", "left")
            should_mirror = (self.current_walk_direction == 1) != (authored_anchor == "right")

        frames = self._get_scaled_frames(should_mirror)
        if not frames: return

        idx = min(self.animation_index, len(frames) - 1)
        frame_sig = (self.current_anim_key, idx, should_mirror, self.pet_width, self.pet_height)
        if frame_sig != self._last_frame_sig:
            self.pet_label.setPixmap(frames[idx])
            self._last_frame_sig = frame_sig

        geometry = QRect(int(self.pet_x), int(self.pet_y), self.pet_width, self.pet_height)
        if self.pet_label.geometry() != geometry:
            self.pet_label.setGeometry(geometry)
            self._sync_overlay_positions()
        if (self.current_anim_data.get("type") in ("walk_loop", "walk_oneshot")
                or self.current_anim_key == WALL_CLIMB_KEY):
            self.walk_tail.follow(geometry, should_mirror, self._walk_tail_clock.elapsed())
        else:
            self.walk_tail.hide()

    def _update_pet_display_3d(self):
        self._step_scale(self._3d_clock.elapsed())
        geometry = QRect(int(self.pet_x), int(self.pet_y), self.pet_width, self.pet_height)
        # Mit Nachkommastellen rechnen: das Fenster springt nur ganze Pixel, Finja wird um den Rest
        # versetzt gezeichnet. So laeuft sie gleichmaessig statt 3-4-3-4 px pro Takt.
        stage = self.stage_widget.mapToGlobal(QPoint(0, 0))
        origin = (stage.x() + self.pet_x, stage.y() + self.pet_y)
        if self._vsync is not None:
            # Erst das im letzten Takt fertig gerechnete Bild zeigen -- gleich nach dem VBlank, also sicher
            # im naechsten Bildschirmbild. Wuerde erst gerechnet (~12 ms), landete es mal ein Bild spaeter.
            if self._3d_pending is not None:
                self._present_3d(*self._3d_pending)
                self._3d_pending = None
            self._vsync.follow(origin[0] + self.pet_width / 2, origin[1] + self.pet_height / 2)
        last, self._3d_last_pos = self._3d_last_pos, origin
        delta = (0.0, 0.0) if last is None else (origin[0] - last[0], origin[1] - last[1])
        cursor = QCursor.pos()
        dt = self._3d_clock.restart() / 1000.0
        allowed = ANIMATION_STATES.get(self.finja3d.action, (STATE_ANIM_3D,))
        if self.finja3d.action is not None and self.current_state not in allowed:
            self.finja3d.stop()        # mitten im Flug gegriffen o. ae.: Animation ausblenden
        self._sync_sleep_3d()
        self._sync_raised_3d()
        self._watch_pinch()
        self.finja3d.set_run(self._gait == "run" and self.current_state == STATE_WALKING)
        self.finja3d.set_mood(self._mood_3d())
        self.finja3d.set_limp(LIMP_ILL if self.mood == MODE_ILL else LIMP_POOR if self.mood == MODE_POOR else 0.0)
        started = time.perf_counter()
        try:
            image = self.finja3d.frame(
                dt, self._mode_3d(), self.current_walk_direction,
                (self.pet_width, self.pet_height), delta, (cursor.x() - origin[0], cursor.y() - origin[1]),
                self.devicePixelRatioF(), mouth=lipsync.current(),
                subpixel=(self.pet_x - geometry.x(), self.pet_y - geometry.y()),
            )
        except Render3DError as error:
            # GPU/Treiber-Problem: einmal melden, dann mit den 2D-Sprites weiterlaufen.
            report_error(error)
            self._stop_3d()
            self._update_pet_display()
            return
        if self._intro is not None:
            self._paint_intro_flash(image)
        pixmap = QPixmap.fromImage(image)
        if self._vsync is not None:
            self._3d_pending = (pixmap, geometry)
        else:
            self._present_3d(pixmap, geometry)
        self.walk_tail.hide()
        self._render_ms.append((time.perf_counter() - started) * 1000.0)

    def _mode_3d(self):
        if self._gait == "crawl" and self.current_state == STATE_WALKING:
            return "idle"          # Krabbeln: die Pose kommt ganz aus der Animation, kein Geh-Clip darunter
        return STATE_3D_MODES.get(self.current_state, "idle")

    def _present_3d(self, pixmap, geometry):
        old = self.pet_label.geometry()
        self.pet_label.setPixmap(pixmap)
        if old != geometry:
            self.pet_label.setGeometry(geometry)
            self._sync_overlay_positions()
        if self._vsync is not None:
            # Sofort zeichnen statt nach dem Takt (dann laege das naechste Rechnen dazwischen)
            self.stage_widget.repaint(old.united(geometry))

    # -- Bildrate und Bildschirm-Takt (VSync, nur im 3D-Modus) --
    def _screen_hz(self):
        screen = self.screen()
        rate = screen.refreshRate() if screen is not None else 0.0
        return rate if rate >= 24 else 60.0

    def _target_fps(self):
        """Gewuenschte Bilder pro Sekunde (0 in den Einstellungen = Bildschirmrate)."""
        return self.settings.get("fps_limit") or self._screen_hz()

    def _frame_interval_ms(self):
        return max(1, round(1000 / self._target_fps()))

    def change_frame_rate(self, fps=None, vsync=None):
        """Bildrate (FPS_CHOICES) und VSync live umstellen. Die Spiel-Logik bleibt bei FPS Schritten pro Sekunde."""
        if fps is not None and fps in FPS_CHOICES:
            self._set_live_setting("fps_limit", fps)
        if vsync is not None:
            self._set_live_setting("vsync", bool(vsync))
        self._stop_vsync()
        self.animation_timer.setInterval(self._frame_interval_ms())
        if self.finja3d is not None:
            self._start_vsync()

    def _start_vsync(self):
        if (self._vsync is not None or not self.settings.get("vsync") or not vsync_clock.available()
                or getattr(self, "animation_timer", None) is None):
            return
        clock = vsync_clock.VSyncClock(self._target_fps(), self)
        clock.tick.connect(self._on_vsync_tick)
        clock.failed.connect(self._on_vsync_failed)
        self._vsync = clock
        self._vsync_last = time.perf_counter()
        self.animation_timer.stop()
        clock.start()
        self._vsync_watchdog.start()

    def _stop_vsync(self):
        clock, self._vsync = self._vsync, None
        self._vsync_watchdog.stop()
        if clock is not None:
            clock.stop()
            clock.deleteLater()
        timer = getattr(self, "animation_timer", None)
        if timer is not None and not timer.isActive():
            timer.start(self._frame_interval_ms())

    def _on_vsync_tick(self):
        clock = self._vsync
        if clock is None:   # noch ein Takt unterwegs, waehrend schon gestoppt wurde
            return
        self._vsync_last = time.perf_counter()
        if self.animation_timer.isActive():   # VBlanks sind wieder da: Ersatz-Timer aus
            self.animation_timer.stop()
        try:
            self.update_game_state()
        finally:
            clock.consumed()

    def _check_vsync(self):
        """Wachhund: Kommen keine VBlanks mehr (Monitor schlaeft, Treiber-Reset, Remote Desktop), laeuft
        Finja mit dem normalen Timer weiter, bis sie wiederkommen -- sie friert nie ein."""
        if self._vsync is None or self.animation_timer.isActive():
            return
        if time.perf_counter() - self._vsync_last > VSYNC_STALL_S:
            self.animation_timer.start(self._frame_interval_ms())

    def _on_vsync_failed(self, reason):
        report_error(DisplaySyncError(f"Bildschirm-Takt nicht verfuegbar: {reason}"), level=logging.WARNING)
        self._stop_vsync()

    def _mood_3d(self):
        """Grundstimmung fuer das 3D-Gesicht/die Haltung aus Mood, Beduerfnissen und Langeweile."""
        if self.mood == MODE_ILL:
            return "ill"
        if self.stats.is_exhausted():
            return "tired"
        if self.mood == MODE_POOR or self.stats.is_hungry() or self.stats.is_thirsty():
            return "sad"
        if (time.monotonic() - self._last_interaction) / 60.0 >= BORED_AFTER_MIN:
            return "bored"
        return "happy" if self.mood == MODE_HAPPY else "normal"

    def _react_3d(self, name, duration=1.6):
        """Kurze 3D-Reaktion (joy/surprised/sad/tired/ill); ohne 3D passiert nichts."""
        if self.finja3d is None:
            return
        if name == "joy":
            self.finja3d.joy(duration)
        else:
            self.finja3d.react(name, duration)

    def _decision_context(self):
        return DecisionContext(
            state=self.current_state,
            strength=self.stats.strength,
            ill=self.stats.cal_mode() == "Ill",
            stage_width=self.BUEHNEN_BREITE,
            pet_center_x=self.pet_x + self.pet_width / 2,
        )

    def _manual_climb_decision(self):
        if (self.stats.now_work is not None
                or self.current_state not in (STATE_IDLE_SAFE_LOOP, STATE_IDLE_ONE_SHOT, STATE_WALKING)):
            return None
        return self.logic.wall_climb_decision(self._decision_context())

    def _try_wall_climb(self):
        decision = self._manual_climb_decision()
        if decision is not None:
            self._apply_animation_decision(decision)

    def brain_make_decision(self):
        self.WALL_LEFT_X = self.wall_left_x
        self.WALL_RIGHT_X = self.wall_right_x
        self.SCALED_PET_WIDTH = self.pet_width
        
        try:
            decision = self.logic.make_decision(self._decision_context())
        except Exception as e:
            report_error(AnimationDecisionError(
                "Animationsentscheidung ist fehlgeschlagen; Idle-Fallback wird verwendet.",
                module="animation.decision",
                cause=e,
            ))
            decision = None

        if decision is None:
            # Checke bald wieder (wichtig für Schlafzeit!)
            self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION, MAX_IDLE_TIME_BEFORE_DECISION))
            return

        if decision.walk is not None and decision.walk.is_climbing and self.stats.now_work is not None:
            self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION, MAX_IDLE_TIME_BEFORE_DECISION))
            return
        if decision.state == STATE_IDLE_SAFE_LOOP and self._try_idle_animation():
            return
        decision, peek = self._maybe_peek(decision)
        self._apply_animation_decision(decision)
        self._peek_pending = peek
        if peek:
            self._set_gait("walk")      # zum Versteck wird gegangen

    def _try_idle_animation(self):
        """Statt nur zu stehen manchmal eine Idle-Geste (Gaehnen, Hocken, Sitzen, Umschauen, Langeweile, Knie umarmen, Nachdenken, Pfoten, Herz,
        Seifenblasen)."""
        if self.finja3d is None or self.stats.now_work is not None or random.random() >= IDLE_ANIM_CHANCE:
            return False
        mood = self._mood_3d()
        options = []
        for anim_id, (weight, loop, reaction) in IDLE_ANIMATIONS.items():
            if not self.finja3d.has_animation(anim_id):
                continue
            if mood in ("ill", "tired"):
                weight *= {"yawn": 3.0, "sit": 2.0, HUG_KNEES_ANIMATION: 4.0}.get(anim_id, 0.0)   # krank/muede: kein Herumalbern
            elif mood == "bored":
                weight *= {"bored": 5.0, "look_around": 1.8, "think": 1.8, "squat": 1.5, "sit": 1.5, "bubbles": 2.0,
                           HUG_KNEES_ANIMATION: 1.8, "heart": 0.0}.get(anim_id, 1.0)
            elif mood == "happy":
                weight *= {"heart": 3.0, "bored": 0.0, HUG_KNEES_ANIMATION: 0.4}.get(anim_id, 1.0)
            elif mood == "sad":
                weight *= {HUG_KNEES_ANIMATION: 5.0}.get(anim_id, 1.0)
            if weight > 0:
                options.append((anim_id, weight, loop, reaction))
        if not options:
            return False
        anim_id, _, loop, reaction = random.choices(options, weights=[o[1] for o in options])[0]
        seconds = random.uniform(*loop) if loop else self.finja3d.phase_seconds(anim_id, "B")
        if not self._play_scene(anim_id, seconds):
            return False
        if reaction is not None:
            self._react_3d(reaction, 2.5)
        if anim_id == BORED_ANIMATION and mood == "bored" and random.random() < BORED_LINE_CHANCE:
            self._bubble_event("bored")
        if anim_id == HUG_KNEES_ANIMATION and random.random() < HUG_KNEES_LINE_CHANCE:
            self._bubble_event("hug_knees")
        return True

    def _maybe_peek(self, decision):
        """Aus einem Spaziergang wird manchmal: zum naeheren Rand, dahinter verstecken, hervorlugen."""
        walk = decision.walk
        if (walk is None or walk.is_climbing or self.finja3d is None
                or not self.finja3d.has_animation(PEEK_ANIMATION)
                or self.stats.now_work is not None or random.random() >= PEEK_CHANCE):
            return decision, False
        side = -1 if self.pet_x_mid < self.BUEHNEN_BREITE / 2 else 1
        edge = 0 if side == -1 else self.BUEHNEN_BREITE
        hide = self.logic.walk_decision(edge + side * PEEK_EDGE_M * self.pet_height / VIEW_HEIGHT_M, side)
        return (decision, False) if hide is None else (hide, True)

    def _apply_animation_decision(self, decision):
        new_state, new_key = decision.state, decision.animation
        self._peek_pending = False
        logger.debug("Animationsentscheidung: Zustand=%s, Animation=%s", new_state, new_key)

        self.current_state = new_state
        
        # --- WALKING START LOGIC (A -> B) ---
        if new_state == STATE_WALKING:
            # Wenn new_key None ist, können wir nichts ersetzen!
            # Also nehmen wir entweder den Loop-Key oder einen Default.
            proposed_key = new_key if new_key else self.logic.get_safe_loop()
            
            # Prüfen ob es eine Start-Animation (A) gibt
            # Die Logik gibt uns normalerweise den Loop (B)
            # Wir versuchen "B_" durch "A_" zu ersetzen
            start_key = proposed_key.replace(".B_", ".A_")
            
            # Falls nicht im B-Format, versuche .Loop -> .A_
            if start_key == proposed_key:
                 start_key = proposed_key.replace(".Loop", ".A_")

            if start_key != proposed_key and start_key in self.animations_data:
                logger.debug("Laufen mit Phase A: %s", start_key)
                self.current_walk_phase = "A"
                self._set_animation(start_key)
            else:
                logger.debug("Laufen beginnt in Phase B: %s", proposed_key)
                self.current_walk_phase = "B"
                self._set_animation(proposed_key)
        else:
            if new_key: self._set_animation(new_key)
            
        self.brain_timer.stop()
        
        if new_state == STATE_WALKING and decision.walk is not None:
            self.current_walk_target_x = decision.walk.center_x - (self.pet_width // 2)
            self.current_walk_direction = decision.walk.direction
            self.is_walking_to_climb = decision.walk.is_climbing
            if self.is_walking_to_climb and self._wall_clip() is None:
                self.dynamic_animations.request_wall_climb(self.animations_data[WALL_SOURCE_KEY])
        elif new_state in (STATE_ACTION_START, STATE_ACTION_LOOP):
            self.current_action_base = decision.action_base
        walking = new_state == STATE_WALKING and decision.walk is not None and not self.is_walking_to_climb
        self._set_gait(self._pick_gait(decision.walk) if walking else "walk")

        if new_state == STATE_ACTION_LOOP:
            self.action_timer.start(random.randint(MIN_ACTION_LOOP_DURATION, MAX_ACTION_LOOP_DURATION))
        elif new_state == STATE_IDLE_SAFE_LOOP:
             self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION, MAX_IDLE_TIME_BEFORE_DECISION))
        elif new_state == STATE_SLEEP_LOOP:
             # Im Schlaf checken wir seltener (alle 10s), ob sie aufwachen soll
             self.brain_timer.start(10000)

    def _wall_clip(self):
        authored = self.logic.get_animation_for_action("climb_wall")
        if authored in self.animations_data:
            return authored
        if WALL_CLIMB_KEY in self.animations_data:
            return WALL_CLIMB_KEY
        return None

    def _advance_wall_approach(self):
        side = self.current_walk_direction
        # Der Pixelabstand der ausgestreckten Hand vom linken Spriterand bestimmt den Halt.
        hand_offset = self.pet_width * WALL_GRIP_X
        wall = -hand_offset if side == -1 else self.BUEHNEN_BREITE - self.pet_width + hand_offset
        distance = abs(wall - self.pet_x)
        step = min(WALL_APPROACH_SPEED, max(1, distance * 0.25))
        next_x = self.pet_x + side * step
        self.pet_x = max(wall, next_x) if side == -1 else min(wall, next_x)
        if self.pet_x == wall:
            self.is_walking_to_climb = False
            self.current_walk_phase = None
            self.current_state = STATE_CLIMBING_WALL
            self._wall_start_x, self._wall_start_y = self.pet_x, self.pet_y
            # Wie hoch: ein Teil der freien Wand, damit sie auf dem ganzen Bildschirm nicht nach 190 px stoppt.
            free = max(0.0, self.pet_y - max(self.ceiling_y, 0))
            self._wall_climb_distance = min(free, max(WALL_CLIMB_DISTANCE, free * random.uniform(*WALL_CLIMB_SHARE)))
            self._wall_to_ceiling = (self.finja3d is not None and self.finja3d.has_animation(CEILING_ANIMATION)
                                     and random.random() < CEILING_CHANCE)
            if self._wall_to_ceiling:
                self._wall_climb_distance = free
            self._set_animation(WALL_SOURCE_KEY)
            self._wall_clip_started = False
            self._wall_clock.start()

    def _advance_walk_position(self):
        side = self.current_walk_direction
        target = self.current_walk_target_x
        if target is None:
            target = self.wall_left_x if side == -1 else self.wall_right_x
        if not self._peek_pending:          # das Versteck liegt absichtlich hinter dem Rand
            target = max(self.wall_left_x, min(target, self.wall_right_x))
        distance = side * (target - self.pet_x)
        speed = self.current_walk_speed * self.current_scale_factor / SCALE_FACTOR
        if self.finja3d is not None:
            speed *= 1.0 - LIMP_SLOW * self.finja3d.limp
            if self._gait == "run":
                speed *= self.finja3d.run_factor
            elif self._gait == "crawl":
                if time.monotonic() < self._gait_wait_until:
                    return                  # kniet sich noch hin
                speed *= CRAWL_SPEED_SHARE
        step = min(max(0, distance), speed, max(0.5, distance * 0.2))
        self.pet_x += side * step
        if distance > step:
            return
        if self._peek_pending:
            self._start_peek()
            return
        if self._gait == "crawl" and self.finja3d is not None and self.finja3d.action == CRAWL_ANIMATION:
            # Angekommen: als Szene aufstehen lassen (Phase C), danach wie gewohnt ins Idle.
            self._gait = "walk"
            self.current_walk_phase = None
            self.current_state = STATE_ANIM_3D
            self._set_animation(self.logic.get_safe_loop())
            now = time.monotonic()
            self._scene = {"id": CRAWL_ANIMATION, "state": STATE_ANIM_3D, "finish_at": now,
                           "leave_at": now + self.finja3d.finish(CRAWL_ANIMATION), "on_end": None, "hold": None}
            return
        end_key = self.current_anim_key.replace(".B_", ".C_").replace(".Loop", ".C_")
        if end_key != self.current_anim_key and end_key in self.animations_data:
            self.current_walk_phase = "C"
            self._set_animation(end_key)
        else:
            self.current_state = STATE_IDLE_SAFE_LOOP
            self._set_animation(self.logic.get_safe_loop())
            self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION, MAX_IDLE_TIME_BEFORE_DECISION))

    def _advance_wall_climb(self):
        clip_key = self._wall_clip()
        if clip_key is None:
            if not self.dynamic_animations.building or self._wall_clock.elapsed() >= WALL_CLIP_WAIT_MS:
                self.current_state = STATE_IDLE_SAFE_LOOP
                self._set_animation(self.logic.get_safe_loop())
                self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION, MAX_IDLE_TIME_BEFORE_DECISION))
            return
        if not self._wall_clip_started:
            self._set_animation(clip_key)
            self._wall_clock.restart()
            self._wall_clip_started = True

        side = self.current_walk_direction
        peak_y = max(min(20, self._wall_start_y), self._wall_start_y - self._wall_climb_distance)
        ascent_ms = max(1, (self._wall_start_y - peak_y) * 1000 / (CLIMB_SPEED * FPS))
        clip = self.current_anim_data
        fps = clip.get("fps", WALL_CLIMB_FPS)
        if type(fps) is not int or fps <= 0:
            fps = WALL_CLIMB_FPS
        start_frames = clip.get("start_frames", 0)
        release_frames = clip.get("release_frames", 0)
        if (type(start_frames) is not int or type(release_frames) is not int
                or min(start_frames, release_frames) < 0
                or start_frames + release_frames >= clip["frames"]):
            start_frames = release_frames = 0
        loop_frames = clip["frames"] - start_frames - release_frames
        start_ms = start_frames * 1000 / fps
        release_ms = release_frames * 1000 / fps
        elapsed = self._wall_clock.elapsed()
        ascent_elapsed = elapsed - start_ms
        release_elapsed = ascent_elapsed - ascent_ms
        detach_x = self._wall_start_x - 34 * side
        if ascent_elapsed < 0:
            self.animation_index = min(start_frames - 1, int(elapsed * fps / 1000))
        elif release_elapsed < 0:
            self.pet_y = self._wall_start_y - (self._wall_start_y - peak_y) * ascent_elapsed / ascent_ms
            frame = int(ascent_elapsed * fps / 1000)
            self.animation_index = start_frames + (frame % loop_frames if clip.get("loop", True)
                                                    else min(frame, loop_frames - 1))
        elif self._wall_to_ceiling:
            self._start_ceiling(-side)
            return
        elif release_elapsed < release_ms:
            progress = release_elapsed / release_ms
            progress = progress * progress * (3 - 2 * progress)
            self.pet_x = self._wall_start_x + (detach_x - self._wall_start_x) * progress
            self.pet_y = peak_y
            self.animation_index = start_frames + loop_frames + min(release_frames - 1, int(release_elapsed * fps / 1000))
        else:
            # Ohne gezeichneten Abstoß beginnt die Fallbewegung an der letzten Kletterposition.
            if release_frames:
                self.pet_x = detach_x
            self.pet_y = peak_y
            self.is_on_ground = False
            if self._start_flying(-side):
                return
            self.pet_vx, self.pet_vy = -side * JUMP_FORCE_X, 0
            self.current_state = STATE_FALLING
            fall = self.logic.get_animation_for_action("fall_loop")
            self._set_animation(fall if fall in self.animations_data else WALL_SOURCE_KEY)
            return

        self.pet_x_mid = self.pet_x + self.pet_width // 2
        self.pet_y_mid = self.pet_y + self.pet_height // 2

    def _shutdown_voice(self):
        self.dynamic_animations.close()
        self.voice_worker.stop()
        tts_client.shutdown()
        stt_client.shutdown()
        if self.omni_worker is not None:
            self.omni_worker.stop()
        if self.omni_service is not None:
            self.omni_service.stop()

    def closeEvent(self, event):
        # Fortschritt sichern, bevor irgendwas anderes passiert
        self._settings_save_timer.stop()
        self._flush_settings()
        self.stats.save()
        self._close_music_meter()
        if self.current_state == STATE_SHUTDOWN_ANIM:
            self._stop_3d()
            self._shutdown_voice()
            event.accept()
            return
        if self._play_scene(SHUTDOWN_ANIMATION, SHUTDOWN_WAVE_S, state=STATE_SHUTDOWN_ANIM, on_end=QApplication.quit):
            QTimer.singleShot(SHUTDOWN_MAX_MS, QApplication.quit)   # falls die Szene nicht zu Ende kommt
            event.ignore()
            return
        key = self.logic.get_shutdown_animation()
        if key:
            self.current_state = STATE_SHUTDOWN_ANIM
            self._set_animation(key)
            self.brain_timer.stop()
            self.action_timer.stop()
            event.ignore()
        else:
            self._stop_3d()
            self._shutdown_voice()
            event.accept()

    def stop_action_loop(self):
        end_key = self.logic.get_action_animation(self.current_action_base, "C")
        if end_key:
            self.current_state = STATE_ACTION_END
            self._set_animation(end_key)
        else:
            self.current_state = STATE_IDLE_SAFE_LOOP
            self._set_animation(self.logic.get_safe_loop())
            self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION, MAX_IDLE_TIME_BEFORE_DECISION))
        self.current_action_base = None

    def _handle_physics(self):
        if self.current_state == STATE_RAISED:
            self.is_on_ground = False        # haengt an der Maus: keine Schwerkraft
            return
        # NEU: Auch bei Sleep keine Physik, damit sie nicht durch den Boden fällt!
        if self.current_state in [STATE_BALL_INTRO, STATE_CLIMBING_WALL, STATE_CLIMBING_CEILING, STATE_START_ANIM, STATE_SHUTDOWN_ANIM, STATE_ACTION_START, STATE_ACTION_LOOP, STATE_ACTION_END, STATE_SLEEP_START, STATE_SLEEP_LOOP, STATE_SLEEP_END]:
            self.is_on_ground = True 
            return 

        if self.current_state == STATE_FLYING:
            glide = FLY_SPEED_X if self.pet_vx > 0 else -FLY_SPEED_X
            self.pet_vx = glide + (self.pet_vx - glide) * FLY_PUSH_DECAY
            # Steiler sinken, wenn sonst die andere Wand vor dem Boden kaeme: so landet sie immer mit Rolle.
            to_wall = (self.wall_right_x - self.pet_x) if self.pet_vx > 0 else (self.pet_x - self.wall_left_x)
            ticks_left = max(1.0, 0.8 * to_wall / max(abs(self.pet_vx), 1.0))
            sink = max(FLY_MAX_SINK, (self.ground_y - self.pet_y) / ticks_left)
            self.pet_vy = min(self.pet_vy + self.current_gravity * max(FLY_GRAVITY_SHARE, sink / 8.0), sink)
        else:
            self.pet_vy += self.current_gravity
        self.pet_y += self.pet_vy

        if self.current_state in [STATE_FALLING, STATE_JUMPING, STATE_FLYING, STATE_LANDING]:
            if self.current_state == STATE_LANDING:
                self.pet_vx *= LAND_FRICTION
            self.pet_x += self.pet_vx
            hit_wall = (self.pet_vx < 0 and self.pet_x <= self.wall_left_x) or \
                (self.pet_vx > 0 and self.pet_x >= self.wall_right_x)
            if hit_wall:
                self.pet_x = max(self.wall_left_x, min(self.pet_x, self.wall_right_x))
                self.pet_vx = 0
                if self.current_state == STATE_FLYING:   # andere Wand erreicht: normal weiterfallen
                    self.current_state = STATE_FALLING
                    if self.finja3d is not None:
                        self.finja3d.stop()

        if self.pet_y >= self.ground_y:
            self.pet_y = self.ground_y
            self.pet_vy = 0
            flying_vx = self.pet_vx if self.current_state == STATE_FLYING else 0.0
            if self._landing_until is None:
                self.pet_vx = 0

            if not self.is_on_ground:
                self.is_on_ground = True
                if self.current_state == STATE_FLYING:
                    self._land_flying(flying_vx)
                elif self.current_state in [STATE_FALLING, STATE_JUMPING]:
                    landing_direction = 1 if self.current_walk_direction == 1 else -1
                    land_key = self.logic.get_animation_for_action("fall_land", landing_direction)
                    if land_key in self.animations_data:
                        self.current_state = STATE_LANDING
                        self._set_animation(land_key)
                    else:
                        self.current_state = STATE_IDLE_SAFE_LOOP
                        self._set_animation(self.logic.get_safe_loop())
                        self.brain_timer.start(random.randint(MIN_IDLE_TIME_FIRST_DECISION, MAX_IDLE_TIME_FIRST_DECISION))
        else:
            self.is_on_ground = False
            if self.current_state not in [STATE_FALLING, STATE_LANDING, STATE_JUMPING, STATE_FLYING]:
                 self.current_state = STATE_FALLING
                 self.brain_timer.stop()
                 self.action_timer.stop()
                 fall_key = self.logic.get_animation_for_action("fall_loop", self.current_walk_direction)
                 self._set_animation(fall_key or self.logic.get_safe_loop())

        self.pet_x_mid = self.pet_x + (self.pet_width // 2)
        self.pet_y_mid = self.pet_y + (self.pet_height // 2)

    def _start_peek(self):
        """Am Versteck angekommen: umdrehen und zur Bildschirmmitte hervorlugen (Animation "peek")."""
        self._peek_pending = False
        if self.finja3d is None or not self.finja3d.has_animation(PEEK_ANIMATION):
            self._leave_peek(-self.current_walk_direction)
            return
        self._peek_side = self.current_walk_direction
        self.current_state = STATE_PEEKING
        self.current_walk_phase = None
        self.current_walk_direction = -self._peek_side
        self._set_animation(self.logic.get_safe_loop())
        self._peek_until = time.monotonic() + random.uniform(*PEEK_SECONDS)
        self._peek_leave_at = None
        self.finja3d.play(PEEK_ANIMATION)

    def _advance_peek(self):
        now = time.monotonic()
        if self.finja3d is None or self.finja3d.action != PEEK_ANIMATION:
            self._leave_peek(-self._peek_side)        # 3D weg o. ae.: gleich wieder reinlaufen
            return
        if self._peek_leave_at is None and now >= self._peek_until:
            self._peek_leave_at = now + self.finja3d.finish(PEEK_ANIMATION)
        if self._peek_leave_at is not None and now >= self._peek_leave_at:
            self._leave_peek(-self._peek_side)

    def _leave_peek(self, direction):
        """Aus dem Versteck wieder ein Stueck in den Bildschirm laufen."""
        self._peek_leave_at = None
        width = self.BUEHNEN_BREITE
        low, high = (0.25, 0.6) if direction == 1 else (0.4, 0.75)
        decision = self.logic.walk_decision(random.uniform(low, high) * width, direction)
        if decision is not None:
            self._apply_animation_decision(decision)
            return
        self.pet_x = max(self.wall_left_x, min(self.pet_x, self.wall_right_x))
        self.current_state = STATE_IDLE_SAFE_LOOP
        self._set_animation(self.logic.get_safe_loop())
        self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION, MAX_IDLE_TIME_BEFORE_DECISION))

    # -- Szenen: eine Mod-Animation ohne eigene Bewegung abspielen ---------------------------------
    def _play_scene(self, anim_id, loop_s=None, state=STATE_ANIM_3D, on_end=None, hold=None, item=None):
        """A spielen, B loop_s Sekunden halten, dann C. Danach on_end() oder zurueck ins Idle.
        hold() = optional: solange das True liefert, bleibt sie in B (z. B. waehrend sie spricht).
        item = Prop-id fuer "$item" in der Animation (z. B. das gekaufte Essen).
        False ohne 3D oder ohne diese Animation (dann passiert nichts)."""
        if self.finja3d is None or not self.finja3d.has_animation(anim_id):
            return False
        self.brain_timer.stop()
        self.action_timer.stop()
        self.current_state = state
        self.current_walk_phase = None
        self.is_walking_to_climb = False
        self._peek_pending = False
        self._gait = "walk"
        self._set_animation(self.logic.get_safe_loop())
        self.finja3d.play(anim_id, item=item)
        lead = self.finja3d.phase_seconds(anim_id, "A") or 0.0
        if self.finja3d.phase_seconds(anim_id, "B") is not None:
            lead += loop_s or 0.0
        self._scene = {"id": anim_id, "state": state, "finish_at": time.monotonic() + lead,
                       "leave_at": None, "on_end": on_end, "hold": hold}
        return True

    def _advance_scene(self):
        scene, now = self._scene, time.monotonic()
        if self.finja3d is None or self.finja3d.action != scene["id"]:
            self._end_scene()
            return
        if scene["leave_at"] is None and scene["hold"] is not None and scene["hold"]():
            scene["finish_at"] = max(scene["finish_at"], now + HOLD_TAIL_S)
        if scene["leave_at"] is None and now >= scene["finish_at"]:
            scene["leave_at"] = now + self.finja3d.finish(scene["id"])
        if scene["leave_at"] is not None and now >= scene["leave_at"]:
            self._end_scene()

    def _end_scene(self):
        scene, self._scene = self._scene, None
        if scene is not None and scene["on_end"] is not None:
            scene["on_end"]()
            return
        if self.current_state == STATE_ANIM_3D:
            self.current_state = STATE_IDLE_SAFE_LOOP
            self._set_animation(self.logic.get_safe_loop())
            self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION, MAX_IDLE_TIME_BEFORE_DECISION))

    def _pet_reaction(self, pos):
        """Streicheln in 3D: oben = Kopf (ducken, wiegen), sonst Koerper (verlegen wegdrehen)."""
        if self.finja3d is None:
            return
        scene = self._scene
        if (scene is not None and self.current_state == STATE_ANIM_3D and scene["leave_at"] is None
                and scene["id"] in (PET_HEAD_ANIMATION, PET_BODY_ANIMATION)):
            scene["finish_at"] = max(scene["finish_at"], time.monotonic() + PET_LOOP_S)   # weiter streicheln
            return
        idle_gesture = (scene is not None and self.current_state == STATE_ANIM_3D
                        and scene["id"] in IDLE_ANIMATIONS)
        if self.current_state != STATE_IDLE_SAFE_LOOP and not idle_gesture:
            return              # beim Laufen, Schlafen usw. reicht das Laecheln
        geometry = self.pet_label.geometry()
        if not geometry.contains(pos.toPoint()):
            return
        share = (pos.y() - geometry.y()) / max(1, geometry.height())
        self._play_scene(PET_HEAD_ANIMATION if share < PET_HEAD_SHARE else PET_BODY_ANIMATION, PET_LOOP_S)

    def _heart_on_pet(self):
        """Streicheln bei voller Stimmung: manchmal malt sie ein Herz. True = statt der normalen Reaktion."""
        if self.finja3d is None or self.stats.feeling < FEELING_MAX or self._mood_3d() in ("ill", "tired"):
            return False
        scene = self._scene["id"] if self._scene is not None and self.current_state == STATE_ANIM_3D else None
        if scene == HEART_ANIMATION:
            return True             # beim Malen nicht unterbrechen
        if self.current_state != STATE_IDLE_SAFE_LOOP and scene not in (PET_HEAD_ANIMATION, PET_BODY_ANIMATION):
            return False
        if random.random() >= HEART_PET_CHANCE:
            return False
        if not self._play_scene(HEART_ANIMATION, self.finja3d.phase_seconds(HEART_ANIMATION, "B")):
            return False
        self._bubble_event("heart")
        return True

    def _play_startup(self):
        """Begruessung beim Start: durch die Tuer. Fehlt die Animation oder die Tuer (andere Figur, Mod), winkt sie
        nur. Ohne 3D passiert nichts. Phase A laeuft immer zu Ende: Die Szenen-Uhr tickt schon, waehrend das Programm
        noch laedt, sonst wuerde ein langsamer Start den Auftritt abschneiden."""
        if self.finja3d is None:
            return False
        has_door = all(self.finja3d.has_prop(ref) for ref in self.finja3d.animation_props(STARTUP_DOOR_ANIMATION))
        if has_door and self._play_scene(STARTUP_DOOR_ANIMATION, STARTUP_DOOR_WAVE_S,
                                         hold=lambda: self.finja3d.phase == "A"):
            return True
        return self._play_scene(STARTUP_ANIMATION, STARTUP_WAVE_S)

    # -- Neujahr --
    def _newyear_due(self, now):
        """Anfang Januar und dieses Jahr noch nicht gefeiert?"""
        return now.month == 1 and now.day <= NEWYEAR_DAYS and self.settings.get("newyear_seen") != now.year

    def _newyear_tick(self):
        now = datetime.datetime.now()
        if self._newyear_due(now) and not self._play_newyear(now.year):
            self.newyear_timer.start(NEWYEAR_RETRY_MS)
            return
        midnight = datetime.datetime(now.year + 1, 1, 1)
        wait_ms = math.ceil((midnight - now).total_seconds() * 1000)
        self.newyear_timer.start(max(1, min(NEWYEAR_CHECK_MS, wait_ms)))

    def _play_newyear(self, year):
        """Wunderkerze und Feuerwerk mit Neujahrsgruss, ohne 3D nur der Gruss. False = gerade beschaeftigt
        (Schlafen, Arbeit, Laufen, Reden, andere Szene); eine Idle-Geste bricht sie dafuer ab."""
        idle_gesture = (self._scene is not None and self.current_state == STATE_ANIM_3D
                        and self._scene["id"] in IDLE_ANIMATIONS)
        if (self.current_state != STATE_IDLE_SAFE_LOOP and not idle_gesture) or self.stats.now_work is not None:
            return False
        if self._tts_lock.locked():
            return False
        if self.finja3d is not None and self._play_scene(NEWYEAR_ANIMATION,
                                                         self.finja3d.phase_seconds(NEWYEAR_ANIMATION, "B")):
            self._react_3d("joy", 4.0)
        self.settings.set("newyear_seen", year)
        self._bubble_event("newyear", year=year)
        return True

    # -- Ball-Intro (Easter Egg beim Start, siehe ball_intro.py) --
    def _start_ball_intro(self, force=False):
        """Selten (ball_intro.CHANCE) statt des normalen Starts: "Finja, dein Auftritt!", der Ball fliegt herein,
        Finja kommt heraus. force = Debug-Taste. False ohne 3D oder ohne Ball-Prop (dann normaler Start)."""
        if self.finja3d is None or self._intro is not None:
            return False
        if not force and random.random() >= ball_intro.CHANCE:
            return False
        prop = self.finja3d.prop_model(ball_intro.BALL_PROP)
        if prop is None:
            return False
        self.brain_timer.stop()
        self.action_timer.stop()
        self._scene = None
        self.finja3d.stop()
        self.current_state = STATE_BALL_INTRO
        self.current_walk_phase = None
        self.is_walking_to_climb = False
        self._peek_pending = False
        self._gait = "walk"
        self._set_animation(self.logic.get_safe_loop())
        radius_m = (prop.high[1] - prop.low[1]) / 2 * ball_intro.BALL_SCALE
        timeline = ball_intro.BallIntro(random.choice((-1, 1)), self.BUEHNEN_BREITE, self.BUEHNEN_BREITE / 2,
                                        self.pet_height, radius_m * Finja3D.pixels_per_meter(self.pet_height))
        self._intro = {"timeline": timeline, "prop": prop, "start": None, "called": False, "emerged": False,
                       "frame": None}
        self.finja3d.set_spawn(0.0)
        self._advance_intro()
        return True

    def _advance_intro(self):
        intro = self._intro
        allowed = (STATE_ANIM_3D, STATE_IDLE_SAFE_LOOP) if intro["emerged"] else (STATE_BALL_INTRO,)
        if self.finja3d is None or self.current_state not in allowed:
            self._end_intro()          # 3D aus, Hochheben, Beenden ...: Finja sofort normal zeigen
            return
        now = time.monotonic()
        if intro["start"] is None:
            if not self.isVisible():
                self.finja3d.set_spawn(0.0)
                return                 # beim Programmstart: erst loslegen, wenn das Fenster steht
            intro["start"] = now
        timeline = intro["timeline"]
        frame = timeline.at(now - intro["start"])
        intro["frame"] = frame
        if not intro["called"]:
            intro["called"] = True
            anchor = self._overlay_anchor()
            self.bubble.say(tr(ball_intro.CALL_TEXT), anchor.x(), anchor.y(),
                            duration_ms=int((ball_intro.FLY_S + 0.3) * 1000))
        if frame.phase == "done":
            self._end_intro()
            return
        if frame.phase == "emerge":
            self.pet_x, self.pet_y = frame.x - self.pet_width / 2, self.ground_y
            if not intro["emerged"]:
                intro["emerged"] = True
                if not self._play_scene(STARTUP_ANIMATION, STARTUP_WAVE_S):
                    self._intro_to_idle()
        else:
            self.pet_x, self.pet_y = frame.x - self.pet_width / 2, self.ground_y - frame.lift
        self.finja3d.set_spawn(frame.finja)
        self.finja3d.set_free_props([self._intro_ball(frame)] if frame.visible_ball else [])

    def _intro_ball(self, frame):
        """(Prop-id, 4x4 Ball -> Bodenraum, Teile) fuer ein Bild des Intros: liegt vor ihren Fuessen auf."""
        prop = self._intro["prop"]
        centre = (prop.low + prop.high) / 2
        radius = (prop.high[1] - prop.low[1]) / 2 * ball_intro.BALL_SCALE
        matrix = (props3d.affine(translation=(0.0, radius, ball_intro.BALL_FRONT_M))
                  @ props3d.affine(props3d.euler_matrix((0.0, 0.0, frame.spin)))
                  @ props3d.affine(scale=ball_intro.BALL_SCALE * frame.ball)
                  @ props3d.affine(translation=-centre))
        parts = {}
        if frame.lid > 0.0:
            parts[ball_intro.LID_PART] = props3d.affine(props3d.euler_matrix((-frame.lid, 0.0, 0.0)))
        return ball_intro.BALL_PROP, matrix, parts

    def _paint_intro_flash(self, image):
        """Lichtblitz, wenn der Ball aufgeht: weicher rosa-weisser Schein ueber dem Ball (nur 2D-Malerei)."""
        frame = self._intro.get("frame")
        if frame is None or frame.flash <= 0.01:
            return
        width, height = self.pet_width, self.pet_height
        ppm = Finja3D.pixels_per_meter(height)
        prop = self._intro["prop"]
        radius = (prop.high[1] - prop.low[1]) / 2 * ball_intro.BALL_SCALE * ppm
        centre = QPointF(width / 2, height * (1.0 - FEET_MARGIN) - radius)
        reach = min(radius * (2.0 + 6.0 * frame.flash), width / 2, centre.y())   # nie ueber den Bildrand
        glow = QRadialGradient(centre, reach)
        glow.setColorAt(0.0, QColor(255, 255, 255, int(235 * frame.flash)))
        glow.setColorAt(0.35, QColor(255, 190, 235, int(150 * frame.flash)))
        glow.setColorAt(1.0, QColor(255, 160, 230, 0))
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(centre, reach, reach)
        painter.end()

    def _end_intro(self):
        intro, self._intro = self._intro, None
        if self.finja3d is not None:
            self.finja3d.set_spawn(1.0)
            self.finja3d.set_free_props([])
        if intro is not None and self.current_state == STATE_BALL_INTRO:
            self.pet_x, self.pet_y = intro["timeline"].land_x - self.pet_width / 2, self.ground_y
            self._intro_to_idle()

    def _intro_to_idle(self):
        self.current_state = STATE_IDLE_SAFE_LOOP
        self._set_animation(self.logic.get_safe_loop())
        self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION, MAX_IDLE_TIME_BEFORE_DECISION))

    def _scene_slot_free(self):
        """Darf eine Reaktion (Beduerfnis, Stimmung, Level-up, Tanzen) jetzt starten? Nur wenn sie steht
        oder gerade bloss eine Idle-Geste macht -- nie beim Laufen, Schlafen, Arbeiten, Fliegen usw."""
        if self.finja3d is None or self.stats.now_work is not None:
            return False
        scene = self._scene
        if scene is None:
            return self.current_state == STATE_IDLE_SAFE_LOOP
        return (self.current_state == STATE_ANIM_3D and scene["leave_at"] is None
                and scene["id"] in IDLE_ANIMATIONS)

    def _maybe_say_gesture(self):
        """Spricht sie, waehrend sie nur steht: mit den Haenden mitreden (Stil nach Stimmung)."""
        if (self._scene is not None or self.current_state != STATE_IDLE_SAFE_LOOP or self.finja3d is None
                or self.stats.now_work is not None or not lipsync.speaking()):
            return
        mood = self._mood_3d()
        anim_id = SAY_ANIMATIONS.get(mood, SAY_DEFAULT_ANIMATION)
        if self.finja3d.has_animation(SAY_SERIOUS_ANIMATION) and random.random() < SAY_SERIOUS_CHANCE.get(mood, 0.0):
            anim_id = SAY_SERIOUS_ANIMATION
        self._play_scene(anim_id, 0.0, hold=lipsync.speaking)

    def _sync_raised_3d(self):
        """Hochgehoben: zappeln, solange die Maus sich bewegt -- sonst ruhig haengen ("raised_still")."""
        if self.current_state != STATE_RAISED or not self.finja3d.has_animation(RAISE_STILL_ANIMATION):
            return
        still = time.monotonic() - self._raise_moved_at >= RAISE_STILL_S
        wanted = RAISE_STILL_ANIMATION if still else RAISE_ANIMATION
        if self.finja3d.action != wanted and self.finja3d.has_animation(wanted):
            self.finja3d.play(wanted)

    # -- Gangarten --
    def _pick_gait(self, walk):
        """walk / run / crawl fuer einen Spaziergang. Rennen nur gut gelaunt, nie beim Humpeln."""
        if self.finja3d is None or self.mood in (MODE_ILL, MODE_POOR) or self.stats.is_exhausted():
            return "walk"
        roll = random.random()
        run_chance = RUN_CHANCE.get(self._mood_3d(), 0.0) if self.finja3d.run_clip is not None else 0.0
        if roll < run_chance:
            return "run"
        short = abs(walk.center_x - (self.pet_x + self.pet_width / 2)) <= CRAWL_MAX_SHARE * self.BUEHNEN_BREITE
        if roll < run_chance + CRAWL_CHANCE and short and self.finja3d.has_animation(CRAWL_ANIMATION):
            return "crawl"
        return "walk"

    def _set_gait(self, gait):
        old, self._gait = self._gait, gait
        self._gait_wait_until = 0.0
        if self.finja3d is None:
            self._gait = "walk"
            return
        if gait == "crawl":
            self.finja3d.play(CRAWL_ANIMATION)
            self._gait_wait_until = time.monotonic() + (self.finja3d.phase_seconds(CRAWL_ANIMATION, "A") or 0.0)
        elif old == "crawl" and self.finja3d.action == CRAWL_ANIMATION:
            self.finja3d.stop()

    def _debug_crawl(self):
        """Debug: ein Stueck zur Buehnenmitte krabbeln."""
        if self.finja3d is None or not self.finja3d.has_animation(CRAWL_ANIMATION):
            return
        if self._scene is not None:
            self._scene = None
            self.finja3d.stop()
        center = self.pet_x + self.pet_width / 2
        direction = 1 if center < self.BUEHNEN_BREITE / 2 else -1
        self.brain_timer.stop()
        self.current_state = STATE_WALKING
        self.current_walk_phase = "B"
        self.is_walking_to_climb = False
        self._peek_pending = False
        self.current_walk_direction = direction
        self.current_walk_target_x = self.pet_x + direction * 0.25 * self.BUEHNEN_BREITE
        self._set_gait("crawl")
        self._say(tr("debug.scene", name="crawl"), seconds=2.0)

    # -- Tanzen zur Musik --
    def _sync_music_meter(self):
        """Pegelmesser nur, solange 3D laeuft und die Einstellung an ist -- sonst kein Timer, kein COM."""
        wanted = self.finja3d is not None and self.settings.get("dance_to_music")
        if wanted and self._music_meter is None:
            try:
                self._music_meter = audio_meter.PeakMeter()
            except AudioMeterError as error:
                report_error(error, level=logging.WARNING)
                return
            self._music_samples.clear()
            self._music_timer.start(MUSIC_POLL_MS)
        elif not wanted and self._music_meter is not None:
            self._close_music_meter()

    def _close_music_meter(self):
        self._music_timer.stop()
        meter, self._music_meter = self._music_meter, None
        self._music_samples.clear()
        if meter is not None:
            try:
                meter.close()
            except AudioMeterError as error:
                report_error(error, level=logging.WARNING)

    def _music_share(self):
        samples = self._music_samples
        return sum(samples) / len(samples) if samples else 0.0

    def _poll_music(self):
        if self._music_meter is None:
            return
        if lipsync.speaking():
            self._music_samples.clear()      # ihre eigene Stimme ist keine Musik
            return
        try:
            meter = self._music_meter
            peak = meter.peak() if self.settings.get("dance_to_any_sound") else meter.music_peak()
        except AudioMeterError as error:
            report_error(error, level=logging.WARNING)     # einmal melden, dann bleibt Tanzen aus
            self._close_music_meter()
            return
        self._music_samples.append(peak >= MUSIC_PEAK)
        now = time.monotonic()
        if (len(self._music_samples) < self._music_samples.maxlen or now < self._dance_after
                or self._music_share() < MUSIC_START_SHARE or self._mood_3d() in ("ill", "tired")
                or not self._scene_slot_free()):
            return
        started = now
        hold = lambda: self._music_share() >= MUSIC_KEEP_SHARE and time.monotonic() - started < DANCE_MAX_S
        if self._play_scene(DANCE_ANIMATION, 0.0, hold=hold):
            self._dance_after = started + DANCE_MAX_S + DANCE_COOLDOWN_S

    def _sync_sleep_3d(self):
        """Schlaf-Zustaende -> Animation "sleep": hinlegen, schlafen, bei STATE_SLEEP_END aufstehen."""
        if not self.finja3d.has_animation(SLEEP_ANIMATION):
            return
        if self.current_state in (STATE_SLEEP_START, STATE_SLEEP_LOOP):
            if self.finja3d.action != SLEEP_ANIMATION:
                self.finja3d.play(SLEEP_ANIMATION)
        elif (self.current_state == STATE_SLEEP_END and self.finja3d.action == SLEEP_ANIMATION
              and not self.finja3d.finishing):
            self.finja3d.finish(SLEEP_ANIMATION)

    def _start_ceiling(self, direction):
        """Oben an der Wand angekommen: an der Bildschirmkante weiter hangeln (Animation "ceiling")."""
        self._wall_to_ceiling = False
        self.current_state = STATE_CLIMBING_CEILING
        self.current_walk_direction = direction
        self.is_on_ground = False
        self.pet_vx = self.pet_vy = 0
        self._ceiling_left = self.BUEHNEN_BREITE * random.uniform(*CEILING_SHARE)
        self._ceiling_clock.start()
        self.finja3d.play(CEILING_ANIMATION)

    def _advance_ceiling(self):
        if self.finja3d is None:           # 3D ausgefallen: 2D hat keine Decken-Bilder
            self._drop_from_ceiling()
            return
        grip_y = -self.pet_height * CEILING_GRIP_SHARE
        self.pet_y += max(-CEILING_SETTLE_PX, min(CEILING_SETTLE_PX, grip_y - self.pet_y))
        if self._ceiling_clock.elapsed() >= CEILING_START_S * 1000:
            side = self.current_walk_direction
            step = CEILING_SPEED_M * self.pet_height / VIEW_HEIGHT_M / FPS
            limit = self.wall_left_x if side == -1 else self.wall_right_x
            step = min(step, max(0.0, side * (limit - self.pet_x)))
            self.pet_x += side * step
            self._ceiling_left -= step
            if self._ceiling_left <= 0 or step <= 0:
                self._drop_from_ceiling()
                return
        self.pet_x_mid = self.pet_x + self.pet_width // 2
        self.pet_y_mid = self.pet_y + self.pet_height // 2

    def _drop_from_ceiling(self):
        """Loslassen: meist gleitet sie weiter (wie nach dem Klettern), sonst faellt sie."""
        side = self.current_walk_direction
        if self._start_flying(side):
            self.pet_vx, self.pet_vy = side * FLY_SPEED_X, 0   # kein Abstoss -- sie laesst sich nur fallen
            return
        self.pet_vx, self.pet_vy = side * 1.5, 0
        self.current_state = STATE_FALLING
        fall = self.logic.get_animation_for_action("fall_loop")
        self._set_animation(fall if fall in self.animations_data else WALL_SOURCE_KEY)

    def _start_flying(self, direction, force=False):
        """Abheben und gleiten (nur 3D mit Animation "fly"; nach dem Klettern nur in FLY_CHANCE der Faelle,
        force=True beim Wurf)."""
        if self.finja3d is None or not self.finja3d.has_animation(FLY_ANIMATION):
            return False
        if not force and random.random() >= FLY_CHANCE:
            return False
        self.current_walk_direction = direction
        self.pet_vx, self.pet_vy = direction * FLY_PUSH_X, -FLY_PUSH_UP
        self.current_state = STATE_FLYING
        self.finja3d.play(FLY_ANIMATION)
        fall = self.logic.get_animation_for_action("fall_loop", direction)
        self._set_animation(fall if fall in self.animations_data else WALL_SOURCE_KEY)
        return True

    def _land_flying(self, vx):
        """Aufsetzen aus dem Gleitflug: Phase C (Abrollen) spielen, solange rutscht sie aus."""
        seconds = self.finja3d.finish(FLY_ANIMATION) if self.finja3d is not None else 0.0
        if seconds <= 0:
            self.current_state = STATE_IDLE_SAFE_LOOP
            self._set_animation(self.logic.get_safe_loop())
            self.brain_timer.start(random.randint(MIN_IDLE_TIME_FIRST_DECISION, MAX_IDLE_TIME_FIRST_DECISION))
            return
        self.current_state = STATE_LANDING
        self.pet_vx = vx * LAND_SLIDE_SHARE
        self._landing_until = time.monotonic() + seconds

    def _check_landing_done(self):
        if self._landing_until is None:
            return
        if self.current_state != STATE_LANDING:
            self._landing_until = None        # z. B. hochgehoben
        elif time.monotonic() >= self._landing_until:
            self._landing_until = None
            self.pet_vx = 0
            self.current_state = STATE_IDLE_SAFE_LOOP
            self._set_animation(self.logic.get_safe_loop())
            self.brain_timer.start(random.randint(MIN_IDLE_TIME_FIRST_DECISION, MAX_IDLE_TIME_FIRST_DECISION))

    def update_game_state(self):
        """Ein Bild (Timer oder VSync-Takt): die Spiel-Logik in festen Schritten von SIM_DT nachholen, dann
        einmal zeichnen. So laufen Physik, Laufen und 2D-Bilder bei 30, 60 oder 144 FPS gleich schnell."""
        now = time.perf_counter()
        frame_s = SIM_DT if self._frame_last is None else now - self._frame_last
        self._frame_last = now
        self._tick_ms.append(int(round(frame_s * 1000)))
        # --- FPS-Messung (gleitendes 0.5s-Fenster) ---
        self._fps_frames += 1
        elapsed = self._fps_clock.elapsed()
        if elapsed >= 500:
            self._fps_value = self._fps_frames * 1000.0 / elapsed
            self._fps_frames = 0
            self._fps_clock.restart()

        self._sim_acc = min(self._sim_acc + frame_s, SIM_DT * SIM_CATCH_UP)
        self._in_sim_step = True
        try:
            while self._sim_acc >= SIM_DT:
                self._sim_prev = (self.pet_x, self.pet_y)
                self._simulation_step()
                self._sim_acc -= SIM_DT
        finally:
            self._in_sim_step = False
        self._render_frame()

    def _render_frame(self):
        """Zeichnen mit der Position zwischen den letzten beiden Logik-Schritten (weich bei mehr FPS als 30).
        Beim Halten mit der Maus und bei Spruengen (Bildschirm gewechselt, Teleport) ohne Interpolation."""
        real = (self.pet_x, self.pet_y)
        shown = real
        prev = self._sim_prev
        if prev is not None and self.current_state != STATE_RAISED:
            dx, dy = real[0] - prev[0], real[1] - prev[1]
            if abs(dx) + abs(dy) < max(self.pet_width, self.pet_height) / 2:
                share = min(1.0, self._sim_acc / SIM_DT)
                shown = (prev[0] + dx * share, prev[1] + dy * share)
        self.pet_x, self.pet_y = shown
        try:
            self._update_pet_display()
        finally:
            # Hat das Zeichnen selbst verschoben (Groessen-Uebergang haelt die Fuesse am Boden): mitnehmen.
            self.pet_x = real[0] + self.pet_x - shown[0]
            self.pet_y = real[1] + self.pet_y - shown[1]
        if self.show_debug:
            self._update_debug_hud()

    def _simulation_step(self):
        """Ein fester Schritt Spiel-Logik (SIM_DT). Zeichnen passiert danach einmal in _render_frame."""
        generated = self.dynamic_animations.take_finished()
        if generated is not None:
            self.animations_data[WALL_CLIMB_KEY] = generated
        self._handle_physics()
        self._check_landing_done()
        if self.current_state == STATE_WALKING and self.current_walk_phase == "B":
            if self.is_walking_to_climb:
                self._advance_wall_approach()
            else:
                self._advance_walk_position()
        if self._intro is not None:
            self._advance_intro()
            if self.current_state == STATE_BALL_INTRO:
                self._update_pet_display()
                if self.show_debug:
                    self._update_debug_hud()
                return
        self._sync_work_scene()
        self._maybe_say_gesture()
        if self._scene is not None and self.current_state == self._scene["state"]:
            self._advance_scene()
            self._update_pet_display()
            if self.show_debug:
                self._update_debug_hud()
            return
        if self.current_state in (STATE_CLIMBING_WALL, STATE_CLIMBING_CEILING, STATE_PEEKING):
            if self.current_state == STATE_CLIMBING_WALL:
                self._advance_wall_climb()
            elif self.current_state == STATE_PEEKING:
                self._advance_peek()
            else:
                self._advance_ceiling()
            self._update_pet_display()
            if self.show_debug:
                self._update_debug_hud()
            return
        if self.current_anim_data is None:
             if self.show_debug: self._update_debug_hud()
             self._update_pet_display()
             return
        anim = self.current_anim_data
        walking = self.current_state == STATE_WALKING
        self.animation_counter += WALK_ANIMATION_FPS if walking else 1
        
        # --- ANIMATIONSGESCHWINDIGKEIT ---
        # Wir prüfen hier, ob wir den Schlaf-Modus haben, und verlangsamen die Animation
        current_speed = FPS if walking else self.current_animation_speed
        if self.current_state in [STATE_SLEEP_START, STATE_SLEEP_LOOP, STATE_SLEEP_END]:
            current_speed = 30 # Höherer Wert = Langsamer! (Standard ist 5)
            
        if self.animation_counter >= current_speed:
            self.animation_counter -= current_speed
            finished = (self.animation_index >= anim["frames"] - 1)

            # --- WALKING LOGIC MIT PHASEN (A -> B -> C) ---
            if self.current_state == STATE_WALKING:
                
                # PHASE A: START (Anlaufen)
                if self.current_walk_phase == "A":
                    if finished:
                        # Wechsel zu Phase B (Loop)
                        # Wir kennen den Key nicht direkt, also bauen wir ihn aus dem A-Key
                        # Move.Walk.Left.A_Nomal -> Move.Walk.Left.B_Nomal
                        if self.current_anim_key: # Sicherheitcheck
                            loop_key = self.current_anim_key.replace(".A_", ".B_")
                            if loop_key in self.animations_data:
                                self.current_walk_phase = "B"
                                self._set_animation(loop_key)
                            else:
                                # Notfall: Direkt Idle
                                self.current_state = STATE_IDLE_SAFE_LOOP
                                self._set_animation(self.logic.get_safe_loop())
                                self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION, MAX_IDLE_TIME_BEFORE_DECISION))
                        else:
                             # Falls Key None ist (sollte nicht passieren), abbrechen
                             self.current_state = STATE_IDLE_SAFE_LOOP
                             self._set_animation(self.logic.get_safe_loop())
                    else:
                        self.animation_index += 1
                
                # PHASE B: LOOP (Laufen)
                elif self.current_walk_phase == "B":
                    if finished: self.animation_index = 0 # Loop
                    else: self.animation_index += 1

                # PHASE C: ENDE (Abbremsen)
                elif self.current_walk_phase == "C":
                    if finished:
                        self.current_state = STATE_IDLE_SAFE_LOOP
                        self._set_animation(self.logic.get_safe_loop())
                        self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION, MAX_IDLE_TIME_BEFORE_DECISION))
                    else:
                        self.animation_index += 1

            # --- SLEEP START (A) ---
            elif self.current_state == STATE_SLEEP_START:
                if finished:
                    self.current_state = STATE_SLEEP_LOOP
                    # Key für Loop holen
                    loop_key = f"State.Sleep.{self.logic.mood}.B"
                    self._set_animation(loop_key)
                    # Check in 10s ob sie aufwachen soll
                    self.brain_timer.start(10000)
                else:
                    self.animation_index += 1

            # --- SLEEP LOOP (B) ---
            elif self.current_state == STATE_SLEEP_LOOP:
                if finished: self.animation_index = 0 # Endlosschleife
                else: self.animation_index += 1

            # --- SLEEP END (C) ---
            elif self.current_state == STATE_SLEEP_END:
                if finished and self.finja3d is not None and self.finja3d.action == SLEEP_ANIMATION:
                    self.animation_index = 0      # 3D steht noch auf (Phase C)
                elif finished:
                    self.current_state = STATE_IDLE_SAFE_LOOP
                    self._set_animation(self.logic.get_safe_loop())
                    self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION, MAX_IDLE_TIME_BEFORE_DECISION))
                else:
                    self.animation_index += 1

            # --- ANDERE STATES ---
            elif self.current_state == STATE_IDLE_SAFE_LOOP:
                if finished: self.animation_index = 0
                else: self.animation_index += 1
            
            # --- ACTION LOGIK (Gähnen, etc.) ---
            elif self.current_state in [STATE_ACTION_START, STATE_ACTION_LOOP, STATE_ACTION_END]:
                 if finished:
                     if self.current_state == STATE_ACTION_START:
                         base = self.current_action_base
                         key = self.logic.get_action_animation(base, "B")
                         if key:
                             self.current_state = STATE_ACTION_LOOP
                             self._set_animation(key)
                             self.action_timer.start(random.randint(MIN_ACTION_LOOP_DURATION, MAX_ACTION_LOOP_DURATION))
                         else: self.stop_action_loop()
                     elif self.current_state == STATE_ACTION_LOOP:
                         self.animation_index = 0
                     elif self.current_state == STATE_ACTION_END:
                         self.current_state = STATE_IDLE_SAFE_LOOP
                         self._set_animation(self.logic.get_safe_loop())
                         self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION, MAX_IDLE_TIME_BEFORE_DECISION))
                 else:
                     self.animation_index += 1

            # --- RESTLICHE STATES (Climb, Fall etc.) ---
            elif self.current_state in [STATE_CLIMBING_CEILING, STATE_JUMPING, STATE_LANDING, STATE_START_ANIM, STATE_SHUTDOWN_ANIM, STATE_IDLE_ONE_SHOT]:
                 if finished and self._landing_until is not None:
                     self.animation_index = 0      # 3D-Landerolle: ihr Ende bestimmt _check_landing_done
                 elif finished:
                     # (Vereinfachte Logik für Oneshot-Enden -> Idle)
                     self.current_state = STATE_IDLE_SAFE_LOOP
                     self._set_animation(self.logic.get_safe_loop())
                     self.brain_timer.start(random.randint(MIN_IDLE_TIME_BEFORE_DECISION, MAX_IDLE_TIME_BEFORE_DECISION))
                 else:
                     self.animation_index += 1
            elif self.current_state == STATE_FALLING:
                 self.animation_index = 0 if finished or self.current_anim_key == WALL_SOURCE_KEY else self.animation_index + 1

        if self.show_debug:
            self._update_debug_hud()
        self._update_pet_display()

    def _sync_line(self):
        if self._vsync is None:
            return "Sync:   Timer (2D oder VSync aus)"
        line = self._vsync.describe()
        return line + "  (VBlanks fehlen -> Ersatz-Timer)" if self.animation_timer.isActive() else line

    def _pacing_line(self):
        """Bild-Abstand (Soll 1000/Bildrate ms) und 3D-Bildzeit der letzten Bilder; grosse max-Werte = Ruckler."""
        if not self._tick_ms:
            return "Takt:   -"
        ticks = list(self._tick_ms)
        line = f"Takt:   {sum(ticks) / len(ticks):4.1f} ms  max {max(ticks):3d}  >50ms: {sum(t > 50 for t in ticks)}"
        if self._render_ms:
            line += f"  | 3D {sum(self._render_ms) / len(self._render_ms):4.1f} ms max {max(self._render_ms):4.1f}"
        return line

    def _update_debug_hud(self):
        if self._in_sim_step:
            return
        anim = self.current_anim_data
        frames = anim.get("frames", "?") if anim else "?"
        target = self.current_walk_target_x
        lines = [
            f"FPS:    {self._fps_value:4.1f} / {self._target_fps():.0f}  (Logik {FPS}/s)",
            self._pacing_line(),
            self._sync_line(),
            f"State:  {self.current_state}",
            f"Anim:   {self.current_anim_key}",
            f"Frame:  {self.animation_index}/{frames}",
            f"Mood:   {self.mood}",
            f"Pos:    x={int(self.pet_x)} y={int(self.pet_y)}  mid_x={int(self.pet_x_mid)}",
            f"Vel:    vx={self.pet_vx:.1f} vy={self.pet_vy:.1f}  ground={self.is_on_ground}",
            f"Walk:   phase={self.current_walk_phase} dir={self.current_walk_direction} target={target}",
            f"Size:   {self.pet_width}x{self.pet_height}  scale={self.current_scale_factor}",
            f"Sleep:  is_sleep_time={self.logic.is_sleep_time()}",
        ]
        # --- STATS ---
        st = self.stats
        lines += [
            "",
            "--- STATS ---------------",
            f"Mode:   {st.cal_mode()}",
            f"Level:  {st.level}   EXP {int(st.exp_progress()*100):3d}%  (next in {st.exp_to_next():.0f})",
            f"Money:  {st.money:.0f}",
            f"Food {st.food:5.1f}  Drink {st.drink:5.1f}  Str {st.strength:5.1f}",
            f"Mood {st.feeling:5.1f}  Health {st.health:5.1f}",
        ]
        if st.now_work is not None:
            lines.append(
                f"Work:   {st.now_work['name']} {int(st.work_progress()*100)}% "
                f"({st.work_elapsed_minutes():.1f}/{st.now_work['time']}min, +{st.work_getcount:.0f})"
            )
        if time.monotonic() < self._say_until:
            lines.append(f">> {self._say_text}")
        self.debug_label.setText("\n".join(lines))
        self.debug_label.adjustSize()
        self.debug_label.raise_()

def validate_manifest(manifest):
    """Prüft jedes Manifest-Entry auf Pflichtfelder und ob das Spritesheet auf
    der Disk existiert. Gibt eine Liste mit lesbaren Problembeschreibungen zurück."""
    problems = []
    required = ("frames", "frame_width", "frame_height", "spritesheet_path")
    if not isinstance(manifest, dict):
        return ["Manifest ist kein JSON-Objekt (dict)."]
    for key, data in manifest.items():
        if not isinstance(data, dict):
            problems.append(f"{key}: Eintrag ist kein Objekt.")
            continue
        for field in required:
            if field not in data:
                problems.append(f"{key}: Pflichtfeld '{field}' fehlt.")
        path = data.get("spritesheet_path")
        if path and not os.path.exists(path):
            problems.append(f"{key}: Spritesheet nicht auf Disk -> {path}")
    return problems


def _startup_failed(error):
    """Start geht nicht: melden und als Fenster zeigen (unter pythonw gibt es keine Konsole), dann beenden."""
    report_error(error)
    for widget in QApplication.topLevelWidgets():
        if isinstance(widget, LoadingScreen):
            widget.close()      # bleibt sonst ueber der Meldung
    title = tr("startup.failed_title") if ui_text.has("startup.failed_title") else "Finja startet nicht"
    code = tr("startup.error_code", code=error.code) if ui_text.has("startup.error_code") else f"Fehlercode: {error.code}"
    QMessageBox.critical(None, title, f"{error}\n\n{code}")
    sys.exit(1)


def _setup_data_dir_and_log():
    """Fertige exe: Datenordner in AppData anlegen und ins Log dort schreiben (es gibt keine Konsole)."""
    try:
        app_paths.ensure_data_dir()
    except OSError as cause:
        _startup_failed(ApplicationStartupError("Der Datenordner konnte nicht angelegt werden.",
                                                module="startup.data", cause=cause))
    if not app_paths.FROZEN:
        return
    from logging.handlers import RotatingFileHandler
    handler = RotatingFileHandler(app_paths.data_path("vpet.log"), maxBytes=1_000_000, backupCount=2,
                                  encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])


if __name__ == "__main__" and "--selftest" in sys.argv:
    import selftest
    sys.exit(selftest.run(sys.argv, MANIFEST_DATEI, validate_manifest))

if __name__ == "__main__":
    app = QApplication(sys.argv)
    _icon_path = os.path.join(app_info.APP_DIR, "assets", "finja_vpet.ico")
    if os.path.isfile(_icon_path):           # Fenster und Dialoge mit Finja-Icon statt Python-Standard
        app.setWindowIcon(QIcon(_icon_path))
    _setup_data_dir_and_log()
    # Einstellungen und Mods zuerst: daraus kommen die Texte (auch die des Ladebildschirms).
    settings = PetSettings.load()
    mods = mod_loader.load_mods(disabled=settings.get("mods_disabled"))
    ui_text.install(mods, settings.get("ui_language"))
    ui_text.set_pet_name(settings.get("name"))
    splash = LoadingScreen()
    splash.show_centered()
    splash.step("loading.mods")
    if not os.path.exists(MANIFEST_DATEI):
        _startup_failed(ApplicationStartupError(
            "Der Animations-Cache fehlt (cache/cache_manifest.json). build_cache.py erzeugt ihn.",
            module="startup.manifest", manifest_file=MANIFEST_DATEI))
    try:
        with open(MANIFEST_DATEI, 'r', encoding='utf-8') as f: manifest = json.load(f)
    except (OSError, ValueError) as e:
        _startup_failed(ApplicationStartupError(
            "Der Animations-Cache (cache/cache_manifest.json) ist nicht lesbar.",
            module="startup.manifest",
            cause=e,
            manifest_file=MANIFEST_DATEI,
        ))

    problems = validate_manifest(manifest)
    logger.info("%s Animationen geladen, %s Probleme.", len(manifest), len(problems))
    for problem in problems:
        report_error(AnimationLoadError(problem, module="startup.manifest"), level=logging.WARNING)

    app_info.build_hash()                # einmal rechnen, solange der Ladebildschirm steht
    analytics.apply(settings.get("analytics_opt_in"))
    app.aboutToQuit.connect(analytics.stop)
    # Sprach-Server nie liegen lassen, auch wenn das Fenster nicht ueber closeEvent zugeht (doppelt ist harmlos).
    app.aboutToQuit.connect(tts_client.shutdown)
    app.aboutToQuit.connect(stt_client.shutdown)
    try:
        window = VPetWindow(manifest, settings, mods, progress=splash.step)
    except Exception as e:  # letzte Schranke beim Start: jeder Fehler soll als Fenster sichtbar werden
        _startup_failed(ApplicationStartupError(
            f"Das Fenster konnte nicht erstellt werden ({type(e).__name__}: {e}).",
            module="startup.window",
            cause=e,
        ))
    splash.close()
    window.show()
    sys.exit(app.exec())
