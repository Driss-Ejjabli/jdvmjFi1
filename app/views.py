import os, secrets, html
from flask import (Blueprint, render_template, request, redirect, url_for, session,
                   jsonify, abort, flash, current_app)
from werkzeug.security import generate_password_hash, check_password_hash
from . import db, auth, service, plan as planmod, sheets, backup, demo, totp
from .db import now
from .i18n import TASK_LIB, task_label

bp = Blueprint("bp", __name__)
UPLOAD = ("contacts.csv", "Filters.xml", "subject.txt", "search.txt", "links.txt")


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def dirs():
    p = os.path.join(current_app.instance_path, "input")
    os.makedirs(p, exist_ok=True)
    return p


def have_files():
    return set(os.listdir(dirs()))


@bp.route("/login", methods=["GET", "POST"])
def login():
    err = None
    if request.method == "POST":
        res = auth.login_user(request.form, request.remote_addr or "-")
        if res == "ok":
            return redirect(url_for("bp.home"))
        err = res
    return render_template("login.html", err=err)


@bp.route("/setup", methods=["GET", "POST"])
@auth.required()
def setup():
    u = auth.current()
    err = None
    if request.method == "POST":
        p1, p2 = request.form.get("password", ""), request.form.get("password2", "")
        if len(p1) < 8:
            err = "short"
        elif p1 != p2:
            err = "mismatch"
        else:
            db.get().execute("UPDATE users SET pass_hash=?, must_change=0 WHERE id=?",
                             (generate_password_hash(p1), u["id"]))
            db.get().commit()
            db.log(u["id"], "password_changed", "self")
            return redirect(url_for("bp.home"))
    return render_template("setup.html", err=err)


@bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("bp.login"))


@bp.route("/lang/<code>")
def lang(code):
    session["lang"] = "en" if code == "en" else "ar"
    if session.get("uid"):
        db.get().execute("UPDATE users SET lang=? WHERE id=?", (session["lang"], session["uid"]))
        db.get().commit()
    return redirect(request.referrer or url_for("bp.home"))


@bp.route("/theme/<name>")
def theme(name):
    session["theme"] = "light" if name == "light" else "dark"
    if session.get("uid"):
        db.get().execute("UPDATE users SET theme=? WHERE id=?", (session["theme"], session["uid"]))
        db.get().commit()
    return redirect(request.referrer or url_for("bp.home"))


@bp.route("/password", methods=["POST"])
@auth.required()
def password():
    u = auth.current()
    if not check_password_hash(u["pass_hash"], request.form.get("old", "")):
        return jsonify(ok=False, error="bad")
    new = request.form.get("new", "")
    if len(new) < 8:
        return jsonify(ok=False, error="short")
    db.get().execute("UPDATE users SET pass_hash=? WHERE id=?",
                     (generate_password_hash(new), u["id"]))
    db.get().commit()
    db.log(u["id"], "password_changed", "self")
    return jsonify(ok=True)


@bp.route("/")
@auth.required()
def home():
    u = auth.current()
    return redirect(url_for("bp.overview") if u["role"] == "manager" else url_for("bp.my_emails"))


@bp.route("/worker")
@auth.required("worker")
def my_emails():
    u = auth.current()
    acc = service.worker_account(u["id"]) or service.claim_next(u["id"])
    acc = acc or service.worker_account(u["id"])
    ctx = {"acc": None}
    if acc:
        tasks = service.tasks_of(acc)
        have = have_files()
        ctx = {
            "acc": acc, "tasks": tasks,
            "all_done": all(t["done"] for t in tasks) and bool(tasks),
            "missing": sorted({t["needs"] for t in tasks if t["needs"] and t["needs"] not in have}),
            "plan_stage": planmod.stage(planmod.get_plan(), acc["stage"]),
        }
    return render_template("worker/my_emails.html", **ctx)


@bp.route("/worker/open/<int:aid>", methods=["POST"])
@auth.required("worker")
def open_account(aid):
    u = auth.current()
    acc = db.get().execute("SELECT * FROM accounts WHERE id=? AND claimed_by=?", (aid, u["id"])).fetchone()
    if not acc:
        abort(404)
    db.get().execute("UPDATE accounts SET open_requested=1 WHERE id=?", (aid,))
    db.get().commit()
    db.log(u["id"], "open_account", acc["email"])
    return jsonify(ok=True)


@bp.route("/worker/task/<int:aid>/<key>", methods=["POST"])
@auth.required("worker")
def toggle(aid, key):
    u = auth.current()
    acc = db.get().execute("SELECT * FROM accounts WHERE id=? AND claimed_by=?", (aid, u["id"])).fetchone()
    if not acc:
        abort(404)
    on = (request.json or {}).get("done", True) if request.is_json else True
    service.toggle_task(acc, key, u["id"], on)
    return jsonify(ok=True)


@bp.route("/worker/confirm/<int:aid>", methods=["POST"])
@auth.required("worker")
def confirm(aid):
    u = auth.current()
    acc = db.get().execute("SELECT * FROM accounts WHERE id=? AND claimed_by=?", (aid, u["id"])).fetchone()
    if not acc:
        abort(404)
    tasks = service.tasks_of(acc)
    if not tasks or not all(t["done"] for t in tasks):
        return jsonify(ok=False, error="tasks")
    reasons = service.confirm(acc, u["id"])
    db.log(u["id"], "confirm_stage", "%s s%s" % (acc["email"], acc["stage"]))
    return jsonify(ok=True, next=url_for("bp.my_emails"), flagged=bool(reasons))


@bp.route("/worker/issue/<int:aid>", methods=["POST"])
@auth.required("worker")
def issue(aid):
    u = auth.current()
    note = (request.json or {}).get("note", "").strip()
    db.get().execute("INSERT INTO issues(account_id,worker_id,note,at) VALUES(?,?,?,?)",
                     (aid, u["id"], note, now()))
    db.get().commit()
    db.log(u["id"], "issue", note)
    return jsonify(ok=True)


@bp.route("/worker/history")
@auth.required("worker")
def history():
    u = auth.current()
    rows = db.get().execute(
        "SELECT l.*, a.email FROM stage_log l JOIN accounts a ON a.id=l.account_id "
        "WHERE l.worker_id=? ORDER BY l.id DESC LIMIT 200", (u["id"],)).fetchall()
    return render_template("worker/history.html", rows=rows)


@bp.route("/overview")
@auth.manager_only
def overview():
    con = db.get()
    total = con.execute("SELECT COUNT(*) c FROM accounts").fetchone()["c"]
    active = con.execute("SELECT COUNT(*) c FROM accounts WHERE stage_state='claimed'").fetchone()["c"]
    plan = planmod.get_plan()
    per_stage = [(s["idx"], s["name"],
                  con.execute("SELECT COUNT(*) c FROM accounts WHERE stage=? AND stage_state!='done'",
                              (s["idx"],)).fetchone()["c"]) for s in plan]
    workers = con.execute(
        "SELECT u.id,u.username,u.name,(SELECT COUNT(*) FROM accounts WHERE claimed_by=u.id) c "
        "FROM users u WHERE u.role='worker' ORDER BY u.username").fetchall()
    recent = con.execute(
        "SELECT a.*, u.username FROM activity a LEFT JOIN users u ON u.id=a.user_id "
        "ORDER BY a.id DESC LIMIT 15").fetchall()
    return render_template("manager/overview.html", total=total, active=active,
                           per_stage=per_stage, workers=workers, recent=recent,
                           flagged=con.execute("SELECT COUNT(*) c FROM stage_log WHERE flagged=1").fetchone()["c"],
                           issues=con.execute("SELECT COUNT(*) c FROM issues WHERE resolved=0").fetchone()["c"],
                           missing=planmod.missing_files(plan, have_files()))


@bp.route("/accounts")
@auth.manager_only
def accounts():
    q = request.args.get("q", "").strip()
    wid = request.args.get("worker", "")
    st = request.args.get("state", "")
    sql = "SELECT a.*, u.username FROM accounts a LEFT JOIN users u ON u.id=a.assigned_to WHERE 1=1"
    args = []
    if q:
        sql += " AND a.email LIKE ?"
        args.append("%" + q + "%")
    if wid:
        sql += " AND a.assigned_to=?"
        args.append(wid)
    if st:
        sql += " AND a.stage_state=?"
        args.append(st)
    sql += " ORDER BY a.id DESC LIMIT 500"
    rows = db.get().execute(sql, args).fetchall()
    workers = db.get().execute("SELECT id,username,name FROM users WHERE role='worker' ORDER BY username").fetchall()
    return render_template("manager/accounts.html", rows=rows, workers=workers, q=q, wid=wid, st=st,
                           plan=planmod.get_plan(), have=have_files())


@bp.route("/accounts/add", methods=["POST"])
@auth.manager_only
def add_accounts():
    made = 0
    con = db.get()
    for line in request.form.get("lines", "").splitlines():
        parts = [p.strip() for p in line.split(",")]
        email = parts[0] if parts else ""
        if "@" not in email:
            continue
        pw = parts[1] if len(parts) > 1 else ""
        proxy = parts[2] if len(parts) > 2 else ""
        sec = parts[3] if len(parts) > 3 else ""
        provider = email.split("@")[1].split(".")[0].lower()
        made += con.execute(
            "INSERT OR IGNORE INTO accounts(email,provider,account_password,proxy,totp_secret,"
            "stage,due_at,created_at) VALUES(?,?,?,?,?,1,?,?)",
            (email, provider, pw, proxy, sec, now(), now())).rowcount
    con.commit()
    db.log(auth.current()["id"], "add_accounts", str(made))
    return redirect(url_for("bp.accounts"))


@bp.route("/accounts/assign", methods=["POST"])
@auth.manager_only
def assign():
    ids = request.form.getlist("ids")
    wid = request.form.get("worker")
    for aid in ids:
        db.get().execute("UPDATE accounts SET assigned_to=? WHERE id=? AND stage_state='ready'", (wid or None, aid))
    db.get().commit()
    db.log(auth.current()["id"], "assign", "%d -> %s" % (len(ids), wid))
    return redirect(request.referrer or url_for("bp.accounts"))


@bp.route("/accounts/proxies", methods=["POST"])
@auth.manager_only
def set_proxies():
    raw = request.form.get("proxies", "").replace(",", chr(10))
    pool = [p.strip() for p in raw.splitlines() if p.strip()]
    mode = request.form.get("mode", "empty")
    overwrite = request.form.get("overwrite") == "1"
    ids = request.form.getlist("ids")
    con = db.get()
    if mode == "selected" and ids:
        marks = ",".join("?" * len(ids))
        rows = con.execute("SELECT id,proxy FROM accounts WHERE id IN (%s)" % marks, ids).fetchall()
    elif mode == "all":
        rows = con.execute("SELECT id,proxy FROM accounts").fetchall()
    else:
        rows = con.execute("SELECT id,proxy FROM accounts WHERE proxy IS NULL OR proxy=''").fetchall()
    changed = 0
    for i, r in enumerate(rows):
        if not pool:
            break
        if r["proxy"] and not overwrite:
            continue
        con.execute("UPDATE accounts SET proxy=? WHERE id=?", (pool[i % len(pool)], r["id"]))
        changed += 1
    con.commit()
    db.log(auth.current()["id"], "set_proxies", "%d accounts (%s)" % (changed, mode))
    return redirect(url_for("bp.accounts"))


@bp.route("/accounts/<int:aid>/view")
@auth.manager_only
def account_view(aid):
    con = db.get()
    acc = con.execute("SELECT a.*, u.username FROM accounts a LEFT JOIN users u ON u.id=a.assigned_to "
                      "WHERE a.id=?", (aid,)).fetchone()
    if not acc:
        abort(404)
    logs = con.execute("SELECT l.*, u.username FROM stage_log l LEFT JOIN users u ON u.id=l.worker_id "
                       "WHERE l.account_id=? ORDER BY l.id DESC", (aid,)).fetchall()
    evs = con.execute("SELECT * FROM tracking_events WHERE account_id=? ORDER BY id DESC LIMIT 100",
                      (aid,)).fetchall()
    res = con.execute("SELECT * FROM task_progress WHERE account_id=? AND done=1 ORDER BY id DESC LIMIT 50",
                      (aid,)).fetchall()
    return render_template("manager/account_detail.html", acc=acc, logs=logs, evs=evs, res=res,
                           plan=planmod.get_plan())


@bp.route("/accounts/<int:aid>/preview")
@auth.manager_only
def account_preview(aid):
    con = db.get()
    acc = con.execute("SELECT * FROM accounts WHERE id=?", (aid,)).fetchone()
    if not acc:
        abort(404)
    st = planmod.stage(planmod.get_plan(), acc["stage"])
    tasks = [task_label(t["key"]) for t in (st["tasks"] if st else []) if t.get("on", 1)]
    rows = "".join("<li>%s</li>" % html.escape(x) for x in tasks)
    body = ("<div class=wrap><div class=sub>Stage %d</div><h2>%s</h2><ul>%s</ul>"
            "<p class=sub>Generated preview. Nothing is fetched from the mailbox.</p></div>"
            % (acc["stage"], html.escape(acc["email"]), rows))
    css = ("body{margin:0;font:14px/1.6 system-ui,sans-serif;background:#12102e;color:#EDEBFF}"
           ".wrap{padding:18px}h2{font-size:17px;margin:0 0 10px}"
           ".sub{color:#A8A4CC;font-size:12px}ul{padding-inline-start:18px;color:#cfcbe8}")
    return ("<!doctype html><meta charset=utf-8><style>%s</style>%s" % (css, body),
            200, {"Content-Type": "text/html; charset=utf-8"})


@bp.route("/accounts/delete", methods=["POST"])
@auth.manager_only
def delete_accounts():
    ids = request.form.getlist("ids")
    for aid in ids:
        for tb in ("task_progress", "tracking_events", "stage_log", "issues", "access_log"):
            db.get().execute("DELETE FROM %s WHERE account_id=?" % tb, (aid,))
        db.get().execute("DELETE FROM accounts WHERE id=?", (aid,))
    db.get().commit()
    db.log(auth.current()["id"], "delete_accounts", str(len(ids)))
    return redirect(url_for("bp.accounts"))


@bp.route("/accounts/export")
@auth.manager_only
def export_accounts():
    rows = [dict(r) for r in db.get().execute(
        "SELECT a.*, u.username worker FROM accounts a LEFT JOIN users u ON u.id=a.assigned_to")]
    for r in rows:
        r["state"] = r["stage_state"]
    return sheets.export("accounts", rows, "accounts")


@bp.route("/accounts/import", methods=["POST"])
@auth.manager_only
def import_accounts():
    rows = sheets.read_upload(request.files["file"])
    con = db.get()
    n = 0
    for r in rows:
        email = r.get("email", "")
        if "@" not in email:
            continue
        wid = con.execute("SELECT id FROM users WHERE username=?", (r.get("worker", ""),)).fetchone()
        wid = wid["id"] if wid else None
        con.execute(
            "INSERT INTO accounts(email,provider,proxy,stage,due_at,assigned_to,created_at) "
            "VALUES(?,?,?,1,?,?,?) ON CONFLICT(email) DO UPDATE SET "
            "proxy=CASE WHEN ?='1' OR proxy IS NULL OR proxy='' THEN excluded.proxy ELSE proxy END, "
            "assigned_to=COALESCE(?,assigned_to)",
            (email, r.get("provider", "gmail"), r.get("proxy", ""), now(), wid, now(),
             "1" if request.form.get("overwrite") == "1" else "0", wid))
        n += 1
    con.commit()
    db.log(auth.current()["id"], "import_accounts", str(n))
    return redirect(url_for("bp.accounts"))


@bp.route("/workers")
@auth.manager_only
def workers():
    rows = db.get().execute(
        "SELECT u.*, (SELECT COUNT(*) FROM accounts WHERE assigned_to=u.id) accs, "
        "(SELECT COUNT(*) FROM stage_log WHERE worker_id=u.id) cycles, "
        "(SELECT COUNT(*) FROM stage_log WHERE worker_id=u.id AND flagged=1) flags "
        "FROM users u WHERE u.role='worker' ORDER BY u.username").fetchall()
    return render_template("manager/workers.html", rows=rows)


@bp.route("/workers/add", methods=["POST"])
@auth.manager_only
def add_worker():
    username = request.form.get("username", "").strip()
    if username:
        db.get().execute(
            "INSERT OR IGNORE INTO users(username,name,pass_hash,role,must_change,created_at) "
            "VALUES(?,?,?,'worker',1,?)",
            (username, request.form.get("name", ""),
             generate_password_hash(request.form.get("password") or "ChangeMe!2026"), now()))
        db.get().commit()
        db.log(auth.current()["id"], "add_worker", username)
    return redirect(url_for("bp.workers"))


@bp.route("/workers/<int:wid>/<action>", methods=["POST"])
@auth.manager_only
def worker_action(wid, action):
    con = db.get()
    if action == "cut_off":
        con.execute("UPDATE users SET agent_token=NULL WHERE id=?", (wid,))
    elif action == "reset_device":
        con.execute("UPDATE users SET agent_token=NULL, device_id=NULL WHERE id=?", (wid,))
    elif action == "limit":
        con.execute("UPDATE users SET daily_limit=? WHERE id=?",
                    (int(request.form.get("limit") or 0), wid))
    elif action == "password":
        con.execute("UPDATE users SET pass_hash=?, must_change=1 WHERE id=?",
                    (generate_password_hash(request.form.get("password") or "ChangeMe!2026"), wid))
    elif action == "delete":
        con.execute("UPDATE accounts SET assigned_to=NULL WHERE assigned_to=?", (wid,))
        con.execute("UPDATE accounts SET claimed_by=NULL, stage_state='ready' WHERE claimed_by=?", (wid,))
        con.execute("DELETE FROM users WHERE id=?", (wid,))
    con.commit()
    db.log(auth.current()["id"], "worker_" + action, str(wid))
    return redirect(url_for("bp.workers"))


@bp.route("/workers/export")
@auth.manager_only
def export_workers():
    rows = [dict(r) for r in db.get().execute("SELECT * FROM users WHERE role='worker'")]
    return sheets.export("workers", rows, "workers")


@bp.route("/workers/import", methods=["POST"])
@auth.manager_only
def import_workers():
    for r in sheets.read_upload(request.files["file"]):
        if not r.get("username"):
            continue
        db.get().execute(
            "INSERT OR IGNORE INTO users(username,name,pass_hash,role,must_change,created_at) "
            "VALUES(?,?,?,'worker',1,?)",
            (r["username"], r.get("name", ""), generate_password_hash(r.get("password") or "ChangeMe!2026"), now()))
    db.get().commit()
    return redirect(url_for("bp.workers"))


@bp.route("/plan")
@auth.manager_only
def plan_page():
    plan = planmod.get_plan()
    return render_template("manager/plan.html", plan=plan, have=have_files(),
                           missing=planmod.missing_files(plan, have_files()))


@bp.route("/plan/save", methods=["POST"])
@auth.manager_only
def plan_save():
    data = request.get_json(force=True)
    planmod.set_plan(data.get("stages", []))
    db.log(auth.current()["id"], "plan_saved", "")
    return jsonify(ok=True)


@bp.route("/plan/export")
@auth.manager_only
def plan_export():
    rows = []
    for s in planmod.get_plan():
        for t in s["tasks"]:
            rows.append({"stage": s["name"], "delay_hours": s["delay"], "task_key": t["key"],
                         "enabled": 1 if t.get("on", 1) else 0,
                         "target_min": t["target"], "allowed_min": t["min"], "allowed_max": t["max"]})
    return sheets.export("plan", rows, "stage_plan")


@bp.route("/plan/import", methods=["POST"])
@auth.manager_only
def plan_import():
    rows = sheets.read_upload(request.files["file"])
    stages, by_name = [], {}
    for r in rows:
        name = r.get("stage") or "stage"
        if name not in by_name:
            by_name[name] = {"name": name, "delay": r.get("delay_hours") or 0, "tasks": []}
            stages.append(by_name[name])
        if r.get("task_key") in TASK_LIB:
            by_name[name]["tasks"].append({"key": r["task_key"], "on": 1 if r.get("enabled", "1") != "0" else 0,
                                           "target": r.get("target_min"),
                                           "min": r.get("allowed_min"), "max": r.get("allowed_max")})
    planmod.set_plan(stages)
    return redirect(url_for("bp.plan_page"))


@bp.route("/files", methods=["POST"])
@auth.manager_only
def upload_file():
    f = request.files.get("file")
    if f and f.filename in UPLOAD:
        f.save(os.path.join(dirs(), f.filename))
        db.log(auth.current()["id"], "upload_file", f.filename)
    return redirect(request.referrer or url_for("bp.plan_page"))


@bp.route("/files/<name>/delete", methods=["POST"])
@auth.manager_only
def delete_file(name):
    if name in UPLOAD:
        try:
            os.remove(os.path.join(dirs(), name))
        except OSError:
            pass
    return redirect(request.referrer or url_for("bp.plan_page"))


@bp.route("/tracking")
@auth.manager_only
def tracking():
    only = request.args.get("only") == "flagged"
    sql = ("SELECT l.*, a.email, u.username FROM stage_log l JOIN accounts a ON a.id=l.account_id "
           "LEFT JOIN users u ON u.id=l.worker_id")
    if only:
        sql += " WHERE l.flagged=1"
    sql += " ORDER BY l.id DESC LIMIT 300"
    rows = db.get().execute(sql).fetchall()
    access = db.get().execute(
        "SELECT g.*, u.username, a.email FROM access_log g LEFT JOIN users u ON u.id=g.worker_id "
        "LEFT JOIN accounts a ON a.id=g.account_id ORDER BY g.id DESC LIMIT 100").fetchall()
    return render_template("manager/tracking.html", rows=rows, only=only, access=access, issues=[])


@bp.route("/tracking/export")
@auth.manager_only
def tracking_export():
    rows = [dict(r) for r in db.get().execute(
        "SELECT a.email, u.username worker, l.stage, l.started_at started, l.finished_at finished, "
        "l.flagged, l.flag_reason reason FROM stage_log l JOIN accounts a ON a.id=l.account_id "
        "LEFT JOIN users u ON u.id=l.worker_id ORDER BY l.id DESC")]
    return sheets.export("tracking", rows, "tracking")


@bp.route("/backup")
@auth.manager_only
def backup_page():
    files = sorted(os.listdir(backup.folder())) if os.path.isdir(backup.folder()) else []
    results = sorted(os.listdir(service.result_dir())) if os.path.isdir(service.result_dir()) else []
    return render_template("manager/backup.html", files=files[-20:], results=results)


@bp.route("/backup/download")
@auth.manager_only
def backup_download():
    return backup.download()


@bp.route("/backup/copy", methods=["POST"])
@auth.manager_only
def backup_copy():
    backup.keep_copy()
    return redirect(url_for("bp.backup_page"))


@bp.route("/backup/restore", methods=["POST"])
@auth.manager_only
def backup_restore():
    if "file" in request.files and backup.restore(request.files["file"]):
        flash("restored")
    return redirect(url_for("bp.backup_page"))


@bp.route("/demo/<action>", methods=["POST"])
@auth.manager_only
def demo_action(action):
    (demo.load if action == "load" else demo.remove)()
    return redirect(url_for("bp.overview"))


@bp.route("/issues")
@auth.manager_only
def issues():
    rows = db.get().execute(
        "SELECT i.*, a.email, u.username FROM issues i JOIN accounts a ON a.id=i.account_id "
        "LEFT JOIN users u ON u.id=i.worker_id ORDER BY i.id DESC LIMIT 200").fetchall()
    return render_template("manager/tracking.html", rows=[], only=False, issues=rows, access=[])


@bp.route("/issues/<int:iid>/resolve", methods=["POST"])
@auth.manager_only
def resolve_issue(iid):
    db.get().execute("UPDATE issues SET resolved=1 WHERE id=?", (iid,))
    db.get().commit()
    return redirect(url_for("bp.issues"))


@bp.route("/api/agent/login", methods=["POST"])
def agent_login():
    d = request.get_json(force=True, silent=True) or {}
    tok, name, err = auth.attempt_agent_login(d.get("username"), d.get("password"), d.get("device"))
    if err == "throttled":
        return jsonify(error="throttled"), 429
    if err == "bad_login":
        return jsonify(error="bad_login"), 401
    if err == "device_mismatch":
        return jsonify(error="device_mismatch"), 403
    return jsonify(token=tok, name=name)


@bp.route("/api/agent/next")
@auth.agent_auth
def agent_next():
    u = auth.g.agent
    acc = db.get().execute(
        "SELECT * FROM accounts WHERE claimed_by=? AND stage_state='claimed' AND open_requested=1 "
        "ORDER BY claimed_at LIMIT 1", (u["id"],)).fetchone()
    if not acc:
        return jsonify(account=None)
    db.get().execute("UPDATE accounts SET open_requested=0 WHERE id=?", (acc["id"],))
    db.get().commit()
    return jsonify(account={"id": acc["id"], "email": acc["email"], "provider": acc["provider"] or "gmail"})


@bp.route("/api/agent/fetch", methods=["POST"])
@auth.agent_auth
def agent_fetch():
    u = auth.g.agent
    d = request.get_json(force=True, silent=True) or {}
    acc = db.get().execute("SELECT * FROM accounts WHERE id=? AND claimed_by=?",
                           (d.get("account_id"), u["id"])).fetchone()
    if not acc:
        return jsonify(error="not_found"), 404
    if u["daily_limit"]:
        used = db.get().execute(
            "SELECT COUNT(*) c FROM access_log WHERE worker_id=? AND at>=date('now')",
            (u["id"],)).fetchone()["c"]
        if used >= int(u["daily_limit"]):
            return jsonify(error="limit"), 429
    db.get().execute(
        "INSERT INTO access_log(worker_id,account_id,device_id,ip,at) VALUES(?,?,?,?,?)",
        (u["id"], acc["id"], request.headers.get("X-Device-Id"), request.remote_addr, now()))
    db.get().commit()
    return jsonify(email=acc["email"], password=acc["account_password"] or "",
                   totp=totp.code(acc["totp_secret"]) if acc["totp_secret"] else "",
                   proxy=acc["proxy"] or "", provider=acc["provider"] or "gmail")


@bp.route("/api/agent/event", methods=["POST"])
@auth.agent_auth
def agent_event():
    u = auth.g.agent
    d = request.get_json(force=True, silent=True) or {}
    acc = db.get().execute("SELECT * FROM accounts WHERE id=? AND claimed_by=?",
                           (d.get("account_id"), u["id"])).fetchone()
    if not acc:
        return jsonify(error="not_found"), 404
    cyc = service.current_cycle(acc)
    db.get().execute(
        "INSERT INTO tracking_events(cycle_id,account_id,worker_id,evidence,host,at) VALUES(?,?,?,?,?,?)",
        (cyc["id"] if cyc else None, acc["id"], u["id"], d.get("evidence", "other"),
         d.get("host", ""), now()))
    db.get().commit()
    return jsonify(ok=True)
