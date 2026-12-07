import os, secrets
from flask import Flask, session, request, abort
from . import db, i18n


def create_app():
    app = Flask(__name__, instance_relative_config=True)
    inst = os.environ.get("SEEDOPS_INSTANCE") or app.instance_path
    os.makedirs(inst, exist_ok=True)
    app.instance_path = inst

    env_key = os.environ.get("SEEDOPS_SECRET", "").strip()
    kp = os.path.join(inst, "secret_key")
    if env_key:
        app.secret_key = env_key
    else:
        if not os.path.exists(kp):
            with open(kp, "w") as f:
                f.write(secrets.token_hex(32))
        app.secret_key = open(kp).read().strip()

    secure = os.environ.get("SEEDOPS_SECURE") == "1"
    app.config.update(
        MAX_CONTENT_LENGTH=32 * 1024 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=secure,
        SESSION_COOKIE_HTTPONLY=True,
        PREFERRED_URL_SCHEME="https" if secure else "http",
        JSON_SORT_KEYS=False,
    )
    if os.environ.get("SEEDOPS_TRUST_PROXY") == "1":
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)

    from . import views
    app.register_blueprint(views.bp)

    app.jinja_env.globals.update(
        t=i18n.t,
        cur_lang=lambda: session.get("lang", "ar"),
        text_dir=lambda: "rtl" if session.get("lang", "ar") == "ar" else "ltr",
        csrf_token=views.csrf_token,
        task_lib=i18n.TASK_LIB,
        task_label=i18n.task_label,
    )

    @app.before_request
    def _csrf():
        if request.method != "POST":
            return
        if request.path.startswith("/api/agent/"):
            return
        tok = session.get("csrf")
        sent = request.form.get("csrf") or request.headers.get("X-CSRF")
        if not tok or sent != tok:
            abort(400, "CSRF token mismatch")

    @app.after_request
    def _hdr(r):
        r.headers["X-Frame-Options"] = "SAMEORIGIN"
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["Referrer-Policy"] = "same-origin"
        return r

    @app.route("/healthz")
    def _health():
        return {"ok": True}

    return app
