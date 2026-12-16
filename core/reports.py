"""Export scan history as CSV reports."""
import csv
from pathlib import Path


def export_scan_csv(scan_details, output_path: Path):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=["file_path", "file_name", "status", "sha256", "size"])
        writer.writeheader()
        writer.writerows(scan_details["items"])
    return output_path
