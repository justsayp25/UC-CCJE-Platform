"""Helpers used by run.py: logins and spreadsheet import."""
import json

from werkzeug.security import generate_password_hash

from . import db
from .importer import read_workbook
from .schema import LIST_COLUMNS


def user_count():
    return db.connect().execute("SELECT COUNT(*) c FROM users").fetchone()["c"]


def record_count():
    return db.connect().execute("SELECT COUNT(*) c FROM records WHERE deleted=0").fetchone()["c"]


def save_user(username, display, password, admin=False):
    """Create a login, or reset an existing one's password. The first login ever made is always an admin."""
    con = db.connect()
    role = "admin" if admin or user_count() == 0 else "user"
    con.execute("INSERT INTO users(username,display_name,pw_hash,role,must_change) VALUES(?,?,?,?,0) "
                "ON CONFLICT(username) DO UPDATE SET display_name=excluded.display_name, pw_hash=excluded.pw_hash, "
                "must_change=0, role=CASE WHEN ?=1 THEN 'admin' ELSE users.role END",
                (username.strip().lower(), display, generate_password_hash(password), role, 1 if admin else 0))
    db.log(con, "admin", "user_saved", None, None, f"Login created/updated: {username}")
    con.commit()


def import_workbook(path, replace=False):
    con = db.connect()
    if con.execute("SELECT COUNT(*) c FROM records").fetchone()["c"]:
        if not replace:
            raise RuntimeError("The database already has records. Use: python run.py import FILE --replace")
        db.backup("before-replace")
        con.execute("DELETE FROM records")
    schema, records = read_workbook(path)
    for kind in schema:
        schema[kind]["list_columns"] = LIST_COLUMNS[kind]
    db.set_meta(con, "schema", schema)
    counts = {}
    for kind, recs in records.items():
        for r in recs:
            con.execute("INSERT INTO records(id,kind,data,updated_at,updated_by) VALUES(?,?,?,?,?)",
                        (db.new_id(), kind, json.dumps(r), db.now(), "import"))
        counts[schema[kind]["label"]] = len(recs)
    db.log(con, "import", "import", None, None, f"Imported {sum(counts.values())} records from {path}")
    con.commit()
    return counts
