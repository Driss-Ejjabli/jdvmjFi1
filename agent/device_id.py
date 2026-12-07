import hashlib, os, platform, subprocess, uuid


def machine_id():
    raw = ""
    try:
        if platform.system() == "Windows":
            out = subprocess.run(
                ["reg", "query", r"HKLM\SOFTWARE\Microsoft\Cryptography", "/v", "MachineGuid"],
                capture_output=True, text=True, timeout=8)
            for line in out.stdout.splitlines():
                if "MachineGuid" in line:
                    raw = line.split()[-1]
        if not raw:
            raw = str(uuid.getnode())
    except Exception:
        raw = str(uuid.getnode())
    path = os.path.join(os.path.expanduser("~"), ".seedops_machine")
    if not raw and os.path.exists(path):
        raw = open(path).read().strip()
    if not raw:
        raw = uuid.uuid4().hex
        try:
            open(path, "w").write(raw)
        except OSError:
            pass
    return hashlib.sha256(raw.encode()).hexdigest()[:32]
