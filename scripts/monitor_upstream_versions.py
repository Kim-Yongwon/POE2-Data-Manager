"""Record upstream revisions and request missing repository validation runs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import urllib.request

from discover_client_patch import discover_patch


VERSION_FILE = Path("data/upstream-versions.json")
VERSION_ARCHIVE = Path("archive/upstream")
VALIDATION_ARCHIVE = Path("archive/upstream-validation")
PASSIVE_ARCHIVE = Path("archive/passives")
UPSTREAM = {
    "GGG": "grindinggear/poe2-skilltree-export",
    "PoB": "PathOfBuildingCommunity/PathOfBuilding-PoE2",
}


def version_bytes(versions):
    return (json.dumps(versions, indent=2, sort_keys=True) + "\n").encode()


def record_versions(versions):
    encoded = version_bytes(versions)
    key = hashlib.sha256(encoded).hexdigest()
    VERSION_ARCHIVE.mkdir(parents=True, exist_ok=True)
    snapshot = VERSION_ARCHIVE / (key + ".json")
    try:
        with snapshot.open("xb") as file:
            file.write(encoded)
    except FileExistsError:
        if snapshot.read_bytes() != encoded:
            raise ValueError("Established upstream snapshot differs")
    VERSION_FILE.write_bytes(encoded)
    return key


def collect_versions():
    token = os.environ["GH_TOKEN"]
    versions = {}
    for name, repository in UPSTREAM.items():
        request = urllib.request.Request(
            f"https://api.github.com/repos/{repository}/commits?per_page=1",
            headers={
                "User-Agent": "POE2-Data-Manager",
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
            },
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            commit = json.load(response)[0]
        if not re.fullmatch(r"[a-f0-9]{40}", commit["sha"]):
            raise ValueError(f"Invalid {name} revision")
        versions[name] = {
            "repository": repository,
            "sha": commit["sha"],
            "date": commit["commit"]["committer"]["date"],
        }
    versions["CDN"] = discover_patch()
    return versions


def request_once(workflow, title, fields):
    command = [
        "gh", "run", "list", "--workflow", workflow, "--branch", "main",
        "--event", "workflow_dispatch", "--limit", "100", "--json", "displayTitle,status,conclusion,databaseId",
    ]
    runs = json.loads(subprocess.check_output(command, text=True))
    previous = next((run for run in runs if run["displayTitle"] == title), None)
    if previous is not None:
        return {"state": previous["conclusion"] or previous["status"], "run_id": previous["databaseId"]}
    request = ["gh", "workflow", "run", workflow, "--ref", "main"]
    for field, value in fields.items():
        request.extend(("--raw-field", f"{field}={value}"))
    subprocess.run(request, check=True)
    return {"state": "REQUESTED"}


def request_validation(versions):
    key = hashlib.sha256(version_bytes(versions)).hexdigest()
    ggg = versions["GGG"]["sha"]
    if (VALIDATION_ARCHIVE / (key + ".json")).exists():
        client = {"state": "ARCHIVED"}
    else:
        client = request_once(
            "client-cdn.yml", f"Client CDN discovery {key}",
            {"version_key": key, "expected_patch": versions["CDN"]["patch"]},
        )
    if list((PASSIVE_ARCHIVE / ggg).glob("*/manifest.json")):
        passives = {"state": "ARCHIVED"}
    else:
        passives = request_once("passive-archive.yml", f"Durable passive archive {ggg}", {"expected_ggg": ggg})
    return {"version_key": key, "cdn_validation": client, "passive_archive": passives}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("record", "request"))
    args = parser.parse_args()
    if args.command == "record":
        revisions = collect_versions()
        version_key = record_versions(revisions)
        print("UPSTREAM_VERSION", json.dumps({"version_key": version_key, "sources": revisions}))
    else:
        print("UPSTREAM_VALIDATION", json.dumps(request_validation(json.loads(VERSION_FILE.read_text()))))
