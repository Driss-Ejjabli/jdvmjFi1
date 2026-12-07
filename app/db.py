import sqlite3, os
from datetime import datetime, timezone
from flask import current_app, g
from werkzeug.security import generate_password_hash

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, name TEXT,
  pass_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'worker',
  must_change INTEGER NOT NULL DEFAULT 0, lang TEXT DEFAULT 'ar', theme TEXT DEFAULT 'dark',
  agent_token TEXT, device_id TEXT, daily_limit INTEGER DEFAULT 0, created_at TEXT);
CREATE TABLE IF NOT EXISTS accounts(
  id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, provider TEXT DEFAULT 'gmail',
  account_password TEXT, totp_secret TEXT, proxy TEXT,
  stage INTEGER NOT NULL DEFAULT 1, stage_state TEXT NOT NULL DEFAULT 'ready',
  due_at TEXT, claimed_by INTEGER, claimed_at TEXT, assigned_to INTEGER,
  open_requested INTEGER DEFAULT 0, notes TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS task_progress(
  id INTEGER PRIMARY KEY, cycle_id INTEGER, account_id INTEGER, stage INTEGER,
  task_key TEXT, done INTEGER DEFAULT 0, done_at TEXT, worker_id INTEGER);
CREATE TABLE IF NOT EXISTS stage_log(
  id INTEGER PRIMARY KEY, account_id INTEGER, worker_id INTEGER, stage INTEGER,
  started_at TEXT, finished_at TEXT, flagged INTEGER DEFAULT 0, flag_reason TEXT);
CREATE TABLE IF NOT EXISTS tracking_events(
  id INTEGER PRIMARY KEY, cycle_id INTEGER, account_id INTEGER, worker_id INTEGER,
  evidence TEXT, host TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS activity(
  id INTEGER PRIMARY KEY, user_id INTEGER, action TEXT, detail TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS issues(
  id INTEGER PRIMARY KEY, account_id INTEGER, worker_id INTEGER, note TEXT,
  resolved INTEGER DEFAULT 0, at TEXT);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS access_log(
  id INTEGER PRIMARY KEY, worker_id INTEGER, account_id INTEGER,
  device_id TEXT, ip TEXT, at TEXT);
CREATE INDEX IF NOT EXISTS ix_acc_queue ON accounts(assigned_to, stage_state, due_at);
CREATE INDEX IF NOT EXISTS ix_ev ON tracking_events(cycle_id);
"""


def now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def connect():
    con = sqlite3.connect(current_app.config["DB_PATH"], timeout=20, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA busy_timeout=15000")
    return con


def init_app(app):
    path = os.environ.get("SEEDOPS_DB") or os.path.join(app.instance_path, "seedops.db")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    app.config["DB_PATH"] = path
    first = not os.path.exists(path)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    con.commit()
    migrate(con)
    if first or con.execute("SELECT COUNT(*) c FROM users").fetchone()[0] == 0:
        con.execute(
            "INSERT INTO users(username,name,pass_hash,role,must_change) VALUES(?,?,?,?,1)",
            ("manager", "Manager", generate_password_hash("ChangeMe!2026"), "manager"),
        )
        con.commit()
    con.close()
    app.teardown_appcontext(close)


def migrate(con):
    want = {
        "users": ["agent_token", "device_id", "daily_limit", "lang", "theme"],
        "accounts": ["open_requested", "notes", "totp_secret", "provider"],
        "stage_log": ["flagged", "flag_reason"],
    }
    for table, cols in want.items():
        have = set(r[1] for r in con.execute("PRAGMA table_info(%s)" % table))
        for c in cols:
            if c not in have:
                try:
                    con.execute("ALTER TABLE %s ADD COLUMN %s TEXT" % (table, c))
                except sqlite3.OperationalError:
                    pass
    con.commit()


def close(exc=None):
    con = g.pop("con", None)
    if con is not None:
        con.close()


def get():
    if "con" not in g:
        g.con = connect()
    return g.con


def setting(key, default=None):
    row = get().execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key, value):
    get().execute(
        "INSERT INTO settings(key,value) VALUES(?,?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
    get().commit()


def log(user_id, action, detail=""):
    get().execute("INSERT INTO activity(user_id,action,detail,at) VALUES(?,?,?,?)",
                  (user_id, action, detail, now()))
    get().commit()
