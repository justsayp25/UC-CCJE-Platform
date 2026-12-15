"""SQLite storage. One file (data/ccje.db), no database server needed."""
import json
import os
import shutil
import sqlite3
import uuid
import datetime as dt

import sys
ROOT = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def _pick_data_dir():
    """data/ next to the program. If that spot is read-only (e.g. C:\\Program Files), use the user's own folder."""
    forced = os.environ.get("CCJE_DATA_DIR")
    if forced:
        os.makedirs(forced, exist_ok=True)
        return forced
    d = os.path.join(ROOT, "data")
    try:
        os.makedirs(d, exist_ok=True)
        probe = os.path.join(d, ".write-test")
        open(probe, "w").close()
        os.remove(probe)
        return d
    except OSError:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        d = os.path.join(base, "CCJE-Research-Platform", "data")
        os.makedirs(d, exist_ok=True)
        return d


DATA_DIR = _pick_data_dir()
DB_PATH = os.path.join(DATA_DIR, "ccje.db")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
FILES_DIR = os.path.join(DATA_DIR, "files")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS meta    (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS users   (username TEXT PRIMARY KEY, display_name TEXT, pw_hash TEXT,
    role TEXT DEFAULT 'user', must_change INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS signups (username TEXT PRIMARY KEY, display_name TEXT, pw_hash TEXT, requested_at TEXT);
CREATE TABLE IF NOT EXISTS records (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, data TEXT NOT NULL,
    updated_at TEXT, updated_by TEXT, deleted INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS idx_records_kind ON records(kind, deleted);
CREATE TABLE IF NOT EXISTS files (
    id TEXT PRIMARY KEY, record_id TEXT NOT NULL, kind TEXT, name TEXT, size INTEGER,
    uploaded_at TEXT, uploaded_by TEXT, deleted INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS idx_files_rec ON files(record_id, deleted);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, username TEXT,
    action TEXT, kind TEXT, record_id TEXT, summary TEXT, detail TEXT);
"""


def now():
    return dt.datetime.now().replace(microsecond=0).isoformat(sep=" ")


def connect():
    os.makedirs(DATA_DIR, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA_SQL)
    _migrate(con)
    return con


def _migrate(con):
    """Upgrade databases made before roles existed. The earliest account becomes the admin."""
    cols = {r["name"] for r in con.execute("PRAGMA table_info(users)")}
    changed = False
    if "role" not in cols:
        con.execute("ALTER TABLE users ADD COLUMN role TEXT DEFAULT 'user'"); changed = True
    if "must_change" not in cols:
        con.execute("ALTER TABLE users ADD COLUMN must_change INTEGER DEFAULT 0"); changed = True
    if con.execute("SELECT COUNT(*) c FROM users WHERE role='admin'").fetchone()["c"] == 0 and \
       con.execute("SELECT COUNT(*) c FROM users").fetchone()["c"] > 0:
        con.execute("UPDATE users SET role='admin' WHERE rowid=(SELECT MIN(rowid) FROM users)"); changed = True
    if changed:
        con.commit()


def backup(tag="auto"):
    """Copy the database file into data/backups/. Keeps the 30 newest."""
    if not os.path.exists(DB_PATH):
        return None
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = os.path.join(BACKUP_DIR, f"ccje-{stamp}-{tag}.db")
    src = sqlite3.connect(DB_PATH)
    dst = sqlite3.connect(dest)
    with dst:
        src.backup(dst)
    src.close(); dst.close()
    files = sorted(os.listdir(BACKUP_DIR))
    for old in files[:-30]:
        os.remove(os.path.join(BACKUP_DIR, old))
    return dest


def get_meta(con, key, default=None):
    row = con.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return json.loads(row["value"]) if row else default


def set_meta(con, key, value):
    con.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, json.dumps(value)))


def row_to_record(row):
    d = json.loads(row["data"])
    d["id"] = row["id"]
    d["_updated_at"] = row["updated_at"]
    d["_updated_by"] = row["updated_by"]
    return d


def new_id():
    return uuid.uuid4().hex[:12]


def log(con, username, action, kind, record_id, summary, detail=None):
    con.execute("INSERT INTO audit(ts,username,action,kind,record_id,summary,detail) VALUES(?,?,?,?,?,?,?)",
                (now(), username, action, kind, record_id, summary, json.dumps(detail) if detail else None))
