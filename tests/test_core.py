import tempfile
import unittest
from pathlib import Path

from core.integrity import compare_integrity
from core.scanner import scan_folder
from core.database import FileGuardDatabase


class FileGuardCoreTests(unittest.TestCase):
    def test_scan_and_compare(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "watched"
            root.mkdir()
            (root / "same.txt").write_text("same", encoding="utf-8")
            (root / "changed.txt").write_text("new content", encoding="utf-8")
            current = scan_folder(str(root))["files"]
            baseline = {
                str(root / "same.txt"): {"Path": str(root / "same.txt"), "Name": "same.txt", "Hash": current[str(root / "same.txt")]["Hash"], "Size": 4},
                str(root / "changed.txt"): {"Path": str(root / "changed.txt"), "Name": "changed.txt", "Hash": "old-hash", "Size": 3},
                str(root / "gone.txt"): {"Path": str(root / "gone.txt"), "Name": "gone.txt", "Hash": "gone-hash", "Size": 1},
            }
            results = compare_integrity(baseline, current)
            self.assertEqual(len(results["Unchanged"]), 1)
            self.assertEqual(len(results["Modified"]), 1)
            self.assertEqual(len(results["Deleted"]), 1)
            self.assertEqual(len(results["New"]), 0)

    def test_distinct_modified_versions_count_once(self):
        with tempfile.TemporaryDirectory() as temp:
            db = FileGuardDatabase(Path(temp) / "test.sqlite3")
            root = str(Path(temp) / "watched")
            record = {"Path": root + "/a.txt", "Name": "a.txt", "Hash": "hash-b", "Size": 4}
            results = {"New": [], "Modified": [record], "Deleted": [], "Unchanged": []}
            db.save_scan(root, results, [])
            db.save_scan(root, results, [])
            data = db.dashboard_data(root)
            self.assertEqual(data["frequent"][0]["changes"], 1)
            record["Hash"] = "hash-c"
            db.save_scan(root, results, [])
            data = db.dashboard_data(root)
            self.assertEqual(data["frequent"][0]["changes"], 2)


if __name__ == "__main__":
    unittest.main()
