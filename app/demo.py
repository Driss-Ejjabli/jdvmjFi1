from datetime import datetime, timezone, timedelta
from werkzeug.security import generate_password_hash
from . import db
from .db import now

WORKERS = [("sara.op", "Sara"), ("khalid.op", "Khalid"), ("amine.op", "Amine")]
PROXIES = ["192.0.2.%d:8000", "198.51.100.%d:8000", "203.0.113.%d:8000"]


def load():
    con = db.get()
    ids = []
    for u, n in WORKERS:
        r = con.execute("SELECT id FROM users WHERE username=?", (u,)).fetchone()
        if r:
            ids.append(r["id"])
        else:
            ids.append(con.execute(
                "INSERT INTO users(username,name,pass_hash,role,must_change,created_at) "
                "VALUES(?,?,?,'worker',1,?)",
                (u, n, generate_password_hash("demo12345"), now())).lastrowid)
    for i in range(60):
        stage = (i % 6) + 1
        due = (datetime.now(timezone.utc) - timedelta(hours=i % 5)).replace(microsecond=0).isoformat()
        proxy = PROXIES[i % 3] % (10 + i)
        con.execute(
            "INSERT OR IGNORE INTO accounts(email,provider,account_password,proxy,stage,due_at,"
            "assigned_to,created_at,notes) VALUES(?,?,?,?,?,?,?,?,'demo')",
            ("demo%02d@gmail.com" % (i + 1), "gmail", "DemoPass!23", proxy, stage, due,
             ids[i % len(ids)], now()))
    con.commit()
    db.set_setting("demo", "1")


def remove():
    con = db.get()
    for a in [r["id"] for r in con.execute("SELECT id FROM accounts WHERE notes='demo'")]:
        for tb in ("task_progress", "tracking_events", "stage_log", "issues", "access_log"):
            con.execute("DELETE FROM %s WHERE account_id=?" % tb, (a,))
        con.execute("DELETE FROM accounts WHERE id=?", (a,))
    con.execute("DELETE FROM users WHERE username IN (?,?,?)", tuple(u for u, _ in WORKERS))
    con.commit()
    db.set_setting("demo", "0")
