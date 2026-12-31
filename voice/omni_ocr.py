"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  voice.omni_ocr
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Wiederverwendbarer OCR-Reader (latin5fast) -- Ebene 1 der Omni-Pipeline.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Wiederverwendbarer OCR-Reader (latin5fast) -- Ebene 1 der Omni-Pipeline.

Portiert aus finja-omni-test/ocr.py (dort das Ergebnis eines Profil-Vergleichs,
siehe ROADMAP.md: PP-OCRv5 det_mobile + latin rec, MIN_CONF 0.8, ~1.6s/Frame).

    from voice.omni_ocr import read_text
    text = read_text("frame.png")            # ganzes Bild
    text = read_text("frame.png", band=0.4)  # nur unteres 40% (Untertitel)

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""
import os

CPU_THREADS = 4
os.environ["OMP_NUM_THREADS"]      = str(CPU_THREADS)
os.environ["OPENBLAS_NUM_THREADS"] = str(CPU_THREADS)

import re

_HAS_LETTER = re.compile(r"[a-zA-ZäöüßÄÖÜàâçéèêëîïôûùüÿñ]")

# ACHTUNG: frueher stand hier zusaetzlich eine CPU-Drossel via
# psutil.Process().cpu_affinity()/.nice() -- psutil.Process() OHNE Argument
# ist aber der AKTUELLE Prozess, also das GANZE vpet_app.py (Qt-UI, STT, TTS,
# alles), nicht nur die OCR-Inference! Das hat die komplette App fuer ihre
# gesamte Laufzeit auf 4 von 24 Kernen UND Below-Normal-Prioritaet gepinnt,
# sobald dieses Modul importiert wird -- vermutlich ein Hauptgrund fuer
# "die App fuehlt sich nicht snappy an". Die eigentliche OCR-Drossel steckt
# schon korrekt-skopiert in OMP_NUM_THREADS/OPENBLAS_NUM_THREADS oben plus
# intra_op_num_threads unten (wirkt nur auf onnxruntimes eigenen Thread-Pool).

from rapidocr import RapidOCR
from rapidocr.utils.typings import OCRVersion, LangDet, LangRec, ModelType

MIN_CONF = 0.8
LINE_TOL = 20   # px-Toleranz "gleiche Zeile"
# Volle IDE-Fenster (QHD+) roh durch die Detection zu jagen kostet ~4s (benchmarked);
# runter auf 1600px laengste Kante bringt's auf ~2.4s bei noch ~80% der Boxen --
# guter Kompromiss zw. Tempo und lesbarem Text (analog zu omni_see.py's DOWNSCALE_MAX).
DOWNSCALE_MAX = 1600

# Beide Modell-Saetze liegen im rapidocr-Paket (models/) und kommen mit in die exe -- nichts wird nachgeladen.
# v5 (det mobile + latin rec): Ergebnis des Profil-Vergleichs, ~1,6 s/Bild -> empfohlen.
# v6 (det/rec small, mehrsprachig): neuer, etwas genauer bei gemischten Schriften, langsamer.
MODELS = {
    "v5": {"Det.ocr_version": OCRVersion.PPOCRV5, "Det.lang_type": LangDet.CH, "Det.model_type": ModelType.MOBILE,
           "Rec.ocr_version": OCRVersion.PPOCRV5, "Rec.lang_type": LangRec.LATIN,
           "Rec.model_type": ModelType.MOBILE},
    "v6": {"Det.ocr_version": OCRVersion.PPOCRV6, "Det.lang_type": LangDet.CH, "Det.model_type": ModelType.SMALL,
           "Rec.ocr_version": OCRVersion.PPOCRV6, "Rec.lang_type": LangRec.CH, "Rec.model_type": ModelType.SMALL},
}
DEFAULT_MODEL = "v5"

_engine = None
_model = DEFAULT_MODEL


def configure(model):
    """OCR-Modell waehlen ("v5"/"v6"); gilt ab dem naechsten Bild. Unbekannt -> DEFAULT_MODEL."""
    global _engine, _model
    model = model if model in MODELS else DEFAULT_MODEL
    if model != _model:
        _model = model
        _engine = None


def current_model():
    return _model


def _get_engine():
    global _engine
    engine = _engine
    if engine is None:
        engine = RapidOCR(params={
            **MODELS[_model],
            "EngineConfig.onnxruntime.intra_op_num_threads": CPU_THREADS,
            "EngineConfig.onnxruntime.inter_op_num_threads": 1,
        })
        _engine = engine
    return engine


def _is_junk(token):
    t = token.strip()
    if not t or not _HAS_LETTER.search(t):
        return True
    if len(t) == 1 and t in "OoO© ":
        return True
    return False


def _box_top_left(box):
    try:
        return min(p[1] for p in box), min(p[0] for p in box)
    except (TypeError, ValueError, IndexError):
        return 0, 0     # Box ohne brauchbare Punkte: nach vorne sortieren statt die Zeile zu verlieren


def read_text(image, band=None, downscale=True):
    """OCR -> sauberer Text in Lesereihenfolge.

    image: Dateipfad ODER PIL-Image (Letzteres fuer die Live-Schleife).
    band: None = ganzes Bild. 0.4 = nur unteres 40% (Untertitel-Zone).
    downscale: True = auf DOWNSCALE_MAX begrenzen (fuer grosse/Vollbild-Frames
        noetig, kostet aber ~20% der kleinen Textboxen). Ein normal-grosses
        Fenster (nicht maximiert/Vollbild) ist eh schon klein genug -> False
        spart den Praezisionsverlust, wo er nicht noetig ist.
    Liefert "" wenn nichts Brauchbares gefunden.
    """
    import numpy as np
    from PIL import Image as _Image

    img = image if isinstance(image, _Image.Image) else _Image.open(image)
    img = img.convert("RGB")
    if band:
        w, h = img.size
        img = img.crop((0, int(h * (1 - band)), w, h))
    if downscale:
        img.thumbnail((DOWNSCALE_MAX, DOWNSCALE_MAX))
    arr = np.array(img)

    res = _get_engine()(arr)
    txts   = getattr(res, "txts", None)
    scores = getattr(res, "scores", None)
    boxes  = getattr(res, "boxes", None)
    if not txts:
        return ""

    items = []
    for i, t in enumerate(txts):
        c = float(scores[i]) if scores is not None else 1.0
        if c < MIN_CONF or _is_junk(str(t)):
            continue
        y, x = _box_top_left(boxes[i]) if boxes is not None and i < len(boxes) else (i, 0)
        items.append((y, x, str(t).strip()))

    if not items:
        return ""

    # Lesereihenfolge: Zeilen nach y gruppieren, innerhalb nach x
    items.sort(key=lambda it: it[0])
    out, line, cur_y = [], [], None
    for y, x, t in items:
        if cur_y is None or abs(y - cur_y) <= LINE_TOL:
            line.append((x, t)); cur_y = y if cur_y is None else cur_y
        else:
            line.sort(); out += [t for _, t in line]
            line = [(x, t)]; cur_y = y
    if line:
        line.sort(); out += [t for _, t in line]
    return " ".join(out)
