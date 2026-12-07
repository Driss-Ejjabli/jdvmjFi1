import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.totp import code
from agent.evidence import classify
from agent.device_id import machine_id


def main():
    assert code("JBSWY3DPEHPK3PXP") != ""
    assert classify("https://mail.google.com/mail/u/0/#spam")[0] == "spam"
    assert len(machine_id()) == 32
    print("selftest ok")


if __name__ == "__main__":
    main()
