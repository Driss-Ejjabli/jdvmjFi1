import json, os, sys, threading, time, urllib.request, urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from device_id import machine_id
from evidence import classify
from actions import ACTION

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
except ImportError:
    print("Selenium missing. Run Start Agent.bat instead of the .py.")
    raise SystemExit(1)

HERE = Path(__file__).parent
TOKEN_FILE = HERE / ".token"
SERVER = os.environ.get("SEEDOPS_SERVER", "")
if not SERVER:
    cfg = HERE / "server.txt"
    SERVER = cfg.read_text().strip() if cfg.exists() else "http://127.0.0.1:8000"
SERVER = SERVER.rstrip("/")
DEVICE = machine_id()


def call(path, payload=None, token=None, method="POST"):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(SERVER + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("X-Device-Id", DEVICE)
    if token:
        req.add_header("X-Agent-Token", token)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except Exception:
            return e.code, {}


def sign_in():
    print("Sign in to SeedOps (same username + password as the web page).")
    while True:
        u = input("Username: ").strip()
        p = input("Password: ").strip()
        code, body = call("/api/agent/login", {"username": u, "password": p, "device": DEVICE})
        if code == 200:
            TOKEN_FILE.write_text(body["token"])
            print("Linked. Keep this window open.\n")
            return body["token"]
        print({401: "Wrong credentials.", 403: "This worker is linked to another computer.",
               429: "Too many attempts, wait a minute."}.get(code, "Error %s" % code))


def proxy_extension(proxy, folder):
    creds, host = ("", proxy)
    if "@" in proxy:
        creds, host = proxy.split("@", 1)
        creds = creds.split("://")[-1]
    folder.mkdir(parents=True, exist_ok=True)
    manifest = {"manifest_version": 2, "name": "SeedOps Proxy", "version": "1.0",
                "permissions": ["proxy", "webRequest", "webRequestBlocking", "<all_urls>"],
                "background": {"scripts": ["bg.js"]}}
    (folder / "manifest.json").write_text(json.dumps(manifest))
    hostname, _, port = host.partition(":")
    auth = "null"
    if creds:
        user, _, pw = creds.partition(":")
        auth = json.dumps({"user": user, "pw": pw})
    bg = ('var cfg = {mode:"fixed_servers", rules:{singleProxy:{scheme:"http",host:"%s",port:%s},'
          'bypassList:["localhost"]}};\n'
          'chrome.proxy.settings.set({value:cfg,scope:"regular"}, function(){});\n'
          'var auth = %s;\n'
          'if (auth) chrome.webRequest.onAuthRequired.addListener(function(d,cb){\n'
          '  cb({authCredentials:{username:auth.user,password:auth.pw}});\n'
          '},{urls:["<all_urls>"]},["blocking"]);\n') % (hostname, port or 80, auth)
    (folder / "bg.js").write_text(bg)


def fill(driver, creds):
    wait = WebDriverWait(driver, 25)

    def first(*selectors):
        for css in selectors:
            try:
                el = wait.until(lambda d: d.find_element(By.CSS_SELECTOR, css))
                if el.is_displayed():
                    return el
            except Exception:
                continue
        return None

    el = first("input[type=email]", "#identifierId")
    if el:
        el.clear(); el.send_keys(creds["email"]); el.send_keys(Keys.ENTER)
        print("  email filled")
    time.sleep(3)
    el = first("input[type=password]", "input[name=Passwd]")
    if el:
        el.clear(); el.send_keys(creds["password"]); el.send_keys(Keys.ENTER)
        print("  password filled")
    time.sleep(4)
    if creds.get("totp"):
        el = first("input[type=tel]", "input[name=totpPin]", "input#totpPin")
        if el:
            el.send_keys(creds["totp"]); el.send_keys(Keys.ENTER)
            print("  TOTP filled")
            time.sleep(3)
    print("  >> finish phone / SMS / CAPTCHA on screen, then press Enter here.")


def run_tasks(driver, acc, creds, token):
    for key in creds.get("tasks", []):
        fn = ACTION.get(key)
        if not fn:
            print("  [manual] %s" % key)
            continue
        print("  [auto] %s" % key)
        try:
            fn(driver, creds)
            call("/api/agent/task", {"account_id": acc["id"], "key": key, "done": True}, token)
        except Exception as e:
            print("     failed: %s" % e)


def track(driver, acc_id, token, stop):
    last = ""
    while not stop.is_set():
        try:
            url = driver.current_url
            ev, host = classify(url)
            if (ev, host) != last:
                last = (ev, host)
                call("/api/agent/event", {"account_id": acc_id, "evidence": ev, "host": host}, token)
        except Exception:
            pass
        time.sleep(2.5)


def run_account(acc, token):
    code, creds = call("/api/agent/fetch", {"account_id": acc["id"]}, token)
    if code != 200:
        print("  fetch failed:", code)
        return
    prof = HERE / "profiles" / str(acc["id"])
    prof.mkdir(parents=True, exist_ok=True)
    opts = Options()
    opts.add_argument("--user-data-dir=%s" % prof)
    opts.add_argument("--no-first-run")
    opts.add_argument("--no-default-browser-check")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    if creds.get("proxy"):
        ext = HERE / "ext" / str(acc["id"])
        proxy_extension(creds["proxy"], ext)
        opts.add_argument("--load-extension=%s" % ext)
        opts.add_argument("--disable-extensions-except=%s" % ext)
    driver = webdriver.Chrome(options=opts)
    stop = threading.Event()
    threading.Thread(target=track, args=(driver, acc["id"], token, stop), daemon=True).start()
    try:
        driver.get("https://mail.google.com")
        fill(driver, creds)
        run_tasks(driver, acc, creds, token)
        input("  press Enter when done with this account... ")
    finally:
        stop.set()
        try:
            driver.quit()
        except Exception:
            pass
    del creds


def main():
    token = TOKEN_FILE.read_text().strip() if TOKEN_FILE.exists() else ""
    if not token:
        token = sign_in()
    print("Agent running against %s. Waiting for 'Open Gmail' clicks.\n" % SERVER)
    while True:
        code, body = call("/api/agent/next", None, token, "GET")
        if code == 401:
            print("Access cut off. Sign in again.")
            TOKEN_FILE.unlink(missing_ok=True)
            token = sign_in()
            continue
        if code == 403:
            print("Device mismatch. Ask the manager to reset your device.")
            time.sleep(30)
            continue
        acc = body.get("account")
        if not acc:
            time.sleep(2)
            continue
        print("Opening %s ..." % acc["email"])
        try:
            run_account(acc, token)
        except Exception as e:
            print("  error:", e)