"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  voice.omni_log
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Freitext-Debug-Log fuer Omni -- separat von finja_screen.db (die ist strukturiert/durchsuchbar, das hier ist zum Live-Mitlesen "was ist gerade ...

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Freitext-Debug-Log fuer Omni -- separat von finja_screen.db (die ist
strukturiert/durchsuchbar, das hier ist zum Live-Mitlesen "was ist gerade
passiert und warum sagt Finja das"). Portiert aus finja-omni-test/bubble.py
(dort schon das entscheidende Debugging-Werkzeug beim Aufspueren von
Modell-/Kontext-Problemen), hier zusaetzlich auch von der Pipeline-Seite
(OCR/Vision/Service) genutzt, nicht nur von den finalen Kommentaren.

Kostet ein bisschen I/O pro Zeile -- bewusst in Kauf genommen, das Debugging
ist den Preis wert.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""
import logging
import sys
import time

from app_paths import data_path
from exceptions import LogWriteError, report_error

LOG_FILE = data_path("omni_debug.log")
logger = logging.getLogger("voice.omni")

# Windows' Konsole faellt ohne das auf cp1252 zurueck -- Finjas Antworten
# nutzen ganz normale Unicode-Satzzeichen (z.B. non-breaking hyphen U+2011),
# die cp1252 nicht kennt. Die Konsolen-Ausgabe wirft dann UnicodeEncodeError MITTEN in
# OmniCommentWorker.run()'s Schleife -- ohne try/except drumherum stirbt der
# ganze QThread damit STILL fuer immer (keine Kommentare mehr bis Neustart,
# ohne jede sichtbare Fehlermeldung). errors="replace" statt crashen.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, OSError):
    # Some embedded stdout implementations cannot be reconfigured. The
    # guarded Unicode fallback in log() still keeps the worker alive.
    _STDOUT_RECONFIGURED = False
else:
    _STDOUT_RECONFIGURED = True


def log(tag, text):
    line = f"[{time.strftime('%H:%M:%S')}] {tag}: {text}"
    logger.debug(line)       # Konsole nur auf DEBUG; zum Mitlesen ist die Datei da (logging wirft nie)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError as e:
        report_error(LogWriteError(
            "Omni-Debuglog konnte nicht geschrieben werden.",
            module="omni.log",
            cause=e,
            log_file=LOG_FILE,
        ))
