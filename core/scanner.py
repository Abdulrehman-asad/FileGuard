"""Discover files in a user-selected folder and calculate their hashes."""
from pathlib import Path
from .hasher import calculate_sha256


class ScanError(Exception):
    """Raised when a folder cannot be scanned safely."""


def scan_folder(folder_path: str, excluded_paths=()) -> dict:
    root = Path(folder_path).expanduser().resolve()
    if not root.exists():
        raise ScanError("The selected folder does not exist.")
    if not root.is_dir():
        raise ScanError("The selected path is not a folder.")

    excluded = [Path(item).resolve() for item in excluded_paths]
    files = {}
    errors = []

    for candidate in root.rglob("*"):
        try:
            if not candidate.is_file():
                continue
            resolved = candidate.resolve()
            if any(resolved == item or item in resolved.parents for item in excluded):
                continue
            digest = calculate_sha256(resolved)
            stat = resolved.stat()
            key = str(resolved)
            files[key] = {
                "Path": key,
                "Name": resolved.name,
                "Hash": digest,
                "Size": stat.st_size,
                "ModifiedAt": stat.st_mtime,
            }
        except (OSError, PermissionError) as exc:
            errors.append({"path": str(candidate), "error": str(exc)})

    return {"root": str(root), "files": files, "errors": errors}
