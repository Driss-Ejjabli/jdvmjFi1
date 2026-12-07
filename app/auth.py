import secrets, functools, time
from flask import session, g, redirect, url_for, request, abort
from werkzeug.security import check_password_hash
from . import db

ATTEMPTS = {}


def throttle_key(user, ip):
    return "%s|%s" % (user, ip)


def throttled(user, ip, limit=5, window=60):
    k = throttle_key(user, ip)
    hits = [h for h in ATTEMPTS.get(k, []) if time.time() - h < window]
    ATTEMPTS[k] = hits
    return len(hits) >= limit


def note_attempt(user, ip):
    ATTEMPTS.setdefault(throttle_key(user, ip), []).append(time.time())


def login_user(form, ip):
    username = form.get("username", "").strip()
    password = form.get("password", "")
    if throttled(username, ip):
        return "throttled"
    row = db.get().execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    if not row or not check_password_hash(row["pass_hash"], password):
        note_attempt(username, ip)
        return "bad_login"
    session.clear()
    session["uid"] = row["id"]
    session["role"] = row["role"]
    session["lang"] = row["lang"] or "ar"
    session["theme"] = row["theme"] or "dark"
    session["csrf"] = secrets.token_hex(16)
    db.log(row["id"], "login", ip)
    return "ok"


def current():
    if "uid" not in session:
        return None
    if "user" not in g:
        g.user = db.get().execute("SELECT * FROM users WHERE id=?", (session["uid"],)).fetchone()
    return g.user


def required(role=None):
    def deco(fn):
        @functools.wraps(fn)
        def wrap(*a, **kw):
            u = current()
            if not u:
                return redirect(url_for("bp.login", next=request.path))
            if u["must_change"] and request.endpoint not in ("bp.setup", "bp.logout"):
                return redirect(url_for("bp.setup"))
            if role and u["role"] != role and u["role"] != "manager":
                abort(404)
            return fn(*a, **kw)
        return wrap
    return deco


def manager_only(fn):
    @functools.wraps(fn)
    def wrap(*a, **kw):
        u = current()
        if not u:
            return redirect(url_for("bp.login"))
        if u["role"] != "manager":
            abort(404)
        if u["must_change"]:
            return redirect(url_for("bp.setup"))
        return fn(*a, **kw)
    return wrap


def attempt_agent_login(username, password, device):
    ip = request.remote_addr or "-"
    if throttled("agent:" + (username or ""), ip):
        return None, None, "throttled"
    row = db.get().execute("SELECT * FROM users WHERE username=? AND role='worker'",
                           (username,)).fetchone()
    if not row or not check_password_hash(row["pass_hash"], password or ""):
        note_attempt("agent:" + (username or ""), ip)
        return None, None, "bad_login"
    if row["device_id"] and row["device_id"] != device:
        return None, None, "device_mismatch"
    tok = row["agent_token"] or secrets.token_urlsafe(32)
    db.get().execute("UPDATE users SET agent_token=?, device_id=? WHERE id=?",
                     (tok, device, row["id"]))
    db.get().commit()
    db.log(row["id"], "agent_login", device)
    return tok, row["name"] or row["username"], row["role"]


def resolve_agent_token():
    tok = request.headers.get("X-Agent-Token", "")
    dev = request.headers.get("X-Device-Id", "")
    if not tok:
        return None, "missing"
    row = db.get().execute("SELECT * FROM users WHERE agent_token=?", (tok,)).fetchone()
    if not row:
        return None, "revoked"
    if dev and row["device_id"] and dev != row["device_id"]:
        return row, "device_mismatch"
    return row, None


def agent_auth(fn):
    @functools.wraps(fn)
    def wrap(*a, **kw):
        user, err = resolve_agent_token()
        if err == "revoked" or not user:
            return {"error": "revoked"}, 401
        if err == "device_mismatch":
            return {"error": "device_mismatch"}, 403
        g.agent = user
        return fn(*a, **kw)
    return wrap
