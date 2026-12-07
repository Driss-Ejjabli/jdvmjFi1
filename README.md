# SeedOps

Team mailbox warm-up. One central server, one worker agent per RDP session.

## Run locally (Windows)
1. Put the folder at a simple path, e.g. C:\SeedOps
2. Install Python 3.10+ (tick "Add python.exe to PATH") and Google Chrome.
3. Double-click `Start SeedOps.bat`. First start installs once, then the browser opens.
4. Sign in: `manager` / `ChangeMe!2026` and set a new password.
5. Optional: Backup page -> Load demo data.

Build the one-click exe: `python -m pip install pyinstaller` then `pyinstaller build_server.spec`.

## Deploy on a real server with a domain
See DEPLOY.md.

## Workers
Manager creates the worker, then the worker double-clicks `Start Agent.bat` and signs in with
the same web credentials. Put the server URL in `agent/server.txt` if the server is remote.

## Files
- Companion files (contacts.csv, Filters.xml, subject.txt, search.txt, links.txt): Accounts -> Companion files.
- Result files are written to `instance/Tools/Result/` (change_password, change_recovery).
- The new recovery address is appended to `_MAILS.txt` in that folder.

## Notes
- Python 3.10+ and Chrome required. `python -m pip` is used everywhere.
- Fonts: see `app/static/fonts/README.txt`.
- Proxy format: `http://user-country-cc-session-accX:pass@host:port`.
- Secrets stay server-side; the agent wipes credentials after use.
