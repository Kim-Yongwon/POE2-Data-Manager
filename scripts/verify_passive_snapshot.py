"""Validate a built numeric graph against its manifest without modifying it."""
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

def verify(folder):
    folder = Path(folder)
    manifest = json.loads((folder / "manifest.json").read_text())
    expected = manifest.get("database_sha256")
    if expected is not None and hashlib.sha256((folder / "passives.sqlite").read_bytes()).hexdigest() != expected:
        raise ValueError("Database SHA-256 mismatch")
    with sqlite3.connect((folder / "passives.sqlite").resolve().as_uri() + "?mode=ro", uri=True) as db:
        checks = {
            "nodes": db.execute("SELECT count(*) FROM nodes").fetchone()[0],
            "edges": db.execute("SELECT count(*) FROM edges").fetchone()[0],
            "notables": sum(bool(json.loads(row[0]).get("isNotable")) for row in db.execute("SELECT raw FROM nodes")),
        }
        for key, value in checks.items():
            if value != manifest[key]:
                raise ValueError(f"{key}: database={value}, manifest={manifest[key]}")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite integrity failure")
        if db.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("Dangling edge references")
        if db.execute("SELECT count(*) FROM edges WHERE a >= b").fetchone()[0]:
            raise ValueError("Noncanonical or self edges")
        if db.execute("SELECT value FROM metadata WHERE key='source_sha'").fetchone() != (manifest["source"]["sha"],):
            raise ValueError("Source revision mismatch")
    print(json.dumps({"status": "ok", **checks, "scope": "numeric graph consistency only"}))

if __name__ == "__main__":
    verify(sys.argv[1] if len(sys.argv) > 1 else "build-output")
