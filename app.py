from flask import Flask, flash, redirect, render_template, request, send_file, url_for
from pathlib import Path
from datetime import datetime

from config.settings import DATABASE_PATH, REPORTS_DIR, SECRET_KEY, DATA_DIR
from core.database import FileGuardDatabase
from core.scanner import scan_folder, ScanError
from core.integrity import compare_integrity
from core.reports import export_scan_csv


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(SECRET_KEY=SECRET_KEY, MAX_CONTENT_LENGTH=2 * 1024 * 1024)
    if test_config:
        app.config.update(test_config)
    db_path = Path(app.config.get("DATABASE_PATH", DATABASE_PATH))
    report_dir = Path(app.config.get("REPORTS_DIR", REPORTS_DIR))
    data_dir = Path(app.config.get("DATA_DIR", DATA_DIR))
    database = FileGuardDatabase(db_path)
    app.extensions["fileguard_db"] = database

    @app.get("/")
    def dashboard():
        root = request.args.get("folder", "").strip()
        data = database.dashboard_data(str(Path(root).expanduser().resolve()) if root else None)
        scans = data["scans"]
        latest = scans[-1] if scans else None
        return render_template("dashboard.html", data=data, latest=latest, folder=root)

    @app.post("/scan")
    def run_scan():
        folder = request.form.get("folder", "").strip()
        if not folder:
            flash("Please enter a folder path to scan.", "error")
            return redirect(url_for("dashboard"))
        try:
            root = str(Path(folder).expanduser().resolve())
            # Keep FileGuard's own database, reports and runtime files out of the scan.
            excluded = [data_dir]
            scanned = scan_folder(root, excluded_paths=excluded)
            baseline = database.get_baseline(root)
            results = compare_integrity(baseline, scanned["files"])
            scan_id = database.save_scan(root, results, scanned["errors"])
            flash(f"Scan completed: {len(scanned['files'])} files checked.", "success")
            return redirect(url_for("scan_result", scan_id=scan_id))
        except ScanError as exc:
            flash(str(exc), "error")
        except OSError as exc:
            flash(f"Folder could not be scanned: {exc}", "error")
        return redirect(url_for("dashboard"))

    @app.get("/scan/<int:scan_id>")
    def scan_result(scan_id):
        details = database.scan_details(scan_id)
        if not details:
            flash("Scan record not found.", "error")
            return redirect(url_for("dashboard"))
        return render_template("scan_result.html", details=details, live=True)

    @app.post("/approve/<int:scan_id>/<category>")
    def approve_changes(scan_id, category):
        if category not in ("New", "Modified", "Deleted"):
            flash("Unsupported baseline action.", "error")
            return redirect(url_for("scan_result", scan_id=scan_id))
        details = database.scan_details(scan_id)
        if not details:
            flash("Scan record not found.", "error")
            return redirect(url_for("history"))
        records = [
            {"Path": item["file_path"], "Name": item["file_name"], "Hash": item["sha256"], "Size": item["size"]}
            for item in details["items"] if item["status"] == category
        ]
        if not records:
            flash(f"There are no {category.lower()} files to approve.", "info")
            return redirect(url_for("scan_result", scan_id=scan_id))
        database.approve(details["scan"]["root_path"], category, records)
        flash(f"{len(records)} {category.lower()} file record(s) approved in the baseline.", "success")
        return redirect(url_for("scan_result", scan_id=scan_id))

    @app.get("/history")
    def history():
        return render_template("history.html", scans=database.list_scans())

    @app.get("/reports/<int:scan_id>.csv")
    def download_report(scan_id):
        details = database.scan_details(scan_id)
        if not details:
            flash("Scan record not found.", "error")
            return redirect(url_for("history"))
        output = report_dir / f"fileguard-scan-{scan_id}.csv"
        export_scan_csv(details, output)
        return send_file(output, as_attachment=True, download_name=output.name, mimetype="text/csv")

    @app.context_processor
    def inject_globals():
        return {"current_year": datetime.now().year}

    return app


app = create_app()

if __name__ == "__main__":
    # Local-only server. Do not expose the development server to a public network.
    app.run(host="127.0.0.1", port=5000, debug=False)
