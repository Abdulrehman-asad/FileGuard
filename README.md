# FileGuard

FileGuard is a local-first file integrity monitoring application. It calculates SHA-256 hashes for files in a selected folder, compares them with an approved baseline, records scan history, and provides a browser dashboard with analytics.

## Features in this version

- Manual recursive folder scanning
- SHA-256 hashing using chunked reads
- Detection of new, modified, deleted and unchanged files
- User-approved baseline updates
- SQLite scan history and distinct observed file-version events
- Dashboard charts backed by real scan history
- CSV export for individual scans
- Local-only Flask web interface

Real-time monitoring (Watchdog) is intentionally deferred to a later version.

## Requirements

- Python 3.10+
- pip
- Internet connection for the optional Google Fonts and Chart.js CDN assets. The application itself runs locally; charts require Chart.js to load.

## Run locally (Windows PowerShell)

```powershell
cd FileGuard-Production
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000` in your browser. Enter a folder path that the same computer can access.

## Run locally (macOS / Linux)

```bash
cd FileGuard-Production
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`.

## Data location

By default, the SQLite database and CSV reports are stored in `~/.fileguard/`, outside the source project. Set `FILEGUARD_DATA_DIR` to change this location. FileGuard excludes its configured data directory from scans to avoid hashing its own changing database and reports.

## Baseline behaviour

The first scan of a folder has no approved baseline, so all discovered files are reported as **New**. Use **Approve new** to establish the initial baseline. Later scans compare against that baseline. Modified and deleted records remain pending until the user approves them. Approval updates or removes baseline records; it does not modify the scanned files.

## Analytics note

The "Most modified files" chart counts distinct modified SHA-256 versions observed against the approved baseline, not every physical save or edit between manual scans. If a file remains modified and is scanned repeatedly without approving the change, the same hash is counted once. A new content hash is counted as another observed version.

## Safety and deployment

- This version is designed for local use and binds to `127.0.0.1` only.
- Do not expose Flask's built-in development server directly to the public internet.
- A hosted deployment cannot scan a visitor's personal computer directly. Hosted operation would require a separate, authenticated local agent or explicit file upload workflow.
- Review folder permissions and avoid scanning directories you do not own or have permission to inspect.
- Before public deployment, configure a strong `FILEGUARD_SECRET_KEY`, add authentication/authorization, CSRF protection, rate limiting, secure production hosting, and a hardened folder-selection policy.
