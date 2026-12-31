"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  voice.omni_see
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Ebene 2 der Omni-Pipeline -- Vision.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Ebene 2 der Omni-Pipeline -- Vision. Finja SIEHT die Szene (nicht nur Untertitel lesen).

Portiert aus finja-omni-test/see.py. Clevere Frame-Teilung:
  video + Vollbild -> VLM bekommt nur den OBEREN Teil (die Szene OHNE Untertitel),
                      OCR liest den unteren. Beide auf demselben Frame.
  sonst            -> ganzes (kleines) Bild + Downscale.

Backends:
  - lokal:      Ollama Vision (offline, Datenschutz, aber nutzt GPU/CPU)
  - openrouter: Cloud-VLM (schnell/besser, aber Bild verlaesst den Rechner)

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""
import io
import os
import base64

import requests
from PIL import Image

import secrets_store
from exceptions import OmniObservationError
from voice.env_loader import load_dotenv

load_dotenv()   # .env laden bevor die Config gelesen wird

# --- CONFIG ---
OLLAMA_URL      = "http://localhost:11434/api/generate"
LOCAL_MODEL     = os.environ.get("LOCAL_VLM", "minicpm-v4.6:latest")
OPENROUTER_URL  = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_KEY_NAME = "OPENROUTER_API_KEY"   # Wert kommt erst beim Aufruf aus secrets_store (Einstellungen oder voice/.env)
OPENROUTER_MODEL = os.environ.get("OPENROUTER_VLM", "qwen/qwen3-vl-8b-instruct")

DOWNSCALE_MAX = 1024     # laengste Kante fuers VLM (spart Tokens + Zeit)
SCENE_TOP     = 0.55     # bei Vollbild-Video: oberer Anteil = Szene (Rest = Subs)

VISION_PROMPT = (
    "You are the eyes of a desktop companion. In ONE short sentence, describe "
    "what is happening on the screen right now (the scene, app, or activity). "
    "Do NOT transcribe any text or subtitles — only describe what you see."
)


def prep_image(image, content=None, fullscreen=False):
    """Bereitet das Bild fuers VLM vor: bei Vollbild-Video nur die Szene (oben),
    sonst ganzes Bild. Immer downscalen. Liefert base64-PNG.
    image: Dateipfad ODER PIL-Image (fuer die Live-Schleife)."""
    img = image if isinstance(image, Image.Image) else Image.open(image)
    img = img.convert("RGB")
    if content == "video" and fullscreen:
        w, h = img.size
        img = img.crop((0, 0, w, int(h * SCENE_TOP)))   # Szene ohne Untertitel
    img.thumbnail((DOWNSCALE_MAX, DOWNSCALE_MAX))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


def see_local(b64, prompt=VISION_PROMPT, model=None, timeout=300):
    payload = {
        "model": model or LOCAL_MODEL, "prompt": prompt, "images": [b64],
        "stream": False, "options": {"temperature": 0.2, "num_predict": 120},
    }
    r = requests.post(OLLAMA_URL, json=payload, timeout=timeout)
    r.raise_for_status()
    return r.json().get("response", "").strip()


def see_openrouter(b64, prompt=VISION_PROMPT, model=None, timeout=360):
    api_key = secrets_store.get(OPENROUTER_KEY_NAME)
    if not api_key:
        raise OmniObservationError("Kein OpenRouter-Schluessel -- in den Einstellungen unter Brain eintragen.",
                                   status="no_key")
    payload = {
        "model": model or OPENROUTER_MODEL,
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url",
             "image_url": {"url": f"data:image/png;base64,{b64}"}},
        ]}],
        "temperature": 0.2, "max_tokens": 120,
    }
    # communication-contract: allow CM-SIG-001 OpenRouter ist ein fremder Dienst, der nur Bearer kennt
    headers = {"Authorization": f"Bearer {api_key}",
               "Content-Type": "application/json"}
    r = requests.post(OPENROUTER_URL, json=payload, headers=headers, timeout=timeout)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"].strip()
