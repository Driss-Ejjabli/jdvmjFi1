import json, os
from datetime import datetime, timezone, timedelta
from flask import current_app
from . import db
from .db import now
from . import plan as planmod
from .i18n import TASK_LIB

IDLE_MIN = 30


def parse_dt(s):
    try:
        return datetime.fromisoformat(s)
    except Exception:
        return datetime.now(timezone.utc)


def release_idle():
    cut = (datetime.now(timezone.utc) - timedelta(minutes=IDLE_MIN)).replace(microsecond=0).isoformat()
    db.get().execute(
        "UPDATE accounts SET stage_state='ready', claimed_by=NULL, claimed_at=NULL "
        "WHERE stage_state='claimed' AND claimed_at<?", (cut,))
    db.get().commit()


def claim_next(worker_id):
    release_idle()
    con = db.get()
    con.execute("BEGIN IMMEDIATE")
    try:
        row = con.execute(
            "SELECT id FROM accounts WHERE assigned_to=? AND stage_state='ready' "
            "AND (due_at IS NULL OR due_at<=?) ORDER BY due_at, id LIMIT 1",
            (worker_id, now())).fetchone()
        if not row:
            con.execute("COMMIT")
            return None
        cur = con.execute(
            "UPDATE accounts SET stage_state='claimed', claimed_by=?, claimed_at=? "
            "WHERE id=? AND stage_state='ready'", (worker_id, now(), row["id"]))
        if cur.rowcount != 1:
            con.execute("COMMIT")
            return None
        acc = con.execute("SELECT * FROM accounts WHERE id=?", (row["id"],)).fetchone()
        con.execute(
            "INSERT INTO stage_log(account_id,worker_id,stage,started_at) VALUES(?,?,?,?)",
            (acc["id"], worker_id, acc["stage"], now()))
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return acc


def current_cycle(acc):
    return db.get().execute(
        "SELECT * FROM stage_log WHERE account_id=? AND stage=? AND finished_at IS NULL "
        "ORDER BY id DESC LIMIT 1", (acc["id"], acc["stage"])).fetchone()


def worker_account(worker_id):
    return db.get().execute(
        "SELECT * FROM accounts WHERE claimed_by=? AND stage_state='claimed' "
        "ORDER BY claimed_at LIMIT 1", (worker_id,)).fetchone()


def tasks_of(acc):
    plan = planmod.get_plan()
    st = planmod.stage(plan, acc["stage"])
    if not st:
        return []
    done = {r["task_key"]: r for r in db.get().execute(
        "SELECT * FROM task_progress WHERE account_id=? AND stage=?", (acc["id"], acc["stage"]))}
    out = []
    for tk in st["tasks"]:
        if not tk.get("on", 1):
            continue
        d = done.get(tk["key"])
        out.append({"key": tk["key"], "target": tk["target"], "min": tk["min"], "max": tk["max"],
                    "label": TASK_LIB[tk["key"]], "done": bool(d and d["done"]),
                    "needs": TASK_LIB[tk["key"]].get("needs")})
    return out


def toggle_task(acc, key, worker_id, on=True):
    con = db.get()
    row = con.execute("SELECT id FROM task_progress WHERE account_id=? AND stage=? AND task_key=?",
                      (acc["id"], acc["stage"], key)).fetchone()
    if row:
        con.execute("UPDATE task_progress SET done=?, done_at=? WHERE id=?",
                    (1 if on else 0, now(), row["id"]))
    else:
        con.execute("INSERT INTO task_progress(account_id,stage,task_key,done,done_at,worker_id) "
                    "VALUES(?,?,?,?,?,?)", (acc["id"], acc["stage"], key, 1 if on else 0, now(), worker_id))
    con.commit()


def result_dir():
    p = os.path.join(current_app.instance_path, "Tools", "Result")
    os.makedirs(p, exist_ok=True)
    return p


def write_results(acc):
    keys = [r["task_key"] for r in db.get().execute(
        "SELECT task_key FROM task_progress WHERE account_id=? AND stage=? AND done=1",
        (acc["id"], acc["stage"])).fetchall()]
    root = result_dir()
    if "change_password" in keys:
        with open(os.path.join(root, "MAILS_pass_changed.txt"), "a", encoding="utf-8") as f:
            f.write(acc["email"] + "
")
    if "change_recovery" in keys:
        with open(os.path.join(root, "_MAILS.txt"), "a", encoding="utf-8") as f:
            f.write("%s new_recovery_mail:%s
" % (acc["email"], acc["notes"] or ""))


def evidence_seen(cycle_id, ev):
    return db.get().execute(
        "SELECT 1 FROM tracking_events WHERE cycle_id=? AND evidence=? LIMIT 1",
        (cycle_id, ev)).fetchone() is not None


def qa_flags(acc, cycle):
    plan = planmod.get_plan()
    st = planmod.stage(plan, acc["stage"])
    if not st or not cycle:
        return []
    reasons = []
    ticks = db.get().execute(
        "SELECT task_key FROM task_progress WHERE account_id=? AND stage=? AND done=1",
        (acc["id"], acc["stage"])).fetchall()
    for r in ticks:
        ev = (TASK_LIB.get(r["task_key"]) or {}).get("ev")
        if ev and not evidence_seen(cycle["id"], ev):
            reasons.append("missing_trace:%s" % r["task_key"])
    total = sum(t["target"] for t in st["tasks"] if t.get("on", 1)) or 1
    spent = (parse_dt(now()) - parse_dt(cycle["started_at"])).total_seconds() / 60
    if spent < total * 0.35:
        reasons.append("fast_stage")
    return reasons


def confirm(acc, worker_id):
    cycle = current_cycle(acc)
    con = db.get()
    reasons = qa_flags(acc, cycle)
    if cycle:
        con.execute("UPDATE stage_log SET finished_at=?, flagged=?, flag_reason=? WHERE id=?",
                    (now(), 1 if reasons else 0, json.dumps(reasons) if reasons else None, cycle["id"]))
    write_results(acc)
    plan = planmod.get_plan()
    nxt = acc["stage"] + 1
    st = planmod.stage(plan, nxt)
    if st:
        due = (datetime.now(timezone.utc) + timedelta(hours=st["delay"])).replace(microsecond=0).isoformat()
        con.execute("UPDATE accounts SET stage=?, due_at=?, stage_state='ready', claimed_by=NULL, "
                    "claimed_at=NULL, open_requested=0 WHERE id=?", (nxt, due, acc["id"]))
    else:
        con.execute("UPDATE accounts SET stage_state='done', claimed_by=NULL, claimed_at=NULL, "
                    "open_requested=0 WHERE id=?", (acc["id"],))
    con.commit()
    return reasons
