"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  main
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Finja Studio: Entwicklerwerkzeug (pygame) zum Zusammensetzen und Ausrichten der 2D-Sprites.

  New in v0.10.0:
    - Leeres Sprite-Sheet stuerzt nicht mehr ab, sondern meldet VPET-602 und zeigt den Platzhalter.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Finja Studio: Entwicklerwerkzeug (pygame) zum Zusammensetzen und Ausrichten der 2D-Sprites.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import pygame
import sys
import os
import math
import json
import logging

from exceptions import AnimationLoadError, ConfigurationLoadError, report_error

logger = logging.getLogger("studio")
logging.basicConfig(level=logging.INFO, format="%(message)s")

# --- VPET STANDARD KONFIGURATION ---
WIDTH, HEIGHT = 1000, 1000
BG_COLOR = (30, 30, 30)
GRID_COLOR = (50, 50, 50)
FPS = 60
SCALE_FACTOR = 0.4 
CONFIG_FILE = "finja_config.json"

# --- ANIMATION SETTINGS ---
WALK_LOOP_FRAMES = 6 
WALK_START_FRAMES = 3
WALK_END_FRAMES = 3

# --- INITIALISIERUNG ---
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Finja Studio - [U] UI Toggle | [M] Mode | [A] Action!")
clock = pygame.time.Clock()

font = pygame.font.SysFont("Arial", 18)
font_bold = pygame.font.SysFont("Arial", 24, bold=True)
font_big = pygame.font.SysFont("Arial", 48, bold=True)

# Standard-Konfiguration
DEFAULT_CONFIG = {
    "IDLE": [
        {"name": "Schwanz (Beide)", "x": 500, "y": 695, "scale": 1.50},
        {"name": "Beine", "x": 500, "y": 739, "scale": 1.10},
        {"name": "Körper", "x": 500, "y": 659, "scale": 0.70},
        {"name": "Kopf", "x": 500, "y": 635, "scale": 1.00},
        {"name": "Ohren", "x": 503, "y": 615, "scale": 0.45},
        {"name": "Haare", "x": 500, "y": 632, "scale": 1.00}
    ]
}

# --- ASSET MAPPING ---
ASSETS_DEFAULT = {
    "Schwanz (Beide)": "schwanz beide.png",
    "Beine": "beine.png",
    "Körper": "body.png",
    "Kopf": "head.png",
    "Ohren": "ears.png",
    "Haare": "hair.png"
}

ASSETS_GETTING_LEFT = {
    "Schwanz (Beide)": None, 
    "Beine": "legs starting to walk left sprite sheet flipped its stoping.png",
    "Körper": "body getting left.png",     
    "Kopf": "head turning left.png",       
    "Ohren": "ears getting left.png",
    "Haare": "hair getting left.png"
}

ASSETS_LEFT = {
    "Schwanz (Beide)": None, 
    "Beine": "legs walking right.png", 
    "Körper": "body walking left.png",     
    "Kopf": "head left.png",               
    "Ohren": "ears left.png",
    "Haare": "hair left.png"
}

# Sleep: Kopf wird durch das neue LINEARE Sheet ersetzt (7 Bilder nebeneinander)
ASSETS_SLEEP_START = {
    "Schwanz (Beide)": "schwanz beide.png", 
    "Beine": "beine.png",
    "Körper": "body.png", 
    "Kopf": "getting sleepy.png", # Jetzt linear!
    "Ohren": "ears.png", 
    "Haare": "hair.png"
}

ASSETS_SLEEP_LOOP = {
    "Schwanz (Beide)": "schwanz beide.png",
    "Beine": "beine.png",
    "Körper": "body.png",
    "Kopf": "sleeping loop.png", # Jetzt linear!
    "Ohren": "ears.png",
    "Haare": "hair.png"
}


class BodyPart:
    def __init__(self, name, default_filename, x_pos, y_pos, scale_mod=1.0):
        self.name = name
        self.default_filename = default_filename
        self.filename = default_filename 
        self.current_filename = default_filename 
        
        self.base_x = x_pos  
        self.base_y = y_pos
        self.x = x_pos 
        self.y = y_pos
        self.scale_mod = scale_mod
        
        self.image = None
        self.sheet_frames = [] 
        self.is_sheet = False
        
        self.width = 0
        self.height = 0
        self.visible = True
        self.load_image()

    def set_texture(self, filename, is_sheet=False, frame_count=1, flip=False):
        """
        Wechselt das Bild (Skin) oder blendet es aus (wenn filename=None).
        """
        self.current_filename = filename
        self.filename = filename 
        
        if filename is None:
            self.visible = False
            self.image = None
        else:
            self.visible = True 
            self.load_image(is_sheet, frame_count, flip)

    def set_frame(self, frame_idx):
        if self.visible and self.is_sheet and self.sheet_frames:
            self.image = self.sheet_frames[frame_idx % len(self.sheet_frames)]
            self.width = self.image.get_width()
            self.height = self.image.get_height()

    def load_image(self, is_sheet=False, frame_count=1, flip=False):
        if self.current_filename is None: 
            self.image = None
            return

        try:
            path = f"assets/{self.current_filename}"
            raw_img = pygame.image.load(path).convert_alpha()
            
            if is_sheet:
                self.is_sheet = True
                self.sheet_frames = []
                
                sheet_w = raw_img.get_width()
                sheet_h = raw_img.get_height()
                
                final_scale = SCALE_FACTOR * self.scale_mod
                
                # --- NORMALE STREIFEN LOGIK (Alles in einer Zeile) ---
                frame_w = sheet_w // frame_count
                
                logger.debug("Lade Strip '%s': %dx%dpx, %d Frames.", self.current_filename, sheet_w, sheet_h, frame_count)
                
                for i in range(frame_count):
                    # Schneide Bild i aus der Reihe aus
                    frame_surf = raw_img.subsurface((i * frame_w, 0, frame_w, sheet_h))
                    
                    if flip: 
                        frame_surf = pygame.transform.flip(frame_surf, True, False)
                    
                    new_w = int(frame_surf.get_width() * final_scale)
                    new_h = int(frame_surf.get_height() * final_scale)
                    if new_w < 1: new_w = 1; 
                    if new_h < 1: new_h = 1;
                    
                    # Pixel-Art Skalierung (scharfe Kanten)
                    scaled_frame = pygame.transform.scale(frame_surf, (new_w, new_h))
                    self.sheet_frames.append(scaled_frame)
                
                if self.sheet_frames: self.image = self.sheet_frames[0]
                else: raise ValueError("Sprite Sheet Leer!")   # unten: VPET-602 + Platzhalter
                
            else:
                # Einzelbild laden
                self.is_sheet = False
                final_scale = SCALE_FACTOR * self.scale_mod
                if flip: raw_img = pygame.transform.flip(raw_img, True, False)

                new_w = int(raw_img.get_width() * final_scale)
                new_h = int(raw_img.get_height() * final_scale)
                if new_w < 1: new_w = 1; 
                if new_h < 1: new_h = 1;
                
                self.image = pygame.transform.scale(raw_img, (new_w, new_h))
            
            self.width = self.image.get_width()
            self.height = self.image.get_height()
            
        except (FileNotFoundError, pygame.error) as e:
            report_error(AnimationLoadError(
                f"Animation konnte nicht geladen werden: {self.current_filename}",
                module="studio.animation",
                cause=e,
                asset=self.current_filename,
            ))
            self.image = pygame.Surface((50, 50), pygame.SRCALPHA)
            pygame.draw.circle(self.image, (255, 0, 0), (25, 25), 25)
            self.width, self.height = 50, 50
            self.is_sheet = False
            
        except (ValueError, ZeroDivisionError, TypeError, OSError) as e:
            report_error(AnimationLoadError(
                f"Animation konnte nicht verarbeitet werden: {self.current_filename}",
                module="studio.animation",
                cause=e,
                asset=self.current_filename,
            ))
            self.image = pygame.Surface((50, 50), pygame.SRCALPHA)
            pygame.draw.circle(self.image, (255, 0, 255), (25, 25), 25)
            self.width, self.height = 50, 50
    
    def reset_pos(self):
        self.x = self.base_x
        self.y = self.base_y
    
    def apply_config(self, config_data):
        self.base_x = config_data["x"]
        self.base_y = config_data["y"]
        self.x = config_data["x"]
        self.y = config_data["y"]
        self.scale_mod = config_data["scale"]
        self.load_image() 

# --- TEILE LISTE ---
parts = [
    BodyPart("Schwanz (Beide)", "schwanz beide.png", 500, 695, 1.50),
    BodyPart("Beine", "beine.png", 500, 739, 1.10),
    BodyPart("Körper", "body.png", 500, 659, 0.70),
    BodyPart("Kopf", "head.png", 500, 635, 1.00),
    BodyPart("Ohren", "ears.png", 503, 615, 0.45),
    BodyPart("Haare", "hair.png", 500, 632, 1.00)
]

# Indizes
IDX_TAIL = 0
IDX_LEGS = 1
IDX_BODY = 2
IDX_HEAD = 3
IDX_EARS = 4
IDX_HAIR = 5

current_part_index = 3 
save_counter = 0
last_msg = ""
last_msg_timer = 0
loaded_configs = {}
show_ui = True 

# --- CONFIG MANAGEMENT ---
def load_config_file():
    global loaded_configs
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                loaded_configs = json.load(f)
            logger.info("Konfiguration geladen.")
        except (OSError, ValueError) as e:
            report_error(ConfigurationLoadError(
                "Studio-Konfiguration ist defekt; Defaults werden verwendet.",
                module="studio.config",
                cause=e,
                config_file=CONFIG_FILE,
            ))
            loaded_configs = DEFAULT_CONFIG.copy()
    else:
        loaded_configs = DEFAULT_CONFIG.copy()

def save_current_config(mode_name):
    global loaded_configs, last_msg, last_msg_timer
    current_data = []
    for p in parts:
        current_data.append({
            "name": p.name,
            "x": p.base_x, 
            "y": p.base_y,
            "scale": p.scale_mod
        })
    loaded_configs[mode_name] = current_data
    with open(CONFIG_FILE, "w") as f:
        json.dump(loaded_configs, f, indent=4)
    last_msg = f"GESPEICHERT: {mode_name}"
    last_msg_timer = 60

def apply_mode_config(mode_name, asset_set="default"):
    global last_msg, last_msg_timer
    
    target_assets = ASSETS_DEFAULT
    if asset_set == "left": target_assets = ASSETS_LEFT
    elif asset_set == "getting_left": target_assets = ASSETS_GETTING_LEFT
    elif asset_set == "sleep_start": target_assets = ASSETS_SLEEP_START 
    elif asset_set == "sleep_loop": target_assets = ASSETS_SLEEP_LOOP   
    
    logger.info("Lade Assets fuer: %s", asset_set)
    for p in parts:
        if p.name in target_assets:
            filename = target_assets[p.name]
            
            if filename is None:
                p.set_texture(None)
                continue

            is_sheet = False; frames = 1; flip = False
            
            # --- WALK ---
            if "starting to walk" in filename: is_sheet = True; frames = WALK_START_FRAMES
            elif "legs walking right" in filename: 
                is_sheet = True; frames = WALK_LOOP_FRAMES
                if asset_set == "left": flip = True
            
            # --- SLEEP (JETZT LINEAR!) ---
            # Da du sie "in eine Zeile geknallt" hast, brauchen wir keine Grid-Logik mehr.
            # Einfach 7 Frames nebeneinander!
            elif "getting sleepy" in filename: 
                is_sheet = True; frames = 7
            elif "sleeping loop" in filename: 
                is_sheet = True; frames = 7

            p.set_texture(filename, is_sheet=is_sheet, frame_count=frames, flip=flip)
            
    if mode_name in loaded_configs:
        config_list = loaded_configs[mode_name]
        for i, p_data in enumerate(config_list):
            if i < len(parts):
                parts[i].apply_config(p_data)
        last_msg = f"MODUS: {mode_name}"
        last_msg_timer = 40
    else:
        # Fallback
        fallback_mode = "IDLE"
        if "SLEEP" in mode_name and "SLEEP_A" in loaded_configs: fallback_mode = "SLEEP_A (Start)"
        
        if fallback_mode in loaded_configs:
             logger.info("Modus %s neu. Lade %s als Basis.", mode_name, fallback_mode)
             apply_mode_config(fallback_mode, "default") 
             
             # Assets wiederherstellen
             for p in parts:
                if p.name in target_assets:
                    filename = target_assets[p.name]
                    if filename is None: p.set_texture(None); continue
                    is_sheet = False; frames = 1; flip = False
                    
                    if "starting to walk" in filename: is_sheet = True; frames = WALK_START_FRAMES
                    elif "legs walking right" in filename: 
                        is_sheet = True; frames = WALK_LOOP_FRAMES; 
                        if asset_set == "left": flip = True
                    
                    # Sleep auch hier linear
                    elif "getting sleepy" in filename: is_sheet = True; frames = 7
                    elif "sleeping loop" in filename: is_sheet = True; frames = 7
                    
                    p.set_texture(filename, is_sheet=is_sheet, frame_count=frames, flip=flip)
        last_msg = f"NEU: {mode_name}"
        last_msg_timer = 60

# --- HILFSFUNKTIONEN ---
def draw_finja(surface):
    for part in parts:
        if part.visible and part.image:
            draw_x = part.x - (part.width // 2)
            draw_y = part.y - (part.height // 2)
            surface.blit(part.image, (draw_x, draw_y))

def save_snapshot(filename_override=None):
    global save_counter, last_msg, last_msg_timer
    save_surface = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    draw_finja(save_surface)
    
    if filename_override:
        filename = filename_override
    else:
        filename = f"finja_pose_{save_counter}.png"
        while os.path.exists(filename):
            save_counter += 1
            filename = f"finja_pose_{save_counter}.png"
    
    pygame.image.save(save_surface, filename)
    last_msg = "FOTO!"
    last_msg_timer = 30
    
def render_frame(frame_idx, folder):
    screen.fill(BG_COLOR)
    draw_finja(screen)
    overlay = font.render(f"REC: {folder} ({frame_idx})", True, (255, 0, 0))
    screen.blit(overlay, (20, 20)) 
    pygame.display.flip()
    pygame.time.delay(30)
    save_snapshot(f"{folder}/{frame_idx:03d}.png")

# ==========================================
# --- ANIMATIONEN ---
# ==========================================

def anim_idle():
    folder = "Default.Idle.Nomal"
    frames = 20
    if not os.path.exists(folder): os.makedirs(folder)
    parts[IDX_LEGS].set_texture("beine.png")
    for i in range(frames):
        sine = math.sin((i / frames) * 2 * math.pi); body_off = sine * 4
        parts[IDX_BODY].y = int(parts[IDX_BODY].base_y + body_off)
        parts[IDX_LEGS].y = int(parts[IDX_LEGS].base_y + (body_off * 0.2))
        parts[IDX_TAIL].y = int(parts[IDX_TAIL].base_y + (body_off * 0.5))
        head_sine = math.sin(((i / frames) * 2 * math.pi) - 0.5); head_off = head_sine * 5
        parts[IDX_HEAD].y = int(parts[IDX_HEAD].base_y + head_off)
        parts[IDX_EARS].y = int(parts[IDX_EARS].base_y + head_off)
        hair_sine = math.sin(((i / frames) * 2 * math.pi) - 1.0)
        parts[IDX_HAIR].y = int(parts[IDX_HAIR].base_y + (head_off + (hair_sine * 2)))
        render_frame(i, folder)

# --- WALK ---
def anim_walk_left_start():
    folder = "Move.Walk.Left.A_Nomal"
    frames = WALK_START_FRAMES 
    if not os.path.exists(folder): os.makedirs(folder)
    parts[IDX_LEGS].set_texture("legs starting to walk left sprite sheet flipped its stoping.png", is_sheet=True, frame_count=frames, flip=False)
    for i in range(frames):
        parts[IDX_LEGS].set_frame(i)
        sine = math.sin((i / frames) * math.pi); bounce = sine * 5
        parts[IDX_BODY].y = int(parts[IDX_BODY].base_y - bounce)
        parts[IDX_HEAD].y = int(parts[IDX_HEAD].base_y - bounce)
        parts[IDX_EARS].y = int(parts[IDX_EARS].base_y - bounce)
        parts[IDX_HAIR].y = int(parts[IDX_HAIR].base_y - (bounce * 1.2))
        parts[IDX_BODY].x = int(parts[IDX_BODY].base_x - (sine * 2))
        if parts[IDX_TAIL].visible: parts[IDX_TAIL].x = int(parts[IDX_TAIL].base_x + (sine * 5))
        render_frame(i, folder)

def anim_walk_left_loop():
    folder = "Move.Walk.Left.B_Nomal" 
    frames = WALK_LOOP_FRAMES 
    if not os.path.exists(folder): os.makedirs(folder)
    parts[IDX_LEGS].set_texture("legs walking right.png", is_sheet=True, frame_count=frames, flip=True)
    for i in range(frames):
        parts[IDX_LEGS].set_frame(i)
        sine = math.sin((i / frames) * 2 * math.pi); bounce = abs(sine) * 10 
        tail_sway = math.sin((i / frames) * 2 * math.pi) * 5
        parts[IDX_BODY].y = int(parts[IDX_BODY].base_y - bounce) 
        parts[IDX_LEGS].y = int(parts[IDX_LEGS].base_y - (bounce * 0.1))
        parts[IDX_HEAD].y = int(parts[IDX_HEAD].base_y - (bounce * 1.2)) 
        parts[IDX_EARS].y = int(parts[IDX_EARS].base_y - (bounce * 1.2))
        parts[IDX_HAIR].y = int(parts[IDX_HAIR].base_y - (bounce * 1.5)) 
        if parts[IDX_TAIL].visible: parts[IDX_TAIL].x = int(parts[IDX_TAIL].base_x + tail_sway) 
        render_frame(i, folder)

def anim_walk_left_end():
    folder = "Move.Walk.Left.C_Nomal" 
    frames = WALK_END_FRAMES
    if not os.path.exists(folder): os.makedirs(folder)
    parts[IDX_LEGS].set_texture("legs starting to walk left sprite sheet flipped its stoping.png", is_sheet=True, frame_count=frames, flip=False)
    for i in range(frames):
        reverse_idx = (frames - 1) - i
        parts[IDX_LEGS].set_frame(reverse_idx)
        sine = math.cos((i / frames) * (math.pi / 2)); bounce = sine * 5
        parts[IDX_BODY].y = int(parts[IDX_BODY].base_y - bounce)
        parts[IDX_HEAD].y = int(parts[IDX_HEAD].base_y - bounce)
        parts[IDX_EARS].y = int(parts[IDX_EARS].base_y - bounce)
        parts[IDX_HAIR].y = int(parts[IDX_HAIR].base_y - (bounce * 1.2))
        render_frame(i, folder)

# --- SLEEP (LINEAR) ---
def anim_sleep_start():
    folder = "State.Sleep.Nomal.A" # A = Einschlafen
    frames = 7 # 7 Frames!
    if not os.path.exists(folder): os.makedirs(folder)
    
    # JETZT: frame_count=7, kein grid, einfach linear!
    parts[IDX_HEAD].set_texture("getting sleepy.png", is_sheet=True, frame_count=frames)
    
    for i in range(frames):
        parts[IDX_HEAD].set_frame(i)
        sink = i * 1.5 # Leichtes Sinken
        parts[IDX_BODY].y = int(parts[IDX_BODY].base_y + sink)
        parts[IDX_HEAD].y = int(parts[IDX_HEAD].base_y + sink)
        parts[IDX_EARS].y = int(parts[IDX_EARS].base_y + sink)
        parts[IDX_HAIR].y = int(parts[IDX_HAIR].base_y + sink)
        render_frame(i, folder)

def anim_sleep_loop():
    folder = "State.Sleep.Nomal.B" # B = Schlafen
    frames = 7 # 7 Frames Loop
    if not os.path.exists(folder): os.makedirs(folder)
    
    parts[IDX_HEAD].set_texture("sleeping loop.png", is_sheet=True, frame_count=frames)
    
    for i in range(frames):
        parts[IDX_HEAD].set_frame(i)
        sine = math.sin((i / frames) * 2 * math.pi); breath = sine * 2
        parts[IDX_BODY].y = int(parts[IDX_BODY].base_y + breath)
        parts[IDX_HEAD].y = int(parts[IDX_HEAD].base_y + breath) 
        parts[IDX_EARS].y = int(parts[IDX_EARS].base_y + breath)
        parts[IDX_HAIR].y = int(parts[IDX_HAIR].base_y + breath)
        render_frame(i, folder)

def anim_sleep_end():
    folder = "State.Sleep.Nomal.C" # C = Aufwachen
    frames = 7
    if not os.path.exists(folder): os.makedirs(folder)
    
    parts[IDX_HEAD].set_texture("getting sleepy.png", is_sheet=True, frame_count=frames)
    
    for i in range(frames):
        reverse_idx = (frames - 1) - i
        parts[IDX_HEAD].set_frame(reverse_idx)
        sink = reverse_idx * 1.5
        parts[IDX_BODY].y = int(parts[IDX_BODY].base_y + sink)
        parts[IDX_HEAD].y = int(parts[IDX_HEAD].base_y + sink)
        parts[IDX_EARS].y = int(parts[IDX_EARS].base_y + sink)
        parts[IDX_HAIR].y = int(parts[IDX_HAIR].base_y + sink)
        render_frame(i, folder)


# --- MODUS VERWALTUNG ---
ANIMATION_MODES = [
    {"name": "IDLE", "func": anim_idle, "assets": "default"},
    {"name": "WALK_LEFT_A (Start)", "func": anim_walk_left_start, "assets": "getting_left"}, 
    {"name": "WALK_LEFT_B (Loop)",  "func": anim_walk_left_loop,  "assets": "left"},         
    {"name": "WALK_LEFT_C (Ende)",  "func": anim_walk_left_end,   "assets": "getting_left"}, 
    {"name": "SLEEP_A (Start)",     "func": anim_sleep_start,     "assets": "sleep_start"}, 
    {"name": "SLEEP_B (Loop)",      "func": anim_sleep_loop,      "assets": "sleep_loop"},  
    {"name": "SLEEP_C (Ende)",      "func": anim_sleep_end,       "assets": "sleep_start"}, 
]
current_mode_idx = 0

# --- STARTUP ---
load_config_file()
apply_mode_config("IDLE", "default")

# --- GAME LOOP ---
running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_m:
                current_mode_idx = (current_mode_idx + 1) % len(ANIMATION_MODES)
                mode_data = ANIMATION_MODES[current_mode_idx]
                apply_mode_config(mode_data['name'], mode_data['assets'])

            if event.key == pygame.K_s:
                current_mode_name = ANIMATION_MODES[current_mode_idx]['name']
                save_current_config(current_mode_name)

            if event.key == pygame.K_a:
                current_recipe = ANIMATION_MODES[current_mode_idx]
                current_recipe["func"]() 
                for p in parts: p.reset_pos()
                last_msg = "FERTIG!"
                last_msg_timer = 60

            if event.key == pygame.K_u:
                show_ui = not show_ui

            if event.key == pygame.K_TAB:
                current_part_index = (current_part_index + 1) % len(parts)
            if event.key == pygame.K_v:
                parts[current_part_index].visible = not parts[current_part_index].visible
            if event.key == pygame.K_PAGEUP:
                if current_part_index < len(parts) - 1:
                    parts[current_part_index], parts[current_part_index+1] = parts[current_part_index+1], parts[current_part_index]
                    current_part_index += 1
            if event.key == pygame.K_PAGEDOWN:
                if current_part_index > 0:
                    parts[current_part_index], parts[current_part_index-1] = parts[current_part_index-1], parts[current_part_index]
                    current_part_index -= 1
            if event.key == pygame.K_PLUS or event.key == pygame.K_KP_PLUS:
                parts[current_part_index].scale_mod += 0.05
                parts[current_part_index].load_image()
            if event.key == pygame.K_MINUS or event.key == pygame.K_KP_MINUS:
                parts[current_part_index].scale_mod -= 0.05
                if parts[current_part_index].scale_mod < 0.1: parts[current_part_index].scale_mod = 0.1
                parts[current_part_index].load_image()
            if event.key == pygame.K_p: 
                save_snapshot()
            if event.key == pygame.K_c:
                logger.info("=== CONFIG (Konsole) ===\n%s", "\n".join(
                    f'BodyPart("{p.name}", "{p.filename}", {p.x}, {p.y}, scale_mod={p.scale_mod:.2f}),'
                    for p in parts))

    keys = pygame.key.get_pressed()
    speed = 10 if keys[pygame.K_LSHIFT] else (1 if keys[pygame.K_LCTRL] else 3)
    
    active_part = parts[current_part_index]
    if keys[pygame.K_LEFT]:  active_part.base_x -= speed; active_part.x = active_part.base_x
    if keys[pygame.K_RIGHT]: active_part.base_x += speed; active_part.x = active_part.base_x
    if keys[pygame.K_UP]:    active_part.base_y -= speed; active_part.y = active_part.base_y
    if keys[pygame.K_DOWN]:  active_part.base_y += speed; active_part.y = active_part.base_y

    screen.fill(BG_COLOR)
    for x in range(0, WIDTH, 100): pygame.draw.line(screen, GRID_COLOR, (x, 0), (x, HEIGHT))
    for y in range(0, HEIGHT, 100): pygame.draw.line(screen, GRID_COLOR, (0, y), (WIDTH, y))
    pygame.draw.line(screen, (0, 255, 0), (500, 0), (500, HEIGHT), 1)

    draw_finja(screen)

    p = parts[current_part_index]
    if p.visible and p.image:
        draw_x = p.x - (p.width // 2)
        draw_y = p.y - (p.height // 2)
        pygame.draw.rect(screen, (255, 50, 50), (draw_x, draw_y, p.width, p.height), 2)

    if show_ui:
        ui_y = HEIGHT - 150
        pygame.draw.rect(screen, (0,0,0), (0, ui_y, 500, 150))
        screen.blit(font_bold.render(f"Teil: {p.name}", True, (255, 255, 255)), (10, ui_y + 10))
        screen.blit(font.render(f"Pos: {p.x}, {p.y} | Scale: {p.scale_mod:.2f}", True, (200, 200, 200)), (10, ui_y + 40))
        mode_name = ANIMATION_MODES[current_mode_idx]['name']
        screen.blit(font_big.render(f"MODE: {mode_name}", True, (255, 200, 0)), (10, ui_y + 70))
        screen.blit(font.render("[M] Wechseln | [S] Speichern | [U] UI Toggle", True, (0, 255, 255)), (10, ui_y + 120))

    if last_msg_timer > 0:
        msg = font_big.render(last_msg, True, (0, 255, 0))
        screen.blit(msg, (WIDTH//2 - msg.get_width()//2, HEIGHT//2 - msg.get_height()//2))
        last_msg_timer -= 1

    pygame.display.flip()
    clock.tick(FPS)

pygame.quit()
sys.exit()
