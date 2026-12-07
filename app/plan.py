import json
from . import db
from .i18n import TASK_LIB

DEFAULT = [
 {"name": "stage_prep", "delay": 0, "tasks": [
   ("open_account", 10, 5, 20), ("login_wait", 5, 2, 15),
   ("check_activity", 4, 2, 8), ("add_contacts", 5, 2, 12)]},
 {"name": "stage_setup", "delay": 6, "tasks": [
   ("open_account", 8, 4, 15), ("random_actions", 5, 2, 10),
   ("inbox_read_all_archive", 6, 3, 12), ("auth_enable", 6, 3, 15)]},
 {"name": "stage_first", "delay": 24, "tasks": [
   ("open_account", 6, 3, 12), ("inbox_open_images_click_archive", 8, 4, 15),
   ("spam_notspam_inbox_archive", 6, 3, 12), ("inbox_star_important_click_reply_return", 8, 4, 16)]},
 {"name": "stage_consolidation", "delay": 48, "tasks": [
   ("open_account", 6, 3, 12), ("spam_notspam_inbox_full", 8, 4, 16),
   ("add_filters", 5, 2, 12), ("youtube_watch", 7, 3, 15)]},
 {"name": "stage_opening", "delay": 48, "tasks": [
   ("open_account", 6, 3, 12), ("inbox_send_oneline", 6, 3, 14),
   ("open_links", 6, 3, 14), ("inbox_select_all_archive", 6, 3, 12)]},
 {"name": "stage_regular", "delay": 72, "tasks": [
   ("open_account", 6, 3, 12), ("check_accounts", 5, 2, 12),
   ("random_actions", 8, 4, 18), ("inbox_read_all_archive", 8, 4, 16)]},
]


def default_plan():
    out = []
    for i, s in enumerate(DEFAULT, 1):
        out.append({
            "idx": i, "name": s["name"], "delay": s["delay"],
            "tasks": [{"key": k, "target": t, "min": mn, "max": mx, "on": 1}
                      for k, t, mn, mx in s["tasks"]],
        })
    return out


def get_plan():
    raw = db.setting("plan")
    if not raw:
        p = default_plan()
        set_plan(p)
        return p
    try:
        p = json.loads(raw)
        return p or default_plan()
    except Exception:
        return default_plan()


def set_plan(plan):
    clean = []
    for i, s in enumerate(plan, 1):
        tasks = []
        for tk in s.get("tasks", []):
            if tk.get("key") not in TASK_LIB:
                continue
            tasks.append({
                "key": tk["key"],
                "target": _i(tk.get("target"), 5),
                "min": _i(tk.get("min"), 2),
                "max": _i(tk.get("max"), 15),
                "on": 1 if tk.get("on", 1) else 0,
            })
        clean.append({"idx": i, "name": s.get("name") or "stage_%d" % i,
                      "delay": max(0, _i(s.get("delay"), 0)), "tasks": tasks})
    db.set_setting("plan", json.dumps(clean, ensure_ascii=False))


def _i(v, d):
    try:
        return int(v)
    except (TypeError, ValueError):
        return d


def stage(plan, number):
    for s in plan:
        if s["idx"] == number:
            return s
    return None


def missing_files(plan, have):
    out = []
    for s in plan:
        for tk in s["tasks"]:
            if not tk.get("on", 1):
                continue
            need = (TASK_LIB.get(tk["key"]) or {}).get("needs")
            if need and need not in have:
                out.append({"stage": s["idx"], "stage_name": s["name"], "file": need})
    return out
