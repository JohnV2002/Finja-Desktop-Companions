"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  voice.omni_service
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: Finja Omni-Service -- Bildschirm-Beobachtung als Klasse statt Skript.

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

Finja Omni-Service -- Bildschirm-Beobachtung als Klasse statt Skript.

Adaptiert aus finja-omni-test/live.py (dort ein CLI-Skript mit drei Threads,
hier eine startbare/stoppbare Klasse fuers VPet). Drei Threads, damit
langsames Vision die schnelle OCR NIE blockiert:

  [Producer]  alle TICK s: aktives Fenster -> Dedup (phash)
        |-- ocr_q --> [OCR-Worker]  video->OCR(Subs), ide/other->Titel  (schnell, aktuell)
        '-- latest -> [Vision-Worker]  pro Inhaltstyp im eigenen Tempo (langsam, im Hintergrund)
                        beide -> SQLite (eine Verbindung pro Worker-Thread + db_lock)

REWIND-PRINZIP (wie live.py): jeder Frame traegt seine Aufnahmezeit
(captured_at), Vision-Ergebnisse landen damit in der Timeline beim Moment
des Screenshots -- Vision-Lag wird dadurch harmlos.

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""
import io
import base64
import logging
import queue
import sqlite3
import threading
import time
from contextlib import closing

import mss
import psutil

from exceptions import OmniLifecycleError, OmniObservationError, report_error
from voice import omni_capture as capture
from voice import omni_db as db
from voice import omni_ocr as ocr
from voice import omni_see as see
from voice.omni_log import log

TICK           = 3     # Sekunden zwischen aktiven-Fenster-Checks
PHASH_DUP      = 4
VISION_EVERY   = {"video": 60, "ide": 90, "other": 90}   # Sekunden pro Inhaltstyp
# Untertitel sitzen real nur in den untersten ~10% des Frames (per Screenshot
# verifiziert) -- 0.45 war viel zu grosszuegig und fing z.B. ein Bodycam-
# Wasserzeichen oben rechts mit ein, sobald der komplette Frame mit drin war.
SUB_BAND       = 0.18
OBS_PROCESS_NAMES = ("obs64.exe", "obs32.exe", "obs.exe")


class _CaptureSession:
    def __init__(self):
        self.stop = threading.Event()
        self.ready = threading.Event()
        self.ocr_queue = queue.Queue(maxsize=8)
        self.latest = None
        self.latest_lock = threading.Lock()


class OmniService:
    """`get_vlm_backend()` -> "local"/"openrouter", `get_vision_enabled()` -> bool.

    Guardrails (Privatsphaere): `get_stream_mode()` -> manueller Schalter,
    `get_auto_detect_obs()` -> bei True zaehlt "OBS laeuft" zusaetzlich als
    Stream-Modus, `get_blocklist()` -> Liste von Titel-Stichwoertern, die NUR
    im Stream-Modus geblockt werden (privat/offline bleibt alles frei -- die
    einzige IMMER geltende Ausnahme ist Finjas eigenes Fenster, siehe
    omni_capture.is_own_window). Alle Getter werden pro Tick neu abgefragt --
    Settings-Aenderungen (inkl. Blockliste) greifen sofort, kein Neustart."""

    def __init__(self, get_vlm_backend, get_vision_enabled, get_stream_mode,
                 get_auto_detect_obs, get_blocklist, db_path=None):
        self._get_vlm_backend = get_vlm_backend
        self._get_vision_enabled = get_vision_enabled
        self._get_stream_mode = get_stream_mode
        self._get_auto_detect_obs = get_auto_detect_obs
        self._get_blocklist = get_blocklist
        self._db_path = db_path or db.DB_PATH

        self._db_lock = threading.Lock()
        self._lifecycle_lock = threading.Lock()
        self._enabled = False
        self._session = None

    # --- Lifecycle ---

    def start(self):
        with self._lifecycle_lock:
            self._enabled = True
            if self._session is None:
                self._start_session_locked()

    def stop(self):
        with self._lifecycle_lock:
            self._enabled = False
            if self._session is not None:
                self._session.stop.set()

    def active_session(self):
        with self._lifecycle_lock:
            session = self._session
            if session is None or session.stop.is_set() or not session.ready.is_set():
                return None
            return session

    def status(self):
        with self._lifecycle_lock:
            session = self._session
            if session is None:
                return "stopped"
            if session.stop.is_set():
                return "restarting" if self._enabled else "stopping"
            return "active" if session.ready.is_set() else "starting"

    def _start_session_locked(self):
        session = _CaptureSession()
        self._session = session
        try:
            threading.Thread(target=self._run_session, args=(session,),
                             name="omni-session", daemon=True).start()
        except RuntimeError as cause:
            self._session = None
            self._enabled = False
            report_error(OmniLifecycleError("Omni konnte nicht gestartet werden.", cause=cause))

    def _run_session(self, session):
        workers = []
        try:
            # Das Schema ist fertig, bevor die OCR- und Vision-Threads ihre Verbindungen öffnen.
            if not session.stop.is_set():
                db.get_conn(self._db_path, check_same_thread=False).close()
            for name, work in (("producer", self._producer), ("ocr", self._ocr_worker),
                               ("vision", self._vision_worker)):
                if session.stop.is_set():
                    break
                worker = threading.Thread(target=self._run_worker, args=(session, work),
                                          name=f"omni-{name}", daemon=True)
                worker.start()
                workers.append(worker)
            session.ready.set()
            session.stop.wait()
        except Exception as cause:
            self._stop_failed_session(session)
            report_error(OmniLifecycleError("Omni-Sitzung konnte nicht starten.", cause=cause))
        finally:
            for worker in workers:
                worker.join()
            with self._lifecycle_lock:
                self._session = None
                if self._enabled:
                    self._start_session_locked()

    def _run_worker(self, session, work):
        try:
            work(session)
        except Exception as cause:
            self._stop_failed_session(session)
            report_error(OmniLifecycleError("Omni-Sitzung wurde abgebrochen.", cause=cause))

    def _stop_failed_session(self, session):
        with self._lifecycle_lock:
            if not session.stop.is_set():
                self._enabled = False
                session.stop.set()

    # --- Leichte Lesehelfer fuer den GUI-seitigen Kommentar-Trigger ---

    def peek_last_app(self):
        try:
            with closing(db.get_conn(self._db_path, check_same_thread=False)) as conn:
                row = conn.execute(
                    "SELECT app FROM observations ORDER BY id DESC LIMIT 1").fetchone()
            return row[0] if row else None
        except (OSError, sqlite3.Error) as cause:
            report_error(OmniObservationError("Letzte Beobachtung konnte nicht gelesen werden.",
                                             cause=cause), level=logging.WARNING)
            return None

    def peek_wants_fullscreen(self):
        """True wenn der aktuellste Frame ein Video ist, das NICHT im Vollbild
        laeuft (fuer den 'mach GROSS!'-Nag). Liest aus dem In-Memory-
        Producer-Stand, kein DB-Roundtrip noetig."""
        session = self.active_session()
        if session is None:
            return False
        with session.latest_lock:
            grab = session.latest
        return bool(grab and grab.get("wants_fullscreen"))

    def get_context(self, seconds):
        try:
            with closing(db.get_conn(self._db_path, check_same_thread=False)) as conn:
                return db.build_context(conn, seconds=seconds)
        except (OSError, sqlite3.Error) as cause:
            report_error(OmniObservationError("Beobachtungsverlauf konnte nicht gelesen werden.",
                                             cause=cause), level=logging.WARNING)
            return None

    # --- Interna ---

    def _obs_running(self):
        try:
            return any((p.info["name"] or "").lower() in OBS_PROCESS_NAMES
                       for p in psutil.process_iter(["name"]))
        except (OSError, psutil.Error) as cause:
            report_error(OmniObservationError("OBS-Erkennung fehlgeschlagen.", cause=cause),
                         level=logging.WARNING)
            return False

    def effective_stream_mode(self):
        """True wenn Stream-Modus manuell an ODER OBS laeuft (Auto-Erkennung
        an) -- oeffentlich, weil auch andere Systeme (z.B. Brain-Plugins mit
        eigener Stimmung im Stream) daran haengen, nicht nur die
        Omni-Blockliste."""
        return bool(self._get_stream_mode() or (
            self._get_auto_detect_obs() and self._obs_running()))

    def _is_blocked(self, title):
        """Nur relevant im Stream-Modus -- privat/offline ist die Blockliste
        komplett wirkungslos."""
        if not self.effective_stream_mode():
            return False
        blocklist = self._get_blocklist() or []
        t = (title or "").lower()
        return any(kw.strip().lower() in t for kw in blocklist if kw and kw.strip())

    def _do_vision(self, b64):
        if self._get_vlm_backend() == "openrouter":
            return see.see_openrouter(b64)
        return see.see_local(b64)

    def _warmup_ocr(self):
        from PIL import Image
        dummy = Image.new("RGB", (64, 64))
        try:
            ocr.read_text(dummy)
            log("OCR", "Warmup fertig, bereit.")
        except Exception as cause:
            report_error(OmniObservationError("OCR konnte nicht vorbereitet werden.", cause=cause),
                         level=logging.WARNING)

    def _warmup_vision(self):
        from PIL import Image
        try:
            buf = io.BytesIO()
            Image.new("RGB", (64, 64)).save(buf, format="PNG")
            self._do_vision(base64.b64encode(buf.getvalue()).decode())
            log("VISION", f"Warmup fertig, bereit (backend={self._get_vlm_backend()}).")
        except Exception as cause:
            report_error(OmniObservationError("Vision konnte nicht vorbereitet werden.", cause=cause),
                         level=logging.WARNING)

    def _save(self, session, conn, grab, text, vision):
        with self._db_lock:
            if session.stop.is_set() or self._is_blocked(grab["title"]):
                return
            db.insert(conn, {
                "ts": grab["captured_at"],
                "content": grab["content"], "app": grab["app"],
                "window_title": grab["title"], "text": text, "vision": vision,
                "phash": grab["phash"],
                "fullscreen": 1 if grab["fullscreen"] else 0,
                "wants_fullscreen": 1 if grab["wants_fullscreen"] else 0,
            })

    def _producer(self, session):
        last_phash = None
        with mss.mss() as sct:
            while not session.stop.is_set():
                try:
                    grab = capture.grab_active(sct)
                except Exception as cause:
                    report_error(OmniObservationError("Bildschirmaufnahme fehlgeschlagen.", cause=cause),
                                 level=logging.WARNING)
                    session.stop.wait(TICK)
                    continue

                if grab.get("is_own_window"):
                    # Finjas eigenes Fenster ist kurz aktiv (Klick/Menue) --
                    # nicht sich selbst zusehen, letzten echten Inhalt behalten.
                    session.stop.wait(TICK)
                    continue

                if self._is_blocked(grab["title"]):
                    log("GUARDRAIL", f"Blockiert (Stream-Modus): {grab['app']}")
                    session.stop.wait(TICK)
                    continue

                ph = db.phash(grab["image"])
                if last_phash and db.hamming(ph, last_phash) <= PHASH_DUP:
                    session.stop.wait(TICK)
                    continue
                last_phash = ph
                grab["phash"] = ph
                grab["captured_at"] = time.strftime("%Y-%m-%d %H:%M:%S")

                with session.latest_lock:
                    session.latest = grab
                try:
                    session.ocr_queue.put_nowait(grab)
                except queue.Full:
                    try:
                        session.ocr_queue.get_nowait()
                    except queue.Empty:
                        # Der OCR-Worker hat den frei gewordenen Platz bereits geschaffen.
                        session.ocr_queue.put_nowait(grab)
                    else:
                        session.ocr_queue.task_done()
                        session.ocr_queue.put_nowait(grab)
                session.stop.wait(TICK)

    def _ocr_worker(self, session):
        self._warmup_ocr()
        with closing(db.get_conn(self._db_path, check_same_thread=False)) as conn:
            self._process_ocr(session, conn)

    def _process_ocr(self, session, conn):
        while not session.stop.is_set():
            try:
                grab = session.ocr_queue.get(timeout=0.25)
            except queue.Empty:
                continue
            session.ocr_queue.task_done()
            if session.stop.is_set() or self._is_blocked(grab["title"]):
                continue
            content = grab["content"]
            text = ""
            # Downscale nur bei Vollbild/maximiert (grab["fullscreen"] --
            # Fensterregion deckt praktisch den ganzen Monitor ab). Ein normal
            # grosses Fenster ist eh schon klein genug fuers Tempo, da lohnt
            # sich der Praezisionsverlust vom Downscale nicht (Grundsatz:
            # "wir muessen nicht immer downscalen").
            downscale = grab["fullscreen"]
            try:
                if content == "video":
                    # Immer auf den unteren Streifen croppen -- NICHT nur bei
                    # erkanntem OS-Vollbild: ein maximiertes (aber nicht echtes
                    # Player-Vollbild-)Fenster hat 'fullscreen=False', obwohl das
                    # Video praktisch randlos sitzt. Ohne Band liest OCR den
                    # KOMPLETTEN Frame und faengt z.B. Wasserzeichen/Overlays oben
                    # mit ein (siehe Bodycam-"AXON"-Beispiel).
                    text = ocr.read_text(grab["image"], band=SUB_BAND, downscale=downscale)
                else:
                    # ide/other: ganzes Fenster OCRen (echte Inhalte statt nur
                    # Fenstertitel) -- Downscale nur wenn maximiert/Vollbild,
                    # benchmarked ~2.4s bei QHD downscaled vs. ~3s nativ mit
                    # 4 Threads, das war der urspruengliche Grund fuers
                    # Abschalten hier.
                    text = ocr.read_text(grab["image"], downscale=downscale)
            except Exception as cause:
                report_error(OmniObservationError("OCR fehlgeschlagen.", cause=cause),
                             level=logging.WARNING)
                continue
            self._save(session, conn, grab, text, "")
            nag = " [will Vollbild]" if grab["wants_fullscreen"] else ""
            out = f"{content:5}{nag} {grab['app'][:20]}"
            if text:
                out += f"  | {text[:200]}"
            log("OCR", out)

    def _vision_worker(self, session):
        if self._get_vision_enabled() and not session.stop.is_set():
            self._warmup_vision()
        with closing(db.get_conn(self._db_path, check_same_thread=False)) as conn:
            self._process_vision(session, conn)

    def _process_vision(self, session, conn):
        last = {"video": 0.0, "ide": 0.0, "other": 0.0}
        while not session.stop.is_set():
            if self._get_vision_enabled():
                with session.latest_lock:
                    grab = session.latest
                if grab and not self._is_blocked(grab["title"]):
                    content = grab["content"]
                    interval = VISION_EVERY.get(content)
                    now = time.time()
                    if interval and now - last.get(content, 0) >= interval:
                        desc = None
                        try:
                            b64 = see.prep_image(grab["image"], content, grab["fullscreen"])
                            if (not session.stop.is_set() and self._get_vision_enabled()
                                    and not self._is_blocked(grab["title"])):
                                desc = self._do_vision(b64)
                        except Exception as cause:
                            report_error(OmniObservationError("Vision fehlgeschlagen.", cause=cause),
                                         level=logging.WARNING)
                        last[content] = now
                        if desc and not session.stop.is_set() and self._get_vision_enabled():
                            self._save(session, conn, grab, "", desc)
                            cap = grab["captured_at"].split(" ")[-1]
                            log("VISION", f"[{content} @{cap}] {desc[:120]}")
            session.stop.wait(2)
