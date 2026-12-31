"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  pet_logic
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Zustaende und Entscheidungen des Pets: was Finja als Naechstes tut (Idle, Laufen, Klettern, Schlafen).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Zustaende und Entscheidungen des Pets: was Finja als Naechstes tut (Idle, Laufen, Klettern, Schlafen).

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from dataclasses import dataclass
import logging
import random
import datetime # WICHTIG: Damit Finja die Uhrzeit kennt!

# --- ZUSTANDS DEFINITIONEN ---
STATE_IDLE_SAFE_LOOP = "STATE_IDLE_SAFE_LOOP"
STATE_IDLE_ONE_SHOT = "STATE_IDLE_ONE_SHOT" 
STATE_START_ANIM = "STATE_START_ANIM"
STATE_SHUTDOWN_ANIM = "STATE_SHUTDOWN_ANIM"

# Physik & Bewegung
STATE_FALLING = "STATE_FALLING"
STATE_LANDING = "STATE_LANDING"
STATE_WALKING = "STATE_WALKING"
STATE_JUMPING = "STATE_JUMPING"
STATE_CLIMBING_WALL = "STATE_CLIMBING_WALL"
STATE_CLIMBING_CEILING = "STATE_CLIMBING_CEILING"
STATE_FLYING = "STATE_FLYING"

# Aktionen (Gähnen, etc.)
STATE_ACTION_START = "STATE_ACTION_START"
STATE_ACTION_LOOP = "STATE_ACTION_LOOP" 
STATE_ACTION_END = "STATE_ACTION_END"

# --- NEU: SCHLAFEN ---
STATE_SLEEP_START = "STATE_SLEEP_START" # A: Einschlafen
STATE_SLEEP_LOOP = "STATE_SLEEP_LOOP"   # B: Schlafen (Zzz)
STATE_SLEEP_END = "STATE_SLEEP_END"     # C: Aufwachen

DEFAULT_ANIMATION_SPEED = 5

# Ab dieser Ausdauer legt sich Finja von selbst schlafen (egal welche Uhrzeit)
SLEEP_STRENGTH_THRESHOLD = 15
ILL_WALK_CHANCE = 0.12      # krank: so oft wird statt Ausruhen ein kurzes Stueck gehumpelt
ILL_WALK_PX = (120, 320)    # ... so weit (px)
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DecisionContext:
    state: str
    strength: float
    ill: bool
    stage_width: int
    pet_center_x: float


@dataclass(frozen=True)
class WalkTarget:
    center_x: int
    direction: int
    is_climbing: bool = False


@dataclass(frozen=True)
class AnimationDecision:
    state: str
    animation: str | None
    walk: WalkTarget | None = None
    action_base: str | None = None


class PetLogic:
    def __init__(self, manifest, initial_mood="Nomal"):
        self.manifest = manifest
        self.mood = initial_mood
        self.last_oneshot_key = None
        self.available_actions = self._scan_actions()

    def change_mood(self, new_mood):
        self.mood = new_mood
        logger.debug("Stimmung gewechselt zu %s.", self.mood)

    def _scan_actions(self):
        groups = set()
        return list(groups)

    def get_start_animation(self):
        key = f"System.Start.{self.mood}"
        if key in self.manifest: return key
        return None

    def get_shutdown_animation(self):
        key = f"System.Shutdown.{self.mood}"
        if key in self.manifest: return key
        return None

    def get_safe_loop(self):
        key = f"Default.Idle.{self.mood}"
        if key in self.manifest: return key
        return "Default.Idle.Nomal"

    def get_animation_speed(self, key):
        return DEFAULT_ANIMATION_SPEED

    def get_animation_for_action(self, action_type, direction=1):
        if action_type == "climb_wall": return f"Move.Climb.Wall.{self.mood}"
        elif action_type == "climb_ceiling": return f"Move.Climb.Ceiling.{self.mood}"
        elif action_type == "fall_loop": return f"Move.Fall.Loop.{self.mood}"
        elif action_type == "fly_loop": return f"Move.Fly.Loop.{self.mood}"
        elif action_type == "fall_land": return f"Move.Land.{self.mood}"
        elif action_type == "fall_start": return f"Move.Jump.{self.mood}"
        return None

    def get_action_animation(self, base_name, part):
        key = f"{base_name}.{part}"
        if key in self.manifest: return key
        return None

    # --- SCHLAF-CHECKER ---
    def is_sleep_time(self):
        """02:30 Uhr bis 10:30 Uhr (8 Stunden)"""
        now = datetime.datetime.now()
        current_minutes = now.hour * 60 + now.minute
        
        start_minutes = 2 * 60 + 30  # 02:30 = 150 min
        end_minutes = 10 * 60 + 30   # 10:30 = 630 min
        
        if start_minutes <= current_minutes < end_minutes:
            return True
        return False

    def wants_sleep(self, strength):
        """Schlafen, wenn Schlafenszeit ODER zu erschoepft (niedrige Ausdauer)."""
        if self.is_sleep_time():
            return True
        return strength <= SLEEP_STRENGTH_THRESHOLD

    def wall_climb_decision(self, context: DecisionContext) -> AnimationDecision | None:
        key = "Move.Walk.Left.B_Nomal"
        if (context.ill or context.strength <= SLEEP_STRENGTH_THRESHOLD
                or key not in self.manifest):
            return None
        direction = -1 if context.pet_center_x < context.stage_width / 2 else 1
        edge = 0 if direction == -1 else context.stage_width
        return AnimationDecision(STATE_WALKING, key, WalkTarget(edge, direction, is_climbing=True))

    def _sleep_key(self, segment):
        """Schluessel fuer Schlaf-Segment A/B/C im aktuellen Mood,
        mit Fallback auf 'Nomal' (degradiert elegant, wenn Mood-Art fehlt)."""
        key = f"State.Sleep.{self.mood}.{segment}"
        if key in self.manifest:
            return key
        fallback = f"State.Sleep.Nomal.{segment}"
        return fallback if fallback in self.manifest else None

    def walk_key(self, direction):
        """Lauf-Schleife fuer die Richtung (mit Fallback auf die linke/Nomal-Variante) oder None."""
        for key in (("Move.Walk.Right.Loop" if direction == 1 else None),
                    f"Move.Walk.Left.B_{self.mood}", "Move.Walk.Left.B_Nomal"):
            if key is not None and key in self.manifest:
                return key
        return None

    def short_walk(self, context: DecisionContext) -> AnimationDecision | None:
        """Ein kurzes Stueck (ILL_WALK_PX) laufen, vom naeheren Rand weg."""
        width, x = context.stage_width, context.pet_center_x
        if width < 300:
            return None
        if x < width * 0.3:
            direction = 1
        elif x > width * 0.7:
            direction = -1
        else:
            direction = random.choice((-1, 1))
        target = min(max(x + direction * random.randint(*ILL_WALK_PX), 100), width - 100)
        if abs(target - x) < 40:
            return None
        return self.walk_decision(target, 1 if target > x else -1)

    def walk_decision(self, target_center_x, direction) -> AnimationDecision | None:
        key = self.walk_key(direction)
        if key is None:
            return None
        return AnimationDecision(STATE_WALKING, key, WalkTarget(int(target_center_x), direction))

    def make_decision(self, context: DecisionContext) -> AnimationDecision | None:

        # 1. SCHLAF-LOGIK (Schlafenszeit ODER Erschoepfung)
        if self.wants_sleep(context.strength):
            if context.state not in (STATE_SLEEP_START, STATE_SLEEP_LOOP, STATE_SLEEP_END):
                start_key = self._sleep_key("A")
                if start_key:
                    logger.debug("Finja geht schlafen.")
                    return AnimationDecision(STATE_SLEEP_START, start_key)
                loop_key = self._sleep_key("B")
                if loop_key:
                    return AnimationDecision(STATE_SLEEP_LOOP, loop_key)

            elif context.state in (STATE_SLEEP_END, STATE_SLEEP_LOOP):
                loop_key = self._sleep_key("B")
                if loop_key:
                    return AnimationDecision(STATE_SLEEP_LOOP, loop_key)

            return None

        else:
            # AUFWACHEN
            if context.state == STATE_SLEEP_LOOP:
                end_key = self._sleep_key("C")
                if end_key:
                    logger.debug("Finja wacht auf.")
                    return AnimationDecision(STATE_SLEEP_END, end_key)
                return AnimationDecision(STATE_IDLE_SAFE_LOOP, self.get_safe_loop())

            elif context.state == STATE_SLEEP_START:
                return AnimationDecision(STATE_IDLE_SAFE_LOOP, self.get_safe_loop())

        # 1b. KRANK -> meist ausruhen, ab und zu ein kurzes Stueck humpeln (die 3D-Figur humpelt dabei)
        if context.ill:
            if random.random() < ILL_WALK_CHANCE:
                walk = self.short_walk(context)
                if walk is not None:
                    return walk
            return AnimationDecision(STATE_IDLE_SAFE_LOOP, self.get_safe_loop())

        # 2. NORMALE ENTSCHEIDUNGEN
        
        # 30% Chance zu Laufen
        if random.random() < 0.3:
            if random.random() < 0.2:
                climb = self.wall_climb_decision(context)
                if climb is not None:
                    return climb
            screen_w = context.stage_width
            pet_x = context.pet_center_x
            
            # --- NEU: INTELLIGENTE ZIELSUCHE (HOMING) ---
            # Wir zwingen sie zur Mitte, wenn sie am Rand klebt!
            
            # Ist sie ganz links? (Linke 20%)
            if pet_x < screen_w * 0.2:
                # Geh nach Rechts! (Ziel irgendwo ab 30% des Screens)
                target = random.randint(int(screen_w * 0.3), screen_w - 100)
                logger.debug("Finja läuft vom linken Rand nach rechts.")
            
            # Ist sie ganz rechts? (Rechte 20%)
            elif pet_x > screen_w * 0.8:
                # Geh nach Links! (Ziel irgendwo bis 70% des Screens)
                target = random.randint(100, int(screen_w * 0.7))
                logger.debug("Finja läuft vom rechten Rand nach links.")
                
            else:
                # Sie ist sicher in der Mitte -> Mach was du willst (Random)
                target = random.randint(100, screen_w - 100)
            
            direction = 1 if target > pet_x else -1
            walk = self.walk_decision(target, direction)
            if walk is not None:
                return walk

        # Sonst: Idle bleiben
        return AnimationDecision(STATE_IDLE_SAFE_LOOP, self.get_safe_loop())
