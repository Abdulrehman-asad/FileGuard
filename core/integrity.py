"""Compare a current scan against a previously approved baseline."""

CATEGORIES = ("New", "Modified", "Deleted", "Unchanged")


def compare_integrity(baseline: dict, current: dict) -> dict:
    results = {category: [] for category in CATEGORIES}
    for file_path, current_record in current.items():
        old_record = baseline.get(file_path)
        if old_record is None:
            category = "New"
        elif old_record["Hash"] != current_record["Hash"]:
            category = "Modified"
        else:
            category = "Unchanged"
        results[category].append({**current_record, "Status": category})

    for file_path, old_record in baseline.items():
        if file_path not in current:
            results["Deleted"].append({**old_record, "Status": "Deleted"})

    return results
