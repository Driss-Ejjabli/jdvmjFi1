import csv, io, os, tempfile
from flask import send_file

HEAD = {
 "accounts": ["email", "provider", "proxy", "worker", "stage", "state"],
 "workers": ["username", "name", "password"],
 "plan": ["stage", "delay_hours", "task_key", "enabled", "target_min", "allowed_min", "allowed_max"],
 "tracking": ["email", "worker", "stage", "started", "finished", "flagged", "reason"],
}
AR = {"email": "البريد", "provider": "المزود", "proxy": "البروكسي", "worker": "العامل",
      "stage": "المرحلة", "state": "الحالة", "username": "المستخدم", "name": "الاسم",
      "password": "كلمة المرور", "delay_hours": "التأخير", "task_key": "المهمة",
      "enabled": "مفعّلة", "target_min": "الهدف", "allowed_min": "أدنى", "allowed_max": "أقصى",
      "started": "البداية", "finished": "الانتهاء", "flagged": "مُعلَّم", "reason": "السبب"}


def export(kind, rows, filename):
    cols = HEAD[kind]
    try:
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.append([AR.get(c, c) for c in cols])
        for r in rows:
            ws.append([r.get(c) for c in cols])
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return send_file(buf, as_attachment=True, download_name=filename + ".xlsx",
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    except ImportError:
        sio = io.StringIO()
        w = csv.writer(sio)
        w.writerow(cols)
        for r in rows:
            w.writerow([r.get(c) for c in cols])
        buf = io.BytesIO(sio.getvalue().encode("utf-8-sig"))
        return send_file(buf, as_attachment=True, download_name=filename + ".csv", mimetype="text/csv")


def read_upload(file_storage):
    name = (file_storage.filename or "").lower()
    fd, path = tempfile.mkstemp(suffix=os.path.splitext(name)[1])
    os.close(fd)
    file_storage.save(path)
    try:
        if name.endswith(".xlsx"):
            from openpyxl import load_workbook
            wb = load_workbook(path, read_only=True, data_only=True)
            ws = wb.active
            rows = [[c if c is not None else "" for c in r] for r in ws.iter_rows(values_only=True)]
        else:
            with open(path, newline="", encoding="utf-8-sig") as f:
                rows = [r for r in csv.reader(f)]
    finally:
        os.remove(path)
    if not rows:
        return []
    header = [str(h).strip().lower() for h in rows[0]]
    out = []
    for r in rows[1:]:
        if not any(str(x).strip() for x in r):
            continue
        d = {}
        for i, h in enumerate(header):
            key = next((k for k, v in AR.items() if v == h), h)
            d[key] = str(r[i]).strip() if i < len(r) else ""
        out.append(d)
    return out
