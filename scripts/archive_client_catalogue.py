"""Archive the SQLite catalogues and validation evidence of a trusted CDN run."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import zipfile

from monitor_upstream_versions import version_bytes
from record_version_validation import load_report


ARTIFACTS = {
    "validation": "unified-validation-report",
    "patch-gate": "patch-sample-gate",
    "equipment": "optional-gem-equipment-catalog",
    "passives": "evidence-gate-audit",
}
DATABASES = {
    "equipment": ("optional-catalog.sqlite", "source_rows"),
    "passives": ("classified-passives.sqlite", "passives"),
}


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def gh_api(path, *, raw=False):
    headers = ["-H", "Accept: application/vnd.github.raw+json"] if raw else []
    return subprocess.check_output(["gh", "api", *headers, path])


def source_run(repository, repository_id, run_id):
    run = json.loads(gh_api(f"repos/{repository}/actions/runs/{run_id}"))
    if (
        str(run["id"]) != run_id
        or run["path"].split("@", 1)[0] != ".github/workflows/client-cdn.yml"
        or run["conclusion"] != "success"
        or run["event"] not in ("push", "workflow_dispatch")
        or run["head_branch"] != "main"
        or str(run["head_repository"]["id"]) != repository_id
        or not re.fullmatch(r"[0-9a-f]{40}", run["head_sha"])
    ):
        raise ValueError("The archive requires a successful CDN run from this repository's main branch")
    return run


def download_artifacts(repository, run_id, work):
    base = f"repos/{repository}/actions/runs/{run_id}/artifacts"
    pages = json.loads(subprocess.check_output(["gh", "api", "--paginate", "--slurp", f"{base}?per_page=100"]))
    rows = [row for page in pages for row in page["artifacts"]]
    proof = {}
    for key, name in ARTIFACTS.items():
        matches = [row for row in rows if row["name"] == name and not row["expired"]]
        if len(matches) != 1:
            raise ValueError(f"Expected one available {name} artifact")
        artifact = matches[0]
        path = work / f"{key}.zip"
        with path.open("wb") as target:
            subprocess.run(["gh", "api", f"repos/{repository}/actions/artifacts/{artifact['id']}/zip"],
                           stdout=target, check=True)
        digest = file_sha(path)
        if artifact.get("digest") != f"sha256:{digest}":
            raise ValueError(f"Digest mismatch for {name} artifact")
        proof[key] = {"id": artifact["id"], "name": name, "sha256": digest}
    return proof


def check_database(path, table):
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError(f"SQLite integrity check failed for {path.name}")
        if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError(f"SQLite references differ for {path.name}")
        return db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def preserve_database(zipped, member, table, destination, work):
    extracted = work / member
    with zipfile.ZipFile(zipped) as archive:
        entry = archive.getinfo(member)
        with archive.open(entry) as source, extracted.open("xb") as target:
            shutil.copyfileobj(source, target)
    count = check_database(extracted, table)
    raw_sha = file_sha(extracted)
    compressed = destination / f"{member}.zst"
    subprocess.run(["zstd", "-6", "--quiet", str(extracted), "-o", str(compressed)], check=True)
    with subprocess.Popen(["zstd", "-dc", str(compressed)], stdout=subprocess.PIPE) as process:
        restored = hashlib.file_digest(process.stdout, "sha256").hexdigest()
        if process.wait() != 0 or restored != raw_sha:
            raise ValueError(f"Compressed database round trip differs for {member}")
    return {
        "file": compressed.name,
        "bytes": extracted.stat().st_size,
        "sha256": raw_sha,
        "compressed_bytes": compressed.stat().st_size,
        "compressed_sha256": file_sha(compressed),
        "checked_rows": {"table": table, "count": count},
    }


def verify_run_reports(report, gate, run, versions):
    if (
        str(report["run_id"]) != str(run["id"])
        or report["commit"] != run["head_sha"]
        or report["status_before_reporting"] != "success"
        or report["errors"]
        or report["database"]["integrity"] != "ok"
        or report["database"]["foreign_key_errors"] != 0
        or gate["status"] != "passed"
        or gate["patch"] != versions["CDN"]["patch"]
    ):
        raise ValueError("Catalogue artifacts do not agree with the CDN run and pinned upstream patch")


def archive_run(repository, repository_id, run_id, output):
    if not re.fullmatch(r"[0-9]+", run_id):
        raise ValueError("Invalid GitHub Actions run ID")
    run = source_run(repository, repository_id, run_id)
    versions = json.loads(gh_api(
        f"repos/{repository}/contents/data/upstream-versions.json?ref={run['head_sha']}", raw=True,
    ))
    sources = version_bytes(versions)
    output.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        artifacts = download_artifacts(repository, run_id, work)
        report = load_report(work / "validation.zip", "validation.json")
        gate = load_report(work / "patch-gate.zip", "gate.json")
        verify_run_reports(report, gate, run, versions)
        manifest = {
            "schema_version": 1,
            "run_id": run_id,
            "commit": run["head_sha"],
            "version_key": hashlib.sha256(sources).hexdigest(),
            "sources": versions,
            "artifacts": artifacts,
            "databases": {},
        }
        for key, (member, table) in DATABASES.items():
            manifest["databases"][key] = preserve_database(work / f"{key}.zip", member, table, output, work)
        if manifest["databases"]["passives"]["checked_rows"]["count"] != report["database"]["passives"]:
            raise ValueError("Archived passives count differs from the validation report")
        (output / "upstream-versions.json").write_bytes(sources)
        for key, doc in (("patch-gate", gate), ("validation", report), ("manifest", manifest)):
            (output / f"{key}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    manifest = archive_run(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_REPOSITORY_ID"], args.run_id, args.output)
    print("CATALOGUE_ARCHIVE", json.dumps({
        "run_id": manifest["run_id"],
        "patch": manifest["sources"]["CDN"]["patch"],
        "version_key": manifest["version_key"],
        "databases": {key: row["checked_rows"] for key, row in manifest["databases"].items()},
    }))
