"""Build an immutable validation record from the successful CDN workflow artifacts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import zipfile


def load_report(path, member):
    with zipfile.ZipFile(path) as archive:
        entry = archive.getinfo(member)
        if entry.file_size > 20_000_000:
            raise ValueError("Validation artifact exceeds its expected size")
        return json.loads(archive.read(entry))


def archive_result(key, report, gate, catalogue):
    if not re.fullmatch(r"[a-f0-9]{64}", key):
        raise ValueError("Invalid upstream version key")
    source_bytes = (Path("archive/upstream") / (key + ".json")).read_bytes()
    if hashlib.sha256(source_bytes).hexdigest() != key:
        raise ValueError("Upstream snapshot digest differs")
    versions = json.loads(source_bytes)
    run_id = os.environ["GITHUB_RUN_ID"]
    if (
        str(report["run_id"]) != run_id
        or report["commit"] != os.environ["GITHUB_SHA"]
        or report["status_before_reporting"] != "success"
        or report["errors"]
        or gate["status"] != "passed"
        or gate["patch"] != versions["CDN"]["patch"]
        or report["database"]["integrity"] != "ok"
        or report["database"]["foreign_key_errors"] != 0
    ):
        raise ValueError("Validation report does not establish the requested version")

    record = {
        "version_key": key,
        "sources": versions,
        "run_id": run_id,
        "commit": report["commit"],
        "patch_sample": gate["sample"],
        "database": report["database"],
        "audit_sha256": {name: audit["sha256"] for name, audit in report["audits"].items()},
        "catalogue_artifact": {"id": catalogue["id"], "expires_at": catalogue["expires_at"]},
    }
    folder = Path("archive/upstream-validation")
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / (key + ".json")
    try:
        with file.open("x") as target:
            json.dump(record, target, indent=2, sort_keys=True)
            target.write("\n")
    except FileExistsError:
        # The first verified receipt remains authoritative for this upstream snapshot.
        saved = json.loads(file.read_text())
        if saved["version_key"] != key or saved["sources"] != versions:
            raise ValueError("Existing validation receipt differs from the upstream snapshot")
    return file


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version_key")
    parser.add_argument("artifact_directory", type=Path)
    args = parser.parse_args()
    directory = args.artifact_directory
    path = archive_result(
        args.version_key,
        load_report(directory / "validation.zip", "validation.json"),
        load_report(directory / "gate.zip", "gate.json"),
        json.loads((directory / "catalogue.json").read_text()),
    )
    print("VERSION_VALIDATION_RECORD", path)
