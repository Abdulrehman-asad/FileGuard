from pathlib import Path
import os

APP_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("FILEGUARD_DATA_DIR", Path.home() / ".fileguard")).expanduser().resolve()
DATABASE_PATH = DATA_DIR / "fileguard.sqlite3"
REPORTS_DIR = DATA_DIR / "reports"
SECRET_KEY = os.environ.get("FILEGUARD_SECRET_KEY", "local-development-key-change-before-sharing")
MAX_CONTENT_LENGTH = 2 * 1024 * 1024

DATA_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
