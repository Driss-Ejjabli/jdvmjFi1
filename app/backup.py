import os, shutil, sqlite3
from datetime import datetime
from flask import send_file, current_app


def folder():
    p = os.path.join(current_app.instance_path, "backups")
    os.makedirs(p, exist_ok=True)
    return p


def snapshot(dest):
    src = sqlite3.connect(current_app.config["DB_PATH"])
    dst = sqlite3.connect(dest)
    with dst:
        src.backup(dst)
    dst.close()
    src.close()


def download():
    name = "seedops-%s.db" % datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(folder(), name)
    snapshot(path)
    return send_file(path, as_attachment=True, download_name=name, mimetype="application/octet-stream")


def keep_copy():
    name = "seedops-%s.db" % datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(folder(), name)
    snapshot(path)
    for f in sorted(os.listdir(folder()))[:-20]:
        try:
            os.remove(os.path.join(folder(), f))
        except OSError:
            pass
    return name


def restore(file_storage):
    fd = os.path.join(folder(), "_incoming.db")
    file_storage.save(fd)
    con = sqlite3.connect(fd)
    ok = con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='accounts'").fetchone()
    con.close()
    if not ok:
        os.remove(fd)
        return False
    snapshot(os.path.join(folder(), "before-restore-%s.db" % datetime.now().strftime("%H%M%S")))
    shutil.copyfile(fd, current_app.config["DB_PATH"])
    os.remove(fd)
    return True
