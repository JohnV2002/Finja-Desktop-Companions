"""
======================================================================
         Finja Desktop Companions
======================================================================

  Project: Finja Desktop Companions
  Module:  voice.omni_db
  Author:  J. Apps (JohnV2002 / Sodakiller1)
  Version: 0.10.0
  Description: SQLite-Speicher fuer Finjas Bildschirm-Beobachtungen (Omni Ebene 1+2).

  New in v0.9.0:
    - Erste oeffentliche Version: Ecosystem-Header, Version 0.9.0 einheitlich.

----------------------------------------------------------------------

SQLite-Speicher fuer Finjas Bildschirm-Beobachtungen (Omni Ebene 1+2).

Portiert aus finja-omni-test/db.py + quatsch.py::build_context(). Lokal,
offline, durchsuchbar (FTS5) -- Zeitstempel, App, Fenstertitel, Inhaltstyp,
Perceptual-Hash zum Dedup.

    conn = get_conn()
    if not is_duplicate(conn, ph, last_text):
        insert(conn, {...})
    build_context(conn, seconds=22)   # fuer Finjas spontane Kommentare

----------------------------------------------------------------------

  Copyright (c) 2026 J. Apps
  Licensed under the MIT License

  Made with love by Sodakiller1 (J. Apps / JohnV2002)
  Website: https://jappshome.de
  Support: https://buymeacoffee.com/J.Apps

======================================================================
"""
import sqlite3
from datetime import datetime, timedelta

from PIL import Image

from app_paths import data_path

DB_PATH = data_path("finja_screen.db")


def get_conn(path=DB_PATH, check_same_thread=True):
    # check_same_thread=False fuer die Live-Schleife (mehrere Threads, ein conn).
    conn = sqlite3.connect(path, check_same_thread=check_same_thread)
    conn.execute("PRAGMA busy_timeout=5000")   # warte statt sofort "locked"
    conn.execute("PRAGMA journal_mode=WAL")    # Leser blockieren Schreiber nicht
    conn.execute("""
        CREATE TABLE IF NOT EXISTS observations(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts               TEXT,
            content          TEXT,   -- video / ide / other
            app              TEXT,
            window_title     TEXT,
            text             TEXT,
            vision           TEXT,   -- VLM-Szenenbeschreibung (Ebene 2)
            phash            TEXT,
            fullscreen       INTEGER,
            wants_fullscreen INTEGER
        )""")
    # Migration: vision-Spalte nachruesten falls DB aelter ist
    cols = [r[1] for r in conn.execute("PRAGMA table_info(observations)")]
    if "vision" not in cols:
        conn.execute("ALTER TABLE observations ADD COLUMN vision TEXT")
    # Volltextsuche ueber Text + Titel, synchron via Trigger
    conn.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS obs_fts USING fts5(
            text, window_title, content,
            content='observations', content_rowid='id')""")
    conn.executescript("""
        CREATE TRIGGER IF NOT EXISTS obs_ai AFTER INSERT ON observations BEGIN
          INSERT INTO obs_fts(rowid, text, window_title, content)
          VALUES (new.id, new.text, new.window_title, new.content);
        END;""")
    # Index auf ts -> Zeitfenster-Abfragen bleiben schnell egal wie gross die DB
    conn.execute("CREATE INDEX IF NOT EXISTS idx_obs_ts ON observations(ts)")
    conn.commit()
    return conn


def prune(conn, keep_days=30, vacuum=False):
    """Loescht Beobachtungen aelter als keep_days (alte Screen-Logs = nutzlos).
    Haelt die DB schlank UND relevant. vacuum=True gibt Plattenplatz frei."""
    cutoff = (datetime.now() - timedelta(days=keep_days)).strftime("%Y-%m-%d %H:%M:%S")
    cur = conn.execute("DELETE FROM observations WHERE ts < ?", (cutoff,))
    # FTS aufraeumen (external-content -> per Trigger nicht auto-geloescht)
    conn.execute("INSERT INTO obs_fts(obs_fts) VALUES('rebuild')")
    conn.commit()
    if vacuum:
        conn.execute("VACUUM")
    return cur.rowcount


# ---------- Perceptual Hash (aHash 8x8) fuer Dedup ----------
def phash(image_or_path):
    """64-bit Average-Hash als Hex-String. Nimmt Pfad ODER PIL-Image
    (Letzteres fuer Dedup VOR dem Speichern in der Live-Schleife)."""
    img = image_or_path if isinstance(image_or_path, Image.Image) else Image.open(image_or_path)
    img = img.convert("L").resize((8, 8))
    px = list(img.getdata())
    avg = sum(px) / len(px)
    bits = 0
    for p in px:
        bits = (bits << 1) | (1 if p > avg else 0)
    return f"{bits:016x}"


def hamming(a, b):
    if not a or not b:
        return 64
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def is_duplicate(conn, new_phash, new_text, phash_thresh=4):
    """Dup wenn: Bild quasi identisch (phash) ODER gleicher Text wie letzter Eintrag.

    Fuer statische Screens (IDE/lesen) greift der phash, fuer Untertitel
    der Text-Vergleich (Video bewegt sich, aber Sub bleibt -> nicht doppelt speichern).
    """
    row = conn.execute(
        "SELECT phash, text FROM observations ORDER BY id DESC LIMIT 1"
    ).fetchone()
    if not row:
        return False
    last_phash, last_text = row
    if hamming(new_phash, last_phash) <= phash_thresh:
        return True
    if new_text and new_text == last_text:
        return True
    return False


def insert(conn, row):
    row = {"vision": "", **row}   # vision optional (Ebene 2 nicht immer da)
    conn.execute("""
        INSERT INTO observations
        (ts, content, app, window_title, text, vision, phash,
         fullscreen, wants_fullscreen)
        VALUES (:ts, :content, :app, :window_title, :text, :vision, :phash,
                :fullscreen, :wants_fullscreen)""", row)
    conn.commit()


def _fts_prefix(query):
    """Macht aus 'Bibliothek anime' -> '"Bibliothek"* OR "anime"*' fuer
    Praefix-Suche (wichtig bei dt. Komposita: Bibliotheks-dienst etc.)."""
    import re
    words = re.findall(r"\w+", query, flags=re.UNICODE)
    if not words:
        return query
    return " OR ".join(f'"{w}"*' for w in words)


def search(conn, query, limit=20, prefix=True):
    """Volltextsuche -> Liste von (ts, content, window_title, text).

    prefix=True: Praefix-/Teilwort-Suche (Bibliothek findet Bibliotheksdienst).
    """
    match = _fts_prefix(query) if prefix else query
    rows = conn.execute("""
        SELECT o.ts, o.content, o.window_title, o.text
        FROM obs_fts f JOIN observations o ON o.id = f.rowid
        WHERE obs_fts MATCH ?
        ORDER BY o.id DESC LIMIT ?""", (match, limit)).fetchall()
    return rows


def stats(conn):
    total = conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
    by_content = conn.execute(
        "SELECT content, COUNT(*) FROM observations GROUP BY content").fetchall()
    return total, dict(by_content)


def build_context(conn, minutes=5, since=None, seconds=None):
    """Baut aus der Timeline (Vision+OCR) einen lesbaren Bildschirm-Kontext
    fuer Finjas spontane Kommentare (portiert aus quatsch.py).

    seconds = nur die letzten X Sekunden (FRISCH, gegen Lag-Gefuehl).
    since = Zeitstempel: alles danach. Sonst die letzten `minutes` Minuten.
    """
    if since:
        rows = conn.execute(
            "SELECT ts, content, app, window_title, text, vision, fullscreen "
            "FROM observations WHERE ts > ? ORDER BY ts", (since,)).fetchall()
    else:
        delta = timedelta(seconds=seconds) if seconds else timedelta(minutes=minutes)
        cutoff = (datetime.now() - delta).strftime("%Y-%m-%d %H:%M:%S")
        rows = conn.execute(
            "SELECT ts, content, app, window_title, text, vision, fullscreen "
            "FROM observations WHERE ts >= ? ORDER BY ts", (cutoff,)).fetchall()
    if not rows:
        return None

    lines = []
    last_text = None
    cur_app = None
    for ts, content, app, title, text, vision, fullscreen in rows:
        t = ts.split(" ")[1][:5]   # HH:MM
        # App-Wechsel markieren
        if app != cur_app:
            label = title if content != "video" else f"Video: {title}"
            lines.append(f"\n[{t}] {label}")
            cur_app = app
        if vision:
            lines.append(f"   (gesehen) {vision.strip()}")
        # OCR nur wenn verlaesslich: Fenster-Video = verrauscht -> weglassen
        reliable = not (content == "video" and not fullscreen)
        if (reliable and text and len(text.strip()) >= 3
                and text != last_text and not text.startswith("[")):
            lines.append(f"   (gelesen) \"{text.strip()}\"")
            last_text = text
    return "\n".join(lines).strip()
