"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  voice.env_loader
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Minimaler .env-Loader, 1:1 uebernommen aus finja-omni-test/quatsch.py.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Minimaler .env-Loader, 1:1 uebernommen aus finja-omni-test/quatsch.py.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import os
import re
import string


def load_dotenv(path=None):
    if path is None:
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "voice", ".env")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_USER_PATH = re.compile(r"^[A-Za-z]:[\\/]Users[\\/][^\\/]+[\\/](.+)$")
_DRIVE_PATH = re.compile(r"^[A-Za-z]:[\\/](.+)$")


def local_path(value):
    """Pfad aus der .env fuer DIESEN PC aufloesen.

    Der VPet-Ordner kann auf einem Netzlaufwerk liegen und von mehreren PCs benutzt werden,
    die .env traegt aber die Pfade eines PCs. Existiert der Pfad hier nicht, wird derselbe
    Ordner im eigenen Benutzerordner (Users/<anderer>/X -> ~/X) bzw. auf einem anderen
    Laufwerk (gleicher Pfad, anderer Laufwerksbuchstabe) gesucht. Relative Pfade werden auf allen Laufwerken gesucht.
    %VARIABLEN% und ~ werden expandiert. Findet sich nichts, kommt der expandierte
    Pfad zurueck, damit die Fehlermeldung zeigt, was gesucht wurde.
    """
    path = os.path.expandvars(os.path.expanduser(value))
    if os.path.exists(path):
        return path
    candidates = []
    user = _USER_PATH.match(path)
    if user:
        candidates.append(os.path.join(os.path.expanduser("~"), user.group(1)))
    drive = _DRIVE_PATH.match(path)
    rest = drive.group(1) if drive else (None if os.path.isabs(path) else path)
    if rest:
        candidates.extend(os.path.join(f"{letter}:" + os.sep, rest) for letter in string.ascii_uppercase)
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return path
