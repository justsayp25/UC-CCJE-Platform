import hmac
import io
import json
import os
import re
import secrets
import time
from collections import Counter, defaultdict
from functools import wraps

import openpyxl
from flask import Flask, Response, g, jsonify, request, send_file, send_from_directory, session, stream_with_context
from werkzeug.security import check_password_hash, generate_password_hash

from . import ai, db
from .schema import QUALITY_FIELDS, SUGGEST_FIELDS, count_people

import sys
STATIC = (os.path.join(sys._MEIPASS, "app", "static") if getattr(sys, "frozen", False)
          else os.path.join(os.path.dirname(os.path.abspath(__file__)), "static"))
app = Flask(__name__, static_folder=STATIC, static_url_path="/static")


def _secret():
    path = os.path.join(db.DATA_DIR, "secret.key")
    os.makedirs(db.DATA_DIR, exist_ok=True)
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    return open(path).read().strip()


app.secret_key = _secret()
app.config.update(MAX_CONTENT_LENGTH=26 * 1024 * 1024, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Strict",
                  SESSION_COOKIE_SECURE=os.environ.get("CCJE_HTTPS") == "1",
                  PERMANENT_SESSION_LIFETIME=60 * 60 * 8)

_fails = defaultdict(list)  # "name|ip" -> timestamps of failed attempts
MIN_PW = 10
USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,31}$")
# Printed in the window that started the platform. Needed to create the first account from another computer.
SETUP_CODE = secrets.token_hex(3)


def _auth(fn, admin=False, allow_must_change=False, multipart=False):
    @wraps(fn)
    def wrap(*a, **kw):
        if "user" not in session:
            return jsonify(error="Not signed in"), 401
        u = db.connect().execute("SELECT username, display_name, role, must_change FROM users WHERE username=?",
                                 (session["user"],)).fetchone()
        if not u:  # account was removed while signed in
            session.clear()
            return jsonify(error="Not signed in"), 401
        g.user = u
        if u["must_change"] and not allow_must_change:
            return jsonify(error="Choose a new password first.", must_change=True), 403
        if admin and u["role"] != "admin":
            return jsonify(error="Only an administrator can do that."), 403
        if request.method in ("POST", "PUT", "DELETE") and not request.is_json and request.content_length and not multipart:
            return jsonify(error="JSON required"), 415
        return fn(*a, **kw)
    return wrap


def login_required(fn):
    return _auth(fn)


def admin_required(fn):
    return _auth(fn, admin=True)


def login_upload(fn):
    return _auth(fn, multipart=True)


def any_signed_in(fn):
    return _auth(fn, allow_must_change=True)


def _too_many(key, limit=5):
    recent = [t for t in _fails[key] if time.time() - t < 600]
    _fails[key] = recent
    return len(recent) >= limit


def _check_password(pw):
    return None if len(pw) >= MIN_PW else f"Password must be at least {MIN_PW} characters."


def _sign_in(row):
    session.clear()
    session.permanent = True
    session["user"] = row["username"]
    session["name"] = row["display_name"] or row["username"]


@app.after_request
def headers(resp):
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"
    return resp


# ---------- pages & auth ----------
@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")


def _local_request():
    """True only when the request really comes from this computer (not through a proxy)."""
    if os.environ.get("CCJE_HTTPS") == "1":  # running behind a proxy/server: always ask for the code
        return False
    return request.remote_addr in ("127.0.0.1", "::1")


@app.get("/api/setup")
def setup_status():
    n = db.connect().execute("SELECT COUNT(*) c FROM users").fetchone()["c"]
    return jsonify(needs_setup=n == 0, needs_code=n == 0 and not _local_request())


@app.post("/api/setup")
def setup():
    """Creates the FIRST account (the administrator). Refuses forever once any account exists."""
    body = request.get_json(silent=True) or {}
    key = "setup|" + (request.remote_addr or "")
    if _too_many(key):
        return jsonify(error="Too many attempts. Wait 10 minutes."), 429
    con = db.connect()
    if con.execute("SELECT COUNT(*) c FROM users").fetchone()["c"] > 0:
        return jsonify(error="Setup is already done. Ask an administrator for an account."), 403
    if not _local_request() and not hmac.compare_digest(str(body.get("code", "")).strip().lower(), SETUP_CODE):
        _fails[key].append(time.time())
        return jsonify(error="Wrong setup code. It is shown in the window where the platform was started."), 403
    username = str(body.get("username", "")).strip().lower()
    name = str(body.get("display_name", "")).strip() or username
    pw = str(body.get("password", ""))
    if not USERNAME_RE.match(username):
        return jsonify(error="Username: 3-32 letters, numbers, dots, dashes or underscores."), 400
    if _check_password(pw):
        return jsonify(error=_check_password(pw)), 400
    con.execute("BEGIN IMMEDIATE")
    if con.execute("SELECT COUNT(*) c FROM users").fetchone()["c"] > 0:  # someone else got there first
        con.rollback()
        return jsonify(error="Setup is already done."), 403
    con.execute("INSERT INTO users(username,display_name,pw_hash,role,must_change) VALUES(?,?,?,'admin',0)",
                (username, name, generate_password_hash(pw)))
    db.log(con, username, "setup", None, None, "First account created (administrator)")
    con.commit()
    _sign_in({"username": username, "display_name": name})
    return jsonify(user=username, name=name, role="admin", must_change=False)


@app.post("/api/login")
def login():
    body = request.get_json(silent=True) or {}
    username = str(body.get("username", "")).strip().lower()
    key = username + "|" + (request.remote_addr or "")
    if _too_many(key):
        return jsonify(error="Too many attempts. Wait 10 minutes."), 429
    con = db.connect()
    row = con.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    if not row:
        pend = con.execute("SELECT pw_hash FROM signups WHERE username=?", (username,)).fetchone()
        if pend and check_password_hash(pend["pw_hash"], str(body.get("password", ""))):
            return jsonify(error="Your account request is waiting for an administrator to approve it.", pending=True), 403
    if not row or not check_password_hash(row["pw_hash"], str(body.get("password", ""))):
        _fails[key].append(time.time())
        db.log(con, username or "?", "login_failed", None, None, "Failed sign-in")
        con.commit()
        return jsonify(error="Wrong username or password"), 401
    _sign_in(row)
    db.log(con, row["username"], "login", None, None, "Signed in")
    con.commit()
    return jsonify(user=row["username"], name=session["name"], role=row["role"], must_change=bool(row["must_change"]),
                   pending=_pending(con) if row["role"] == "admin" else 0)


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


def _pending(con):
    return con.execute("SELECT COUNT(*) c FROM signups").fetchone()["c"]


@app.get("/api/me")
def me():
    if "user" not in session:
        return jsonify(user=None)
    u = db.connect().execute("SELECT username, display_name, role, must_change FROM users WHERE username=?",
                             (session["user"],)).fetchone()
    if not u:
        session.clear()
        return jsonify(user=None)
    return jsonify(user=u["username"], name=u["display_name"] or u["username"], role=u["role"],
                   must_change=bool(u["must_change"]), pending=_pending(db.connect()) if u["role"] == "admin" else 0)


@app.post("/api/me/password")
@any_signed_in
def change_password():
    body = request.get_json(silent=True) or {}
    con = db.connect()
    row = con.execute("SELECT * FROM users WHERE username=?", (g.user["username"],)).fetchone()
    key = "pw|" + row["username"]
    if _too_many(key):
        return jsonify(error="Too many attempts. Wait 10 minutes."), 429
    if not check_password_hash(row["pw_hash"], str(body.get("current", ""))):
        _fails[key].append(time.time())
        return jsonify(error="Current password is wrong."), 400
    new = str(body.get("new", ""))
    if _check_password(new):
        return jsonify(error=_check_password(new)), 400
    if new == str(body.get("current", "")):
        return jsonify(error="Choose a different password from the current one."), 400
    con.execute("UPDATE users SET pw_hash=?, must_change=0 WHERE username=?", (generate_password_hash(new), row["username"]))
    db.log(con, row["username"], "password_changed", None, None, "Changed own password")
    con.commit()
    return jsonify(ok=True)


# ---------- register: anyone can ask for an account, but only an administrator can approve it ----------
MAX_PENDING = 25


@app.post("/api/register")
def register():
    body = request.get_json(silent=True) or {}
    key = "reg|" + (request.remote_addr or "")
    if _too_many(key):
        return jsonify(error="Too many requests from this computer. Try again in a few minutes."), 429
    con = db.connect()
    if con.execute("SELECT COUNT(*) c FROM users").fetchone()["c"] == 0:
        return jsonify(error="No accounts exist yet. Use the first-time setup page."), 409
    username = str(body.get("username", "")).strip().lower()
    name = str(body.get("display_name", "")).strip()[:80] or username
    pw = str(body.get("password", ""))
    if not USERNAME_RE.match(username):
        return jsonify(error="Username: 3-32 letters, numbers, dots, dashes or underscores."), 400
    if _check_password(pw):
        return jsonify(error=_check_password(pw)), 400
    _fails[key].append(time.time())  # every attempt counts, so the form can't be used to spam the admin
    if _pending(con) >= MAX_PENDING:
        return jsonify(error="Too many requests are waiting. Please ask an administrator directly."), 429
    if con.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone() or \
       con.execute("SELECT 1 FROM signups WHERE username=?", (username,)).fetchone():
        return jsonify(error="That username is taken. Pick another one."), 409
    con.execute("INSERT INTO signups(username,display_name,pw_hash,requested_at) VALUES(?,?,?,?)",
                (username, name, generate_password_hash(pw), db.now()))
    db.log(con, username, "signup_requested", None, None, f"Requested an account: {username}")
    con.commit()
    return jsonify(ok=True)


@app.get("/api/signups")
@admin_required
def list_signups():
    rows = db.connect().execute("SELECT username, display_name, requested_at FROM signups ORDER BY requested_at").fetchall()
    return jsonify([dict(r) for r in rows])


@app.post("/api/signups/<username>/approve")
@admin_required
def approve_signup(username):
    con = db.connect()
    row = con.execute("SELECT * FROM signups WHERE username=?", (username,)).fetchone()
    if not row:
        return jsonify(error="Not found"), 404
    con.execute("DELETE FROM signups WHERE username=?", (username,))
    if con.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
        con.commit()
        return jsonify(error="That username already exists."), 409
    con.execute("INSERT INTO users(username,display_name,pw_hash,role,must_change) VALUES(?,?,?,'user',0)",
                (username, row["display_name"], row["pw_hash"]))
    db.log(con, g.user["username"], "signup_approved", None, None, f"Approved account: {username}")
    con.commit()
    return jsonify(ok=True)


@app.post("/api/signups/<username>/reject")
@admin_required
def reject_signup(username):
    con = db.connect()
    if not con.execute("SELECT 1 FROM signups WHERE username=?", (username,)).fetchone():
        return jsonify(error="Not found"), 404
    con.execute("DELETE FROM signups WHERE username=?", (username,))
    db.log(con, g.user["username"], "signup_rejected", None, None, f"Rejected account request: {username}")
    con.commit()
    return jsonify(ok=True)


# ---------- user management (administrators only) ----------
def _admin_count(con):
    return con.execute("SELECT COUNT(*) c FROM users WHERE role='admin'").fetchone()["c"]


@app.get("/api/users")
@admin_required
def list_users():
    rows = db.connect().execute("SELECT username, display_name, role, must_change FROM users ORDER BY rowid").fetchall()
    return jsonify([dict(r) | {"must_change": bool(r["must_change"])} for r in rows])


@app.post("/api/users")
@admin_required
def add_user():
    body = request.get_json(silent=True) or {}
    username = str(body.get("username", "")).strip().lower()
    name = str(body.get("display_name", "")).strip() or username
    pw = str(body.get("password", ""))
    role = "admin" if body.get("role") == "admin" else "user"
    if not USERNAME_RE.match(username):
        return jsonify(error="Username: 3-32 letters, numbers, dots, dashes or underscores."), 400
    if _check_password(pw):
        return jsonify(error=_check_password(pw)), 400
    con = db.connect()
    if con.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
        return jsonify(error="That username is taken."), 409
    con.execute("INSERT INTO users(username,display_name,pw_hash,role,must_change) VALUES(?,?,?,?,1)",
                (username, name, generate_password_hash(pw), role))
    db.log(con, g.user["username"], "user_added", None, None, f"Added {role} account: {username}")
    con.commit()
    return jsonify(ok=True)


@app.put("/api/users/<username>")
@admin_required
def edit_user(username):
    body = request.get_json(silent=True) or {}
    con = db.connect()
    row = con.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    if not row:
        return jsonify(error="Not found"), 404
    if "password" in body:
        if _check_password(str(body["password"])):
            return jsonify(error=_check_password(str(body["password"]))), 400
        con.execute("UPDATE users SET pw_hash=?, must_change=1 WHERE username=?", (generate_password_hash(str(body["password"])), username))
        db.log(con, g.user["username"], "password_reset", None, None, f"Reset password for {username}")
    if body.get("role") in ("admin", "user") and body["role"] != row["role"]:
        if row["role"] == "admin" and _admin_count(con) <= 1:
            con.rollback()
            return jsonify(error="There must be at least one administrator."), 400
        con.execute("UPDATE users SET role=? WHERE username=?", (body["role"], username))
        db.log(con, g.user["username"], "role_changed", None, None, f"{username} is now {body['role']}")
    con.commit()
    return jsonify(ok=True)


@app.delete("/api/users/<username>")
@admin_required
def remove_user(username):
    con = db.connect()
    row = con.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    if not row:
        return jsonify(error="Not found"), 404
    if username == g.user["username"]:
        return jsonify(error="You can't remove your own account."), 400
    if row["role"] == "admin" and _admin_count(con) <= 1:
        return jsonify(error="There must be at least one administrator."), 400
    con.execute("DELETE FROM users WHERE username=?", (username,))
    db.log(con, g.user["username"], "user_removed", None, None, f"Removed account: {username}")
    con.commit()
    return jsonify(ok=True)


# ---------- schema & records ----------
def _schema(con):
    schema = db.get_meta(con, "schema", {})
    for kind, s in schema.items():
        rows = con.execute("SELECT data FROM records WHERE kind=? AND deleted=0", (kind,)).fetchall()
        sugg = {}
        for f in s["fields"]:
            if f["key"] in SUGGEST_FIELDS:
                vals = Counter()
                for r in rows:
                    v = json.loads(r["data"]).get(f["key"])
                    if v:
                        vals[v] += 1
                sugg[f["key"]] = [v for v, _ in vals.most_common()]
        s["suggestions"] = sugg
    return schema


@app.get("/api/schema")
@login_required
def schema():
    con = db.connect()
    return jsonify(_schema(con))


def _clean_incoming(kind, body, con):
    fields = {f["key"]: f for f in db.get_meta(con, "schema", {})[kind]["fields"]}
    out = {}
    for k, v in body.items():
        f = fields.get(k)
        if not f:
            continue
        t = f["type"]
        if t == "people":
            v = [str(x).strip() for x in (v if isinstance(v, list) else str(v or "").split("\n")) if str(x).strip()]
        elif t == "boolean":
            v = bool(v)
        elif t == "number":
            try:
                v = None if v in (None, "") else (float(v) if "." in str(v) else int(v))
            except ValueError:
                v = None
        else:
            v = str(v).strip() if v not in (None, "") else None
        out[k] = v
    return out


@app.get("/api/records/<kind>")
@login_required
def list_records(kind):
    con = db.connect()
    rows = con.execute("SELECT * FROM records WHERE kind=? AND deleted=0", (kind,)).fetchall()
    return jsonify([db.row_to_record(r) for r in rows])


@app.post("/api/records/<kind>")
@login_required
def create_record(kind):
    con = db.connect()
    sch = db.get_meta(con, "schema", {})
    if kind not in sch:
        return jsonify(error="Unknown record type"), 404
    data = _clean_incoming(kind, request.get_json() or {}, con)
    if not data.get(sch[kind]["title_key"]):
        return jsonify(error=f"'{sch[kind]['title_key']}' is required"), 400
    rid = db.new_id()
    data["last_updated"] = db.now()[:10]
    data["updated_by"] = session["name"]
    con.execute("INSERT INTO records(id,kind,data,updated_at,updated_by) VALUES(?,?,?,?,?)",
                (rid, kind, json.dumps(data), db.now(), session["user"]))
    db.log(con, session["user"], "create", kind, rid, f"Added: {str(data.get(sch[kind]['title_key']))[:80]}")
    con.commit()
    return jsonify(id=rid)


@app.put("/api/records/<kind>/<rid>")
@login_required
def update_record(kind, rid):
    con = db.connect()
    sch = db.get_meta(con, "schema", {})
    row = con.execute("SELECT * FROM records WHERE id=? AND kind=? AND deleted=0", (rid, kind)).fetchone()
    if not row:
        return jsonify(error="Not found"), 404
    body = request.get_json() or {}
    old = json.loads(row["data"])
    # Optimistic check: refuse if someone saved since this form was opened.
    if body.get("_updated_at") and body["_updated_at"] != row["updated_at"]:
        return jsonify(error=f"This record was changed by {row['updated_by']} at {row['updated_at']}. Reload and try again."), 409
    new = _clean_incoming(kind, body, con)
    merged = {**old, **new}
    merged["updated_by"] = session["name"]
    merged["last_updated"] = db.now()[:10]
    changes = {k: [old.get(k), merged.get(k)] for k in merged if old.get(k) != merged.get(k) and k not in ("last_updated", "updated_by")}
    if changes:
        con.execute("UPDATE records SET data=?, updated_at=?, updated_by=? WHERE id=?",
                    (json.dumps(merged), db.now(), session["user"], rid))
        db.log(con, session["user"], "update", kind, rid,
               f"Edited: {str(merged.get(sch[kind]['title_key']))[:60]} ({', '.join(changes)[:80]})", changes)
        con.commit()
    return jsonify(ok=True, changed=list(changes))


@app.delete("/api/records/<kind>/<rid>")
@login_required
def delete_record(kind, rid):
    con = db.connect()
    sch = db.get_meta(con, "schema", {})
    row = con.execute("SELECT * FROM records WHERE id=? AND kind=? AND deleted=0", (rid, kind)).fetchone()
    if not row:
        return jsonify(error="Not found"), 404
    con.execute("UPDATE records SET deleted=1, updated_at=?, updated_by=? WHERE id=?", (db.now(), session["user"], rid))
    data = json.loads(row["data"])
    db.log(con, session["user"], "delete", kind, rid, f"Deleted: {str(data.get(sch[kind]['title_key']))[:80]}", data)
    con.commit()
    return jsonify(ok=True)


@app.post("/api/restore/<int:audit_id>")
@login_required
def restore(audit_id):
    con = db.connect()
    a = con.execute("SELECT * FROM audit WHERE id=? AND action='delete'", (audit_id,)).fetchone()
    if not a:
        return jsonify(error="Nothing to restore"), 404
    con.execute("UPDATE records SET deleted=0, updated_at=?, updated_by=? WHERE id=?", (db.now(), session["user"], a["record_id"]))
    db.log(con, session["user"], "restore", a["kind"], a["record_id"], "Restored: " + (a["summary"] or "")[9:])
    con.commit()
    return jsonify(ok=True)


# ---------- overview, quality, audit, export ----------
def _count(rows, key):
    c = Counter((r.get(key) or "Not set") for r in rows)
    return [{"label": k, "count": v} for k, v in sorted(c.items(), key=lambda kv: (kv[0] == "Not set", -kv[1], kv[0]))]


def _all(con, kind):
    return [json.loads(r["data"]) | {"id": r["id"]} for r in
            con.execute("SELECT id,data FROM records WHERE kind=? AND deleted=0", (kind,))]


@app.get("/api/stats")
@login_required
def stats():
    con = db.connect()
    stu, fac = _all(con, "student"), _all(con, "faculty")
    fac_with = [f for f in fac if f.get("full_research_title")]
    done = sum(1 for r in stu + fac_with if r.get("research_status") == "Completed")
    return jsonify(
        counts={k: con.execute("SELECT COUNT(*) c FROM records WHERE kind=? AND deleted=0", (k,)).fetchone()["c"]
                for k in ("student", "faculty", "schedule", "committee", "training", "grants")},
        faculty_with_research=len(fac_with),
        faculty_people=len({f.get("full_name") for f in fac}),
        completed=done,
        with_abstract=sum(1 for r in stu + fac_with if r.get("abstract")),
        with_paper=sum(1 for r in stu + fac_with if r.get("full_paper_link")),
        student_by_year=_count(stu, "academic_year"),
        student_by_status=_count(stu, "research_status"),
        student_by_program=_count(stu, "program"),
        student_by_type=_count(stu, "research_type"),
        student_by_adviser=[r for r in count_people(r.get("adviser_mentor") for r in stu) if r["label"] != "Not set"][:8],
        faculty_by_program=_count(fac_with, "program"),
        faculty_by_status=_count(fac_with, "research_status"),
    )


@app.get("/api/quality")
@login_required
def quality():
    con = db.connect()
    sch = db.get_meta(con, "schema", {})
    out = {}
    for kind, keys in QUALITY_FIELDS.items():
        labels = {f["key"]: f["label"] for f in sch[kind]["fields"]}
        recs = [r for r in _all(con, kind) if r.get("full_research_title")]
        summary = []
        for k in keys:
            miss = sum(1 for r in recs if not r.get(k))
            summary.append({"key": k, "label": labels.get(k, k), "missing": miss})
        items = []
        for r in recs:
            m = [labels.get(k, k) for k in keys if not r.get(k)]
            items.append({"id": r["id"], "title": r["full_research_title"],
                          "who": r.get("full_name") or r.get("research_id") or "", "missing": m})
        items.sort(key=lambda i: -len(i["missing"]))
        out[kind] = {"total": len(recs), "fields": summary, "items": items}
    # duplicate Research IDs are the big structural problem in the source file
    ids = Counter(r.get("research_id") for r in _all(con, "student") if r.get("research_id"))
    out["shared_ids"] = [{"id": k, "count": v} for k, v in ids.most_common() if v > 1]
    return jsonify(out)


@app.get("/api/audit")
@login_required
def audit():
    con = db.connect()
    rows = con.execute("SELECT id,ts,username,action,kind,record_id,summary FROM audit ORDER BY id DESC LIMIT 200").fetchall()
    deleted_ids = {r["record_id"] for r in con.execute("SELECT id AS record_id FROM records WHERE deleted=1")}
    return jsonify([dict(r) | {"can_restore": r["action"] == "delete" and r["record_id"] in deleted_ids} for r in rows])


@app.get("/api/export.xlsx")
@login_required
def export():
    con = db.connect()
    sch = db.get_meta(con, "schema", {})
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for kind, s in sch.items():
        ws = wb.create_sheet(s["label"][:31])
        ws.append([f["label"] for f in s["fields"]])
        for r in _all(con, kind):
            row = []
            for f in s["fields"]:
                v = r.get(f["key"])
                if f["type"] == "people":
                    v = "\n".join(v or [])
                row.append(v)
            ws.append(row)
        for c in ws[1]:
            c.font = openpyxl.styles.Font(bold=True)
        ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    db.log(con, session["user"], "export", None, None, "Exported to Excel")
    con.commit()
    return send_file(buf, as_attachment=True, download_name=f"CCJE-Research-Export-{db.now()[:10]}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ---------- PDF export of a filtered list ----------
def _filter_rows(rows, fields, args):
    keys = {f["key"] for f in fields}
    for k, v in args.items():
        if k in keys and v:
            rows = [r for r in rows if (not r.get(k) if v == "__none" else
                    (", ".join(r[k]) if isinstance(r.get(k), list) else r.get(k)) == v)]
    q = (args.get("q") or "").strip().lower()
    if q:
        rows = [r for r in rows if any(q in (", ".join(map(str, v)) if isinstance(v, list) else str(v)).lower()
                                       for v in r.values() if v not in (None, ""))]
    return rows


def _cell(v, ftype):
    if v in (None, ""):
        return ""
    if isinstance(v, list):
        return ", ".join(map(str, v))
    if ftype == "boolean":
        return "Yes" if v else "No"
    return str(v)


@app.get("/api/export.pdf")
@login_required
def export_pdf():
    from xml.sax.saxutils import escape
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    con = db.connect()
    sch = db.get_meta(con, "schema", {})
    kind = request.args.get("kind", "")
    if kind not in sch:
        return jsonify(error="Unknown record type"), 404
    s = sch[kind]
    fmap = {f["key"]: f for f in s["fields"]}
    cols = [c for c in (request.args.get("cols") or "").split(",") if c in fmap] or list(s["list_columns"])
    cols = cols[:12]
    rows = _filter_rows(_all(con, kind), s["fields"], request.args)
    sk = request.args.get("sort")
    if sk in fmap:
        rows.sort(key=lambda r: _cell(r.get(sk), fmap[sk]["type"]).lower(), reverse=request.args.get("dir") == "-1")

    n = len(cols)
    size = 8 if n <= 6 else 7 if n <= 9 else 6
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=size, leading=size + 2)
    head = ParagraphStyle("h", parent=body, fontName="Helvetica-Bold", textColor=colors.white)
    green = colors.HexColor("#1f5c4a")
    weights = [3 if fmap[c]["type"] == "longtext" else 2 if c == s["title_key"] else 1.3 if fmap[c]["type"] == "people" else 1 for c in cols]
    page = landscape(A4)
    width = page[0] - 20 * mm
    widths = [width * w / sum(weights) for w in weights]
    data = [[Paragraph(escape(fmap[c]["label"]), head) for c in cols]]
    for r in rows:
        data.append([Paragraph(escape(_cell(r.get(c), fmap[c]["type"])[:1500]) or "&nbsp;", body) for c in cols])
    if not rows:
        data.append([Paragraph("No records match these filters.", body)] + [""] * (n - 1))
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), green), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f6f4")]),
                           ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#cfd8d3")),
                           ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    applied = [f"{fmap[k]['label']}: {'Not set' if v == '__none' else v}" for k, v in request.args.items()
               if k in fmap and v and k not in ("cols",)]
    if request.args.get("q"):
        applied.append(f"Search: \u201c{request.args['q']}\u201d")
    sub = ParagraphStyle("s", parent=ss["BodyText"], fontSize=9, textColor=colors.HexColor("#555555"))
    from reportlab.platypus import Image
    lg = os.path.join(STATIC, "crest.png")
    head_tbl = Table([[Image(lg, width=17 * mm, height=17 * mm) if os.path.exists(lg) else "",
                       [Paragraph("University of the Cordilleras", ParagraphStyle("u", parent=ss["BodyText"], fontName="Helvetica-Bold", fontSize=12, leading=14, textColor=green)),
                        Paragraph("College of Criminal Justice Education \u00b7 Research Platform", ParagraphStyle("c", parent=ss["BodyText"], fontSize=9, textColor=colors.HexColor("#555555")))]]],
                     colWidths=[21 * mm, None], hAlign="LEFT")
    head_tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story = [head_tbl,
             Spacer(1, 6),
             Paragraph(f"{escape(s['label'])}", ParagraphStyle("t", parent=ss["Title"], alignment=0, fontSize=16, textColor=green)),
             Paragraph("Filters: " + (escape("; ".join(applied)) if applied else "none (all records)"), sub),
             Paragraph(f"{len(rows)} record{'s' if len(rows) != 1 else ''} \u00b7 prepared by {escape(session['name'])} on {db.now()[:16]}", sub),
             Spacer(1, 6), t]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#777777"))
        canvas.drawString(10 * mm, 6 * mm, "University of the Cordilleras \u00b7 College of Criminal Justice Education \u00b7 Confidential: authorized use only")
        canvas.drawRightString(page[0] - 10 * mm, 6 * mm, f"Page {doc.page}")
        canvas.restoreState()

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=page, leftMargin=10 * mm, rightMargin=10 * mm, topMargin=10 * mm, bottomMargin=14 * mm,
                      title=f"CCJE {s['label']}", author="CCJE Research Platform").build(story, onFirstPage=footer, onLaterPages=footer)
    buf.seek(0)
    db.log(con, session["user"], "export", kind, None, f"Exported PDF: {s['label']} ({len(rows)} records)")
    con.commit()
    return send_file(buf, as_attachment=True, mimetype="application/pdf",
                     download_name=f"CCJE-{s['label'].replace(' ', '-')}-{db.now()[:10]}.pdf")


# ---------- attachments on records ----------
MAX_FILE = 25 * 1024 * 1024
FILE_TYPES = {  # extension -> start-of-file bytes it must have (None = plain text, no check)
    ".pdf": (b"%PDF",), ".docx": (b"PK",), ".xlsx": (b"PK",), ".pptx": (b"PK",),
    ".doc": (b"\xd0\xcf\x11\xe0",), ".xls": (b"\xd0\xcf\x11\xe0",), ".ppt": (b"\xd0\xcf\x11\xe0",),
    ".png": (b"\x89PNG",), ".jpg": (b"\xff\xd8",), ".jpeg": (b"\xff\xd8",), ".txt": None, ".csv": None,
}


def _file_row(r):
    return {"id": r["id"], "name": r["name"], "size": r["size"], "uploaded_at": r["uploaded_at"], "uploaded_by": r["uploaded_by"]}


@app.get("/api/records/<kind>/<rid>/files")
@login_required
def list_files(kind, rid):
    rows = db.connect().execute("SELECT * FROM files WHERE record_id=? AND deleted=0 ORDER BY uploaded_at", (rid,)).fetchall()
    return jsonify([_file_row(r) for r in rows])


@app.post("/api/records/<kind>/<rid>/files")
@login_upload
def upload_file(kind, rid):
    con = db.connect()
    row = con.execute("SELECT data FROM records WHERE id=? AND kind=? AND deleted=0", (rid, kind)).fetchone()
    if not row:
        return jsonify(error="Not found"), 404
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify(error="Choose a file first"), 400
    name = re.sub(r"[\\/\x00-\x1f<>:\"|?*]", "_", os.path.basename(f.filename.replace("\\", "/")))[:120] or "file"
    ext = os.path.splitext(name)[1].lower()
    if ext not in FILE_TYPES:
        return jsonify(error="That file type isn't allowed. Use PDF, Word, Excel, PowerPoint, image, or text files."), 400
    blob = f.read(MAX_FILE + 1)
    if len(blob) > MAX_FILE:
        return jsonify(error="That file is over 25 MB."), 413
    if not blob:
        return jsonify(error="That file is empty."), 400
    magic = FILE_TYPES[ext]
    if magic and not blob.startswith(magic):
        return jsonify(error=f"That doesn't look like a real {ext[1:].upper()} file."), 400
    fid = db.new_id()
    os.makedirs(db.FILES_DIR, exist_ok=True)
    with open(os.path.join(db.FILES_DIR, fid), "wb") as out:
        out.write(blob)
    con.execute("INSERT INTO files(id,record_id,kind,name,size,uploaded_at,uploaded_by) VALUES(?,?,?,?,?,?,?)",
                (fid, rid, kind, name, len(blob), db.now(), session["name"]))
    db.log(con, session["user"], "attach", kind, rid, f"Attached file: {name}")
    con.commit()
    return jsonify(id=fid)


@app.get("/api/files/<fid>")
@login_required
def download_file(fid):
    con = db.connect()
    r = con.execute("SELECT * FROM files WHERE id=? AND deleted=0", (fid,)).fetchone()
    path = os.path.join(db.FILES_DIR, fid)
    if not r or not re.fullmatch(r"[0-9a-f]{12}", fid) or not os.path.exists(path):
        return jsonify(error="Not found"), 404
    db.log(con, session["user"], "download", r["kind"], r["record_id"], f"Downloaded file: {r['name']}")
    con.commit()
    return send_file(path, as_attachment=True, download_name=r["name"], mimetype="application/octet-stream")


@app.delete("/api/files/<fid>")
@login_required
def delete_file(fid):
    con = db.connect()
    r = con.execute("SELECT * FROM files WHERE id=? AND deleted=0", (fid,)).fetchone()
    if not r:
        return jsonify(error="Not found"), 404
    if g.user["role"] != "admin" and r["uploaded_by"] != session["name"]:
        return jsonify(error="Only the person who attached it, or an administrator, can remove it."), 403
    con.execute("UPDATE files SET deleted=1 WHERE id=?", (fid,))  # the file itself stays on disk
    db.log(con, session["user"], "detach", r["kind"], r["record_id"], f"Removed file: {r['name']}")
    con.commit()
    return jsonify(ok=True)


@app.errorhandler(413)
def too_big(e):
    return jsonify(error="That file is over 25 MB."), 413


# ---------- local AI ----------
@app.get("/api/ai/status")
@login_required
def ai_status():
    return jsonify(ai.status())


@app.post("/api/ai/model")
@login_required
def ai_model():
    model = str((request.get_json() or {}).get("model", "")).strip()
    if not model:
        return jsonify(error="No model given"), 400
    ai.save_model(model)
    return jsonify(ai.status())


def _source_info(item):
    r = item["rec"]
    return {"id": item["id"], "kind": item["kind"], "label": ai.KIND_LABEL.get(item["kind"], item["kind"]),
            "title": r.get("full_research_title") or r.get("title") or r.get("task") or r.get("training_title")
                     or r.get("full_name") or "(untitled)",
            "who": r.get("full_name") or r.get("research_id") or ""}


def _stream(sources, messages):
    def gen():
        yield json.dumps({"sources": [_source_info(s) for s in sources]}) + "\n"
        try:
            for chunk in ai.stream_chat(messages):
                yield json.dumps({"t": chunk}) + "\n"
        except (RuntimeError, ValueError) as e:
            yield json.dumps({"error": str(e)}) + "\n"
        yield json.dumps({"done": True}) + "\n"
    return Response(stream_with_context(gen()), mimetype="application/x-ndjson",
                    headers={"X-Accel-Buffering": "no"})


@app.post("/api/ai/ask")
@login_required
def ai_ask():
    body = request.get_json() or {}
    q = str(body.get("question", "")).strip()[:1000]
    if not q:
        return jsonify(error="Type a question"), 400
    con = db.connect()
    items = ai.load_all(con)
    c = ai.clarify(items, q, body.get("history"))
    if c:
        return Response(json.dumps({"clarify": c}) + "\n" + json.dumps({"done": True}) + "\n", mimetype="application/x-ndjson")
    sources = ai.search(items, q)
    db.log(con, session["user"], "ai_ask", None, None, "Asked AI: " + q[:150])
    con.commit()
    return _stream(sources, ai.build_messages(q, sources, items, body.get("history")))


@app.post("/api/ai/summarize/<kind>/<rid>")
@login_required
def ai_summarize(kind, rid):
    con = db.connect()
    row = con.execute("SELECT id, kind, data FROM records WHERE id=? AND kind=? AND deleted=0", (rid, kind)).fetchone()
    if not row:
        return jsonify(error="Not found"), 404
    item = {"id": row["id"], "kind": row["kind"], "rec": json.loads(row["data"])}
    db.log(con, session["user"], "ai_summary", kind, rid, "AI summary: " + _source_info(item)["title"][:100])
    con.commit()
    return _stream([item], ai.summary_messages(item))


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 only on a trusted network")
    ap.add_argument("--port", type=int, default=5000)
    a = ap.parse_args()
    db.connect().close()
    db.backup("startup")
    print(f"CCJE Research Platform running at http://{a.host}:{a.port}")
    app.run(host=a.host, port=a.port, debug=False)


if __name__ == "__main__":
    main()
