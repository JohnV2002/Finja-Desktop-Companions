"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tools.dependency_guard
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Prueft, ob jedes importierte Fremdpaket in requirements*.txt steht (und umgekehrt).

  New in v0.9.0:
    - Neu: laeuft in der CI (Dependency Guard), angelehnt an das Werkzeug im Finja-AI-Ecosystem.

----------------------------------------------------------------------

Prueft, ob jedes importierte Fremdpaket in requirements*.txt steht (und umgekehrt).

    python tools/dependency_guard.py            # Exit 1, wenn ein Import nirgends deklariert ist
    python tools/dependency_guard.py --strict   # auch Exit 1 bei deklarierten, aber unbenutzten Paketen

Gelesen werden alle .py-Dateien ausser vpet_ref/, private/, Build- und Cache-Ordnern. Eigene Module (Dateien und
Pakete im Projekt) und die Standardbibliothek zaehlen nicht. Imports in try/except ImportError gelten als
optional und muessen nicht deklariert sein.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

from __future__ import annotations

import argparse
import ast
import logging
import re
import sys
from pathlib import Path

logger = logging.getLogger("dependency_guard")

SKIP_DIRS = {"vpet_ref", "private", "venv", ".venv", "build", "dist", "cache", "__pycache__", ".git",
             "megalinter-reports", "node_modules"}
# Import-Name -> Paketname auf PyPI, wo die beiden sich unterscheiden
IMPORT_TO_DIST = {
    "PIL": "Pillow",
    "OpenGL": "PyOpenGL",
    "cv2": "opencv-python",
    "dotenv": "python-dotenv",
    "yaml": "PyYAML",
    "win32api": "pywin32",
    "win32con": "pywin32",
    "win32gui": "pywin32",
}
REQ_LINE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


def _norm(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def python_files(root):
    for path in sorted(root.rglob("*.py")):
        if not SKIP_DIRS.intersection(path.relative_to(root).parts):
            yield path


def local_modules(root):
    """Top-Level-Namen, die zum Projekt gehoeren: Dateien und Pakete in jedem Ordner mit .py-Dateien."""
    names = set()
    for path in python_files(root):
        names.add(path.stem)
        names.update(part for part in path.relative_to(root).parts[:-1])
    return names


def _optional_lines(tree):
    """Zeilen von Imports in try-Bloecken, die ImportError/ModuleNotFoundError abfangen."""
    lines = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue
        caught = " ".join(ast.unparse(h.type) for h in node.handlers if h.type is not None)
        if "ImportError" in caught or "ModuleNotFoundError" in caught:
            for inner in node.body:
                lines.update(range(inner.lineno, (inner.end_lineno or inner.lineno) + 1))
    return lines


def imports(root):
    """({Pflicht-Import: erste Datei}, {optionaler Import: erste Datei}) -- ohne relative Imports."""
    found, maybe = {}, {}
    for path in python_files(root):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        optional = _optional_lines(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            else:
                continue
            target = maybe if node.lineno in optional else found
            for name in names:
                target.setdefault(name.split(".")[0], path.relative_to(root).as_posix())
    return found, maybe


def declared(root):
    """Paketnamen aus allen requirements*.txt im Projektordner (normalisiert)."""
    names = set()
    for req in sorted(root.glob("requirements*.txt")):
        for line in req.read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0]
            if line.strip().startswith("-"):
                continue
            match = REQ_LINE.match(line)
            if match:
                names.add(_norm(match.group(1)))
    return names


def check(root, strict=False):
    own = local_modules(root)

    def foreign(found):
        return {_norm(IMPORT_TO_DIST.get(name, name)): (name, where) for name, where in found.items()
                if name not in own and name not in sys.stdlib_module_names and name != "__future__"}

    required, optional = (foreign(found) for found in imports(root))
    wanted = {**optional, **required}
    have = declared(root)
    missing = sorted((dist, name, where) for dist, (name, where) in required.items() if dist not in have)
    unused = sorted(have - set(wanted) - {_norm(n) for n in ("coverage", "PyInstaller")}) if strict else []
    for dist, name, where in missing:
        logger.error("Import '%s' (%s) fehlt in requirements*.txt -- Paket '%s' eintragen", name, where, dist)
    for dist in unused:
        logger.error("'%s' steht in requirements*.txt, wird aber nirgends importiert", dist)
    logger.info("%d Fremdpakete importiert, %d deklariert, %d fehlen%s", len(wanted), len(have), len(missing),
                f", {len(unused)} unbenutzt" if strict else "")
    return 1 if missing or unused else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--strict", action="store_true", help="auch unbenutzte Pakete melden")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    return check(args.root.resolve(), strict=args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
