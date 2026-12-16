"""SQLite persistence for baselines, scan history and observed changes."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path


class FileGuardDatabase:
    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connection(self):
        conn = sqlite3.connect(self.database_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self):
        with self.connection() as conn:
            conn.executescript("""
                PRAGMA foreign_keys = ON;
                CREATE TABLE IF NOT EXISTS baselines (
                    root_path TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    file_name TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    size INTEGER NOT NULL DEFAULT 0,
                    modified_at REAL,
                    approved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (root_path, file_path)
                );
                CREATE TABLE IF NOT EXISTS scans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    root_path TEXT NOT NULL,
                    scanned_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    total INTEGER NOT NULL DEFAULT 0,
                    new_count INTEGER NOT NULL DEFAULT 0,
                    modified_count INTEGER NOT NULL DEFAULT 0,
                    deleted_count INTEGER NOT NULL DEFAULT 0,
                    unchanged_count INTEGER NOT NULL DEFAULT 0,
                    error_count INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS scan_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    scan_id INTEGER NOT NULL REFERENCES scans(id) ON DELETE CASCADE,
                    file_path TEXT NOT NULL,
                    file_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    sha256 TEXT,
                    size INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS change_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    root_path TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    file_name TEXT NOT NULL,
                    change_type TEXT NOT NULL,
                    observed_hash TEXT NOT NULL DEFAULT '',
                    first_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(root_path, file_path, change_type, observed_hash)
                );
            """)

    def get_baseline(self, root_path):
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM baselines WHERE root_path = ?", (root_path,)).fetchall()
            return {row["file_path"]: {
                "Path": row["file_path"], "Name": row["file_name"],
                "Hash": row["sha256"], "Size": row["size"],
                "ModifiedAt": row["modified_at"]
            } for row in rows}

    def save_scan(self, root_path, results, errors):
        counts = {key: len(results[key]) for key in ("New", "Modified", "Deleted", "Unchanged")}
        with self.connection() as conn:
            cursor = conn.execute(
                "INSERT INTO scans(root_path,total,new_count,modified_count,deleted_count,unchanged_count,error_count) VALUES(?,?,?,?,?,?,?)",
                (root_path, sum(counts.values()) - counts["Deleted"], counts["New"], counts["Modified"], counts["Deleted"], counts["Unchanged"], len(errors))
            )
            scan_id = cursor.lastrowid
            for category, records in results.items():
                for record in records:
                    conn.execute(
                        "INSERT INTO scan_items(scan_id,file_path,file_name,status,sha256,size) VALUES(?,?,?,?,?,?)",
                        (scan_id, record["Path"], record.get("Name", Path(record["Path"]).name), category, record.get("Hash"), record.get("Size", 0))
                    )
                    if category in ("New", "Modified", "Deleted"):
                        observed_hash = record.get("Hash") or "<deleted>"
                        conn.execute(
                            "INSERT OR IGNORE INTO change_events(root_path,file_path,file_name,change_type,observed_hash) VALUES(?,?,?,?,?)",
                            (root_path, record["Path"], record.get("Name", Path(record["Path"]).name), category, observed_hash)
                        )
        return scan_id

    def approve(self, root_path, category, records):
        with self.connection() as conn:
            if category in ("New", "Modified"):
                for record in records:
                    conn.execute("""INSERT INTO baselines(root_path,file_path,file_name,sha256,size,modified_at,approved_at)
                        VALUES(?,?,?,?,?,?,CURRENT_TIMESTAMP)
                        ON CONFLICT(root_path,file_path) DO UPDATE SET file_name=excluded.file_name, sha256=excluded.sha256,
                        size=excluded.size, modified_at=excluded.modified_at, approved_at=CURRENT_TIMESTAMP""",
                        (root_path, record["Path"], record.get("Name", Path(record["Path"]).name), record["Hash"], record.get("Size", 0), record.get("ModifiedAt")))
            elif category == "Deleted":
                for record in records:
                    conn.execute("DELETE FROM baselines WHERE root_path=? AND file_path=?", (root_path, record["Path"]))

    def dashboard_data(self, root_path=None):
        with self.connection() as conn:
            where = " WHERE root_path=?" if root_path else ""
            args = (root_path,) if root_path else ()
            scans = conn.execute("SELECT * FROM scans" + where + " ORDER BY id DESC LIMIT 12", args).fetchall()
            events_where = " WHERE root_path=? AND change_type='Modified'" if root_path else " WHERE change_type='Modified'"
            events_args = (root_path,) if root_path else ()
            frequent = conn.execute("SELECT file_name, COUNT(*) AS changes FROM change_events" + events_where + " GROUP BY file_path ORDER BY changes DESC, file_name LIMIT 8", events_args).fetchall()
            totals = conn.execute("SELECT COUNT(*) AS total FROM baselines" + where, args).fetchone()["total"]
            return {"scans": [dict(row) for row in reversed(scans)], "frequent": [dict(row) for row in frequent], "baseline_total": totals}

    def list_scans(self, limit=30):
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM scans ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(row) for row in rows]

    def scan_details(self, scan_id):
        with self.connection() as conn:
            scan = conn.execute("SELECT * FROM scans WHERE id=?", (scan_id,)).fetchone()
            if not scan:
                return None
            items = conn.execute("SELECT * FROM scan_items WHERE scan_id=? ORDER BY status,file_path", (scan_id,)).fetchall()
            return {"scan": dict(scan), "items": [dict(row) for row in items]}
