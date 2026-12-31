"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  tests.run_tests
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Alle Tests laufen lassen und zusammenfassen.

  New in v0.10.0:
    - Zeitlimit pro Test per FINJA_TEST_TIMEOUT einstellbar (CI mit Software-OpenGL ist langsamer).
    - --only-3d: nur die 3D-Ablaeufe (eigener CI-Job mit Software-OpenGL).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Alle Tests laufen lassen und zusammenfassen.

    python tests/run_tests.py            # alle (3D-Tests brauchen OpenGL, kein Pet-Fenster)
    python tests/run_tests.py --quick    # ohne die 3D-Ablaeufe (Intro, Szenen, Reaktionen, Fliegen, Essen)
    python tests/run_tests.py mods texts # nur diese (Name ohne test_ und .py)
    python tests/run_tests.py -v         # volle Ausgabe jedes Tests

Jeder Test laeuft als eigener Prozess mit demselben Python. Der Datenordner liegt in einem Temp-Ordner, der danach
geloescht wird. Exit-Code 1, wenn ein Test fehlschlaegt.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""

import argparse
import glob
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SLOW_3D = {"arms", "ball_intro", "bored", "bubbles", "eating", "flying", "heart", "hug_knees", "look_around", "newyear",
           "pinch", "reactions", "say_serious", "scenes", "sit", "smooth", "work_art", "work_game", "work_props",
           "work_rope", "working"}
TIMEOUT_S = int(os.environ.get("FINJA_TEST_TIMEOUT", "300"))


def _name(path):
    return os.path.basename(path)[len("test_"):-len(".py")]


def _run(path, env):
    start = time.monotonic()
    try:
        proc = subprocess.run([sys.executable, path], cwd=ROOT, env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=TIMEOUT_S)
        ok, out = proc.returncode == 0, proc.stdout + proc.stderr
    except subprocess.TimeoutExpired as expired:
        ok, out = False, f"{expired.stdout or ''}\nABBRUCH: laenger als {TIMEOUT_S} s"
    return _name(path), ok, out, time.monotonic() - start


def main(argv=None):
    parser = argparse.ArgumentParser(description="Alle Tests laufen lassen und zusammenfassen.")
    parser.add_argument("names", nargs="*", help="nur diese Tests")
    parser.add_argument("--quick", action="store_true", help="ohne die 3D-Ablaeufe")
    parser.add_argument("--only-3d", action="store_true", help="nur die 3D-Ablaeufe")
    parser.add_argument("-v", "--verbose", action="store_true", help="volle Ausgabe")
    parser.add_argument("-j", "--jobs", type=int, default=4, help="so viele Tests gleichzeitig")
    args = parser.parse_args(argv)

    paths = sorted(glob.glob(os.path.join(HERE, "test_*.py")))
    if args.names:
        unknown = set(args.names) - {_name(p) for p in paths}
        if unknown:
            print("Unbekannte Tests:", ", ".join(sorted(unknown)))
            return 2
        paths = [p for p in paths if _name(p) in args.names]
    if args.quick:
        paths = [p for p in paths if _name(p) not in SLOW_3D]
    if args.only_3d:
        paths = [p for p in paths if _name(p) in SLOW_3D]

    data_dir = tempfile.mkdtemp(prefix="finja_vpet_tests_")
    env = dict(os.environ, FINJA_VPET_DATA_DIR=data_dir, PYTHONIOENCODING="utf-8")
    start = time.monotonic()
    try:
        with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
            results = list(pool.map(lambda p: _run(p, env), paths))
    finally:
        shutil.rmtree(data_dir, ignore_errors=True)

    failed = []
    for name, ok, out, seconds in results:
        print(f"{'OK  ' if ok else 'FAIL'}  {name:<12} {seconds:5.1f} s")
        if args.verbose:
            print(out)
        elif not ok:
            failed_lines = [line for line in out.splitlines() if line.startswith("FAIL")]
            tail = out.strip().splitlines()[-15:]
            for line in failed_lines or tail:
                print("      " + line)
        if not ok:
            failed.append(name)
    print(f"\n{len(results) - len(failed)}/{len(results)} Tests ok in {time.monotonic() - start:.0f} s"
          + (f" -- fehlgeschlagen: {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
