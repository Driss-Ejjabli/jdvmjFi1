import os, sys, threading, webbrowser, socket
from waitress import serve

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.chdir(HERE)

from app import create_app  # noqa: E402

PORT = int(os.environ.get("SEEDOPS_PORT", "8000"))
HOST = os.environ.get("SEEDOPS_HOST", "0.0.0.0")


def open_browser():
    if os.environ.get("SEEDOPS_NO_BROWSER") == "1":
        return
    webbrowser.open("http://127.0.0.1:%d" % PORT)


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


if __name__ == "__main__":
    app = create_app()
    threading.Timer(1.6, open_browser).start()
    print("=" * 58)
    print("  SeedOps server running")
    print("  This machine : http://127.0.0.1:%d" % PORT)
    print("  Other devices : http://%s:%d" % (lan_ip(), PORT))
    print("  Close this window to stop the server.")
    print("=" * 58)
    serve(app, host=HOST, port=PORT, threads=8)
