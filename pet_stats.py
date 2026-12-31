"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  pet_stats
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Stat-Engine für Finja -- 1:1 nachgebaut aus dem Original-VPet.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Stat-Engine für Finja  --  1:1 nachgebaut aus dem Original-VPet.

Vorbild (VPet-Simulator von LorisYounger; das Original steht unter Apache-2.0,
dieser Python-Code unter MIT wie das ganze Projekt, Nennung in NOTICE.md):
  - VPet-Simulator.Core/Handle/GameSave.cs   (Werte, Level, Verkettung)
  - VPet-Simulator.Core/Display/MainLogic.cs  (FunctionSpend = Tick-Logik)
  - VPet-Simulator.Core/Graph/GraphHelper.cs  (Work-Klasse)
  - mod/0000_core/pet/vup.lps                 (echte Job-Definitionen)

WICHTIG: Nur Logik/Zahlen sind übernommen -- KEINE Assets, kein Maskottchen.
Diese Datei macht reine Logik (kein Qt), läuft headless und ist testbar.

Original-Tick: alle 15 Sekunden ein Aufruf FunctionSpend(0.05).
=> TIME_PASS = 0.05, TICK_SECONDS = 15  (4 Ticks pro Minute)

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import json
import logging
import os
import math
import random
from sys import float_info
import time

from app_paths import data_path
from exceptions import SaveLoadError, SaveWriteError, report_error
from json_store import write_json

SAVE_FILE = data_path("finja_save.json")
logger = logging.getLogger(__name__)

# ============================================================
# ORIGINAL-KONSTANTEN  (aus GameSave.cs / MainLogic.cs)
# ============================================================

TICK_SECONDS = 15      # EventTimer = new Timer(15000) -- Realtakt (zum Testen senken)
TIME_PASS = 0.05       # FunctionSpend(0.05) -- Stat-Magnitude pro Tick
MINUTES_PER_TICK = 0.25  # ein Tick = 15 Spiel-Sekunden = 0.25 min (für Arbeitsdauer)

# Kopf tätscheln (MainDisplay.cs): kostet Ausdauer, hebt Laune
TOUCH_MIN_STRENGTH = 10.0
TOUCH_STRENGTH_COST = 2.0
TOUCH_FEELING_GAIN = 1.0

STRENGTH_MAX = 100.0
FEELING_MAX = 100.0
HEALTH_MAX = 100.0

# Startwerte bei neuem Spiel (GameSave(name)-Konstruktor)
START_MONEY = 1000.0
START_EXP = 0.0
START_STRENGTH = 100.0
START_FOOD = 100.0
START_DRINK = 100.0
START_FEELING = 60.0   # Mood startet bei 60, nicht 100!
START_HEALTH = 100.0
START_LIKABILITY = 0.0

# Schwellen (sm = StrengthMax-Anteile, in MainLogic genutzt)
SM25 = STRENGTH_MAX * 0.25
SM50 = STRENGTH_MAX * 0.50
SM60 = STRENGTH_MAX * 0.60
SM75 = STRENGTH_MAX * 0.75

# --- Schlaf (unsere Variante, nicht VPet) ---
# Im Schlaf: Ausdauer erholt sich kräftig, Bedürfnisse sinken nur langsam,
# Mood bleibt stabil, XP pausiert.
SLEEP_STRENGTH_REGEN = 2.0   # Ausdauer-Erholung pro Tick (x time_pass)
SLEEP_NEED_DECAY = 0.3       # Food/Drink-Abbau im Schlaf relativ zu wach (0..1)

# --- Level-Up-Belohnung (unsere Ergänzung; OG-VPet gibt KEIN Geld) ---
LEVELUP_MONEY_PER_LEVEL = 25.0   # Geld = erreichtes Level * dieser Faktor


# ============================================================
# ARBEIT / LERNEN / SPIELEN und ESSEN -- kommen aus den Mods (mods/0000_core/works.json,
# shop/foods.json; Werte aus vup.lps bzw. Food.cs). use_content() fuellt die Listen beim Start.
# Work-Type: "Work" -> Geld | "Study"/"Play" -> Exp | Play stellt Mood wieder her
# Work-Felder: money_base, food, drink, feeling, time(min), bonus, level_limit
# Food-Typen: Meal/Snack/Drink/Gift/Drug/Functional/Food
# Food-Werte: price, exp, strength, food(=Saettigung), drink, feeling, health, likability
# ============================================================
WORKS = []

FOODS = []


def use_content(foods, works):
    """Shop-Artikel und Jobs aus den Mods uebernehmen (in place: from pet_stats import FOODS bleibt gueltig)."""
    FOODS[:] = foods
    WORKS[:] = works

# Preference (Frische): Gift erholt sich langsamer (0.01), Rest 0.02
PREF_DECAY_GIFT = 0.01
PREF_DECAY_NORMAL = 0.02
PREF_FLOOR = 0.5

# Pet-Modi wie im Original (CalMode) -- entsprechen deinen mood-Strings
MODE_HAPPY = "Happy"
MODE_NORMAL = "Nomal"          # Original-Schreibweise beibehalten (Asset-Ordner!)
MODE_POOR = "PoorCondition"
MODE_ILL = "Ill"


def _clamp(value, lo, hi):
    return max(lo, min(hi, value))


def _is_finite_number(value):
    return type(value) in (float, int) and abs(value) <= float_info.max


class PetStats:
    """Haelt alle Werte von Finja -- exakt nach Original-VPet-Logik."""

    # In finja_save.json gespeicherte Felder (Level wird aus Exp berechnet)
    _PERSISTED = (
        "money", "exp", "_strength", "_food", "_drink", "_feeling",
        "_health", "_likability", "store_strength", "store_food", "store_drink",
        "food_cooldowns",
    )

    def __init__(self):
        # Backing-Felder direkt setzen (Startwerte sind positiv -> keine Kopplung)
        self.money = START_MONEY
        self.exp = START_EXP
        self._strength = START_STRENGTH
        self._food = START_FOOD
        self._drink = START_DRINK
        self._feeling = START_FEELING
        self._health = START_HEALTH
        self._likability = START_LIKABILITY
        # "Store": beim Essen wird die Haelfte hier geparkt und langsam freigegeben
        self.store_strength = 0.0
        self.store_food = 0.0
        self.store_drink = 0.0
        # Arbeits-Session (transient, wird nicht gespeichert)
        self.now_work = None
        self.work_ticks = 0
        self.work_getcount = 0.0
        # Food-Frische: {food_name: epoch_zeit_bis_wieder_100%}
        self.food_cooldowns = {}
        # Level-Up-Erkennung (für Belohnung + Sprechblase)
        self._last_seen_level = self.level

    # --------------------------------------------------------
    # LEVEL / EXP  (GameSave.cs:32-37) -- die Wurzel von allem
    # --------------------------------------------------------
    @property
    def level(self):
        if self.exp < 0:
            return 1
        return int(math.sqrt(self.exp) / 10) + 1

    def level_up_need(self):
        """Kumulative Gesamt-EXP, die für das nächste Level noetig ist."""
        return float((self.level * 10) ** 2)

    def exp_to_next(self):
        return max(0.0, self.level_up_need() - self.exp)

    def exp_progress(self):
        """0.0 .. 1.0 -- Fortschritt INNERHALB des aktuellen Levels (für HUD)."""
        lo = float(((self.level - 1) * 10) ** 2)
        hi = float((self.level * 10) ** 2)
        return _clamp((self.exp - lo) / (hi - lo), 0.0, 1.0) if hi > lo else 1.0

    @property
    def likability_max(self):
        return 90.0 + self.level * 10.0  # GameSave.cs:252

    def poll_levelup(self):
        """Erkennt seit dem letzten Aufruf neu erreichte Level, schreibt die
        Geld-Belohnung gut und gibt eine Liste [(level, belohnung), ...] zurück.
        Idempotent -- darf mehrfach aufgerufen werden (z.B. nach Tick UND Essen)."""
        results = []
        while self._last_seen_level < self.level:
            self._last_seen_level += 1
            reward = self._last_seen_level * LEVELUP_MONEY_PER_LEVEL
            self.money += reward
            results.append((self._last_seen_level, reward))
        if self._last_seen_level > self.level:   # Sicherheits-Resync (sollte nie)
            self._last_seen_level = self.level
        return results

    # --------------------------------------------------------
    # GEKOPPELTE WERTE  (Setter mit versteckter Health-Strafe)
    # --------------------------------------------------------
    @property
    def strength(self):
        return self._strength

    @strength.setter
    def strength(self, v):
        self._strength = _clamp(v, 0.0, STRENGTH_MAX)

    @property
    def food(self):
        return self._food

    @food.setter
    def food(self, v):
        v = min(100.0, v)
        if v <= 0:
            self.health += v        # negativer Rest schadet Health
            self._food = 0.0
        else:
            self._food = v

    @property
    def drink(self):
        return self._drink

    @drink.setter
    def drink(self, v):
        v = min(100.0, v)
        if v <= 0:
            self.health += v
            self._drink = 0.0
        else:
            self._drink = v

    @property
    def feeling(self):
        return self._feeling

    @feeling.setter
    def feeling(self, v):
        v = min(100.0, v)
        if v <= 0:
            self.health += v / 2.0       # halber Schaden auf Health
            self.likability += v / 2.0   # halber auf Likability
            self._feeling = 0.0
        else:
            self._feeling = v

    @property
    def health(self):
        return self._health

    @health.setter
    def health(self, v):
        self._health = _clamp(v, 0.0, HEALTH_MAX)

    @property
    def likability(self):
        return self._likability

    @likability.setter
    def likability(self, v):
        v = max(0.0, v)
        mx = self.likability_max
        if v > mx:
            self._likability = mx
            self.health += v - mx        # Ueberlauf heilt Health
        else:
            self._likability = v

    # --------------------------------------------------------
    # FREISCHALTUNGEN / ABFRAGEN
    # --------------------------------------------------------
    def available_works(self, work_type=None):
        out = []
        for w in WORKS:
            if self.level < w["level_limit"]:
                continue
            if work_type and w["type"] != work_type:
                continue
            out.append(w)
        return out

    def is_hungry(self):    return self.food <= SM25
    def is_thirsty(self):   return self.drink <= SM25
    def is_exhausted(self): return self.strength <= SM25

    # --------------------------------------------------------
    # MODUS  (GameSave.cs CalMode) -> "Happy"/"Nomal"/"PoorCondition"/"Ill"
    # --------------------------------------------------------
    def cal_mode(self):
        realhel = 60 - (12 if self.feeling >= 80 else 0) \
                     - (12 if self.likability >= 80 else (6 if self.likability >= 40 else 0))
        if self.health <= realhel:
            return MODE_ILL if self.health <= realhel / 2 else MODE_POOR
        realfel = 0.90 - (0.20 if self.likability >= 80 else (0.10 if self.likability >= 40 else 0))
        felps = self.feeling / FEELING_MAX
        if felps >= realfel:
            return MODE_HAPPY
        elif felps <= realfel / 2:
            return MODE_POOR
        return MODE_NORMAL

    # --------------------------------------------------------
    # ESSEN  (GameSave.cs EatFood) -- halb sofort, halb in den Store
    # food = dict mit exp/strength/food/drink/feeling/health/likability
    # --------------------------------------------------------
    def eat(self, food, preference=1.0):
        """preference (0.5..1.0) skaliert die gesamte Wirkung (Frische)."""
        p = preference
        self.exp += food.get("exp", 0.0) * p
        half = food.get("strength", 0.0) * p / 2.0
        self.strength += half; self.store_strength += half
        half = food.get("food", 0.0) * p / 2.0
        self.food += half; self.store_food += half
        half = food.get("drink", 0.0) * p / 2.0
        self.drink += half; self.store_drink += half
        self.feeling += food.get("feeling", 0.0) * p
        self.health += food.get("health", 0.0) * p
        self.likability += food.get("likability", 0.0) * p

    # --------------------------------------------------------
    # PREFERENCE / FRISCHE  (MainWindow.TakeItem)
    # --------------------------------------------------------
    def food_preference(self, food, now=None):
        """Aktuelle Effektivitaet 0.5..1.0. 100% wenn nicht kuerzlich gegessen."""
        if now is None:
            now = time.time()
        name = food["name"] if isinstance(food, dict) else food
        recover_at = self.food_cooldowns.get(name, 0.0)
        if recover_at <= now:
            return 1.0
        hours = (recover_at - now) / 3600.0
        decay = PREF_DECAY_GIFT if (isinstance(food, dict) and food.get("type") == "Gift") else PREF_DECAY_NORMAL
        return max(PREF_FLOOR, 1.0 - hours * hours * decay)

    def eat_food(self, food, now=None):
        """Isst ein Food mit aktueller Preference und setzt die neue Abklingzeit.
        Gibt die genutzte Preference (0.5..1.0) zurück."""
        if now is None:
            now = time.time()
        pref = self.food_preference(food, now)
        self.eat(food, preference=pref)
        # neue Abklingzeit: Rest + Zuschlag (leckeres Essen -> kuerzer)
        recover_at = self.food_cooldowns.get(food["name"], now)
        remaining_h = max(0.0, (recover_at - now) / 3600.0)
        add_h = max(0.5, min(4.0, 2.0 - (food.get("likability", 0.0)
                                         + food.get("feeling", 0.0) / 2.0) / 5.0))
        self.food_cooldowns[food["name"]] = now + (remaining_h + add_h) * 3600.0
        return pref

    def buy_food(self, food, now=None):
        """Kauft+isst ein Food. Gibt info-dict zurück, oder None wenn zu teuer."""
        if self.money < food["price"]:
            return None
        self.money -= food["price"]
        pref = self.eat_food(food, now)
        return {"name": food["name"], "preference": pref, "price": food["price"]}

    @staticmethod
    def food_real_price(food):
        """Empfohlener Preis (Food.cs RealPrice) -- für Balancing/Shop."""
        return ((food.get("exp", 0) / 3 + food.get("strength", 0) / 5
                 + food.get("drink", 0) / 3 + food.get("food", 0) / 2
                 + food.get("feeling", 0) / 6) / 3
                + food.get("health", 0) + food.get("likability", 0) * 10)

    def _store_take(self):
        """GameSave.cs StoreTake: pro Tick 1/10 des Stores freigeben."""
        t = 10.0
        for attr, apply in (("store_strength", "strength"),
                            ("store_food", "food"),
                            ("store_drink", "drink")):
            store = getattr(self, attr)
            s = store / t
            store -= s
            if abs(store) < 1:
                setattr(self, attr, 0.0)
            else:
                setattr(self, attr, store)
                setattr(self, apply, getattr(self, apply) + s)

    # --------------------------------------------------------
    # TICK  (MainLogic.cs FunctionSpend) -- Herzstueck
    #   state: "idle" | "sleep" | "work"
    #   work:  Job-dict (nur bei state=="work")
    #   idle_minutes: Minuten seit letzter Interaktion (für Mood-Drift)
    # Rueckgabe: aktueller Modus (cal_mode), praktisch für den Aufrufer
    # --------------------------------------------------------
    def spend(self, time_pass=TIME_PASS, state="idle", work=None, idle_minutes=0.0):
        self._store_take()

        # freedrop: Mood sinkt mit der Zeit ohne Interaktion (gedeckelt)
        if idle_minutes < 1:
            freedrop = 0.0
        else:
            freedrop = min(math.sqrt(idle_minutes) * time_pass / 4.0, FEELING_MAX / 800.0)

        if state == "sleep":
            # Schlaf läuft komplett separat: erholt, kein passiver EXP-Gewinn,
            # kein Mood-Drift -> früher Ausstieg vor dem gemeinsamen Teil.
            self._spend_sleep(time_pass)
            return self.cal_mode()
        elif state == "work" and work is not None:
            self.work_ticks += 1
            self.work_getcount += self._spend_work(time_pass, work, freedrop)
        else:
            self._spend_idle(time_pass, freedrop)

        # --- Gemeinsamer Teil (läuft wach, MainLogic.cs:388+) ---
        self.exp += time_pass                    # passiver EXP-Gewinn
        if self.feeling >= FEELING_MAX * 0.75:
            if self.feeling >= FEELING_MAX * 0.90:
                self.likability += time_pass
            self.exp += time_pass * 2
            self.health += time_pass
        elif self.feeling <= 25:
            self.likability -= time_pass
            self.exp -= time_pass
        # (die Rnd.Next(0,1)-Health-Zeilen im Original sind effektiv 0 -> weggelassen)

        return self.cal_mode()

    def _spend_sleep(self, tp):
        # Schlafen: Ausdauer erholt sich kräftig, Food/Drink sinken nur langsam,
        # Mood bleibt stabil, XP pausiert (siehe spend() -> früher Ausstieg).
        self.strength += tp * SLEEP_STRENGTH_REGEN
        self.food -= tp * SLEEP_NEED_DECAY
        self.drink -= tp * SLEEP_NEED_DECAY
        # leichte Heilung im Schlaf, solange nicht am Verhungern
        if self.food > SM25 and self.drink > SM25:
            self.health += tp

    def _spend_idle(self, tp, freedrop):
        addhealth = -2
        if self.food >= SM50:
            self.food -= tp
            self.strength += tp
            if self.food >= SM75:
                addhealth += random.randint(1, 2)
        elif self.food <= SM25:
            self.health -= random.random() * tp
            addhealth -= 2
        if self.drink >= SM50:
            self.drink -= tp
            self.strength += tp
            if self.drink >= SM75:
                addhealth += random.randint(1, 2)
        elif self.drink <= SM25:
            self.health -= random.random() * tp
            addhealth -= 2
        if addhealth > 0:
            self.health += addhealth * tp
        self.food -= tp
        self.drink -= tp
        self.feeling -= freedrop

    def _spend_work(self, tp, work, freedrop):
        needfood = tp * work["food"]
        needdrink = tp * work["drink"]
        efficiency = 0.0
        addhealth = -2

        nsfood = needfood * 0.3
        nsdrink = needdrink * 0.3
        if self.strength > SM25 + nsfood + nsdrink:
            self.strength -= nsfood + nsdrink
            efficiency += 0.1
            needfood -= nsfood
            needdrink -= nsdrink

        if self.food <= SM25:
            self.food -= needfood / 2.0
            efficiency += 0.2
            if self.strength >= needfood:
                self.strength -= needfood
                efficiency += 0.1
            addhealth -= 2
        else:
            self.food -= needfood
            efficiency += 0.4
            if self.food >= SM60:
                addhealth += random.randint(1, 2)
                efficiency += 0.1

        if self.drink <= SM25:
            self.drink -= needdrink / 2.0
            efficiency += 0.2
            if self.strength >= needdrink:
                self.strength -= needdrink
                efficiency += 0.1
            addhealth -= 2
        else:
            self.drink -= needdrink
            efficiency += 0.4
            if self.drink >= SM60:
                addhealth += random.randint(1, 2)
                efficiency += 0.1

        if addhealth > 0:
            self.health += addhealth * tp

        addmoney = max(0.0, tp * work["money_base"] * (2 * efficiency - 0.5))
        if work["type"] == "Work":
            self.money += addmoney
        else:
            self.exp += addmoney

        if work["type"] == "Play":
            self.feeling -= work["feeling"] * tp     # feeling negativ -> Mood steigt
        else:
            self.feeling -= freedrop * (0.5 + work["feeling"] / 2.0)

        return addmoney

    # --------------------------------------------------------
    # KOPF TÄTSCHELN  (MainDisplay.cs) -> Strength -2, Feeling +1
    # --------------------------------------------------------
    def touch(self):
        """Antippen/Streicheln. Gibt True zurück, wenn Mood erhoeht wurde."""
        if self.strength >= TOUCH_MIN_STRENGTH and self.feeling < FEELING_MAX:
            self.strength -= TOUCH_STRENGTH_COST
            self.feeling += TOUCH_FEELING_GAIN
            return True
        return False

    # --------------------------------------------------------
    # ARBEITS-SESSION  (MainLogic.StartWork / WorkTimer)
    # --------------------------------------------------------
    def can_work(self, work):
        """Prüfung wie StartWork: nicht krank, Level reicht.
        Rueckgabe: (erlaubt, grund) -- grund in {None, 'ill', 'level'}."""
        if self.cal_mode() == MODE_ILL:
            return False, "ill"
        if self.level < work["level_limit"]:
            return False, "level"
        return True, None

    def start_work(self, work):
        self.now_work = work
        self.work_ticks = 0
        self.work_getcount = 0.0

    def work_elapsed_minutes(self):
        return self.work_ticks * MINUTES_PER_TICK

    def work_is_complete(self):
        return self.now_work is not None and \
            self.work_elapsed_minutes() >= self.now_work["time"]

    def work_progress(self):
        """0.0 .. 1.0 -- Fortschritt der laufenden Session (für HUD/Balken)."""
        if not self.now_work or self.now_work["time"] <= 0:
            return 0.0
        return _clamp(self.work_elapsed_minutes() / self.now_work["time"], 0.0, 1.0)

    def finish_work(self, completed):
        """Beendet die Session. Bei completed=True kommt der FinishBonus obendrauf
        (das laufende Einkommen wurde bereits pro Tick gutgeschrieben).
        Gibt ein Info-dict zurück (name/type/gained/minutes/completed)."""
        work = self.now_work
        gained = self.work_getcount
        if completed and work:
            bonus = self.work_getcount * work["bonus"]
            if work["type"] == "Work":
                self.money += bonus
            else:
                self.exp += bonus
            gained += bonus
        info = {
            "name": work["name"] if work else "?",
            "type": work["type"] if work else "?",
            "gained": gained,
            "minutes": self.work_elapsed_minutes(),
            "completed": completed,
        }
        self.now_work = None
        self.work_ticks = 0
        self.work_getcount = 0.0
        return info

    # --------------------------------------------------------
    # SPIELER-AKTIONEN
    # --------------------------------------------------------
    def feed(self, amount):
        self.food += amount

    def give_drink(self, amount):
        self.drink += amount

    # --------------------------------------------------------
    # PERSISTENZ
    # --------------------------------------------------------
    def to_dict(self):
        return {f.lstrip("_"): getattr(self, f) for f in self._PERSISTED}

    def apply_dict(self, data):
        if not isinstance(data, dict):
            raise SaveLoadError("Spielstand enthält kein JSON-Objekt.", module="stats.save")
        restored = {}
        for f in self._PERSISTED:
            key = f.lstrip("_")
            if key not in data:
                continue
            value = data[key]
            if key == "food_cooldowns":
                valid = isinstance(value, dict) and all(
                    isinstance(name, str) and _is_finite_number(deadline)
                    for name, deadline in value.items()
                )
            else:
                valid = _is_finite_number(value)
            if not valid:
                raise SaveLoadError("Spielstand enthält einen ungültigen Wert.",
                                    module="stats.save", field=key)
            restored[f] = value
        # Direkt aufs Backing-Feld, erst nachdem alle gespeicherten Werte gültig sind.
        for field, value in restored.items():
            setattr(self, field, value)
        # Nach dem Laden Level-Marker resyncen (kein Belohnungs-Nachschlag)
        self._last_seen_level = self.level

    def save(self, path=SAVE_FILE):
        try:
            write_json(path, self.to_dict())
            return True
        except (OSError, TypeError, ValueError, OverflowError) as e:
            report_error(SaveWriteError(
                "Spielstand konnte nicht gespeichert werden.",
                module="stats.save",
                cause=e,
                save_file=path,
            ))
            return False

    @classmethod
    def load(cls, path=SAVE_FILE):
        stats = cls()
        if not os.path.exists(path):
            logger.debug("Kein Spielstand gefunden. Neues Spiel erstellt.")
            return stats
        try:
            with open(path, "r", encoding="utf-8") as fh:
                stats.apply_dict(json.load(fh))
            logger.debug("Spielstand geladen: Level %s, %.0f G.", stats.level, stats.money)
        except SaveLoadError as e:
            report_error(e)
            return cls()
        except (OSError, TypeError, ValueError, OverflowError) as e:
            report_error(SaveLoadError(
                "Spielstand ist defekt; ein neues Spiel wird verwendet.",
                module="stats.save",
                cause=e,
                save_file=path,
            ))
            return cls()
        return stats

    def __repr__(self):
        return (f"<PetStats Lvl{self.level} exp={self.exp:.0f}/{self.level_up_need():.0f} "
                f"money={self.money:.0f} str={self.strength:.0f} food={self.food:.0f} "
                f"drink={self.drink:.0f} mood={self.feeling:.0f} hp={self.health:.0f} "
                f"mode={self.cal_mode()}>")


# ------------------------------------------------------------
# Selbsttest:  python pet_stats.py
# ------------------------------------------------------------
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    random.seed(42)  # reproduzierbar
    import mod_loader
    _mods = mod_loader.load_mods()
    use_content(_mods.foods(), _mods.works())
    s = PetStats()
    logger.info("Neues Spiel: %s", s)
    assert s.level == 1 and s.money == 1000

    # Level-Kurve gegen Original prüfen
    logger.info("\nLevel-Schwellen (kumulativ)")
    for lv in (1, 2, 3, 5, 11):
        s.exp = float((lv * 10) ** 2) - 1  # 1 unter der Schwelle
        before = s.level
        s.exp += 1                          # Schwelle erreichen
        logger.info("  EP %5d → Level %d bis %d (Schwelle %d)", s.exp, before, s.level, (lv * 10) ** 2)

    # Verfuegbare Jobs je Level
    s.exp = 0.0
    logger.info("\nAktivitäten auf Level 1: %s", [work["name"] for work in s.available_works()])
    s.exp = float((10 * 10) ** 2)  # ~Level 11
    logger.info("Aktivitäten auf Level %d: %s", s.level, [work["name"] for work in s.available_works()])

    # 60 Min Leerlauf simulieren (4 Ticks/Min * 60 = 240 Ticks)
    s = PetStats()
    for _ in range(240):
        s.spend(TIME_PASS, state="idle", idle_minutes=30)
    logger.info("\nNach 60 Min Leerlauf: %s", s)

    # 45 Min "Lernen" simulieren (Study -> Exp)
    s2 = PetStats()
    job = next(w for w in WORKS if w["name"] == "Lernen")
    exp0 = s2.exp
    for _ in range(45 * 4):
        s2.spend(TIME_PASS, state="work", work=job, idle_minutes=0)
    logger.info("\nNach 45 Min Lernen: +%.0f EP → %s", s2.exp - exp0, s2)

    # 60 Min "Texten" simulieren (Work -> Geld)
    s3 = PetStats()
    job = next(w for w in WORKS if w["name"] == "Texten")
    money0 = s3.money
    for _ in range(60 * 4):
        s3.spend(TIME_PASS, state="work", work=job, idle_minutes=0)
    logger.info("Nach 60 Min Texten: +%.1f G → %s", s3.money - money0, s3)

    # Persistenz
    tp = "finja_save_TEST.json"
    s3.save(tp)
    s4 = PetStats.load(tp)
    assert s4.to_dict() == s3.to_dict()
    os.remove(tp)
    logger.info("Test fertig.")
