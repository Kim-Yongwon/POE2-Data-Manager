"""Summarize dated public build observations using verified league and patch context."""
import argparse
import json
from pathlib import Path
import sqlite3

from league_context import EVIDENCE_PATH, comparable, load_lookup_evidence


def validate_recorded_allocations(capture):
    observed = capture.get("viewer_allocation")
    if not observed:
        return []
    snapshot = json.loads(Path(observed["evidence"]).read_text())
    if (snapshot["observed_date"] != observed["observed_on"]
            or snapshot["graph"]["source_commit"] != observed["graph_revision"]):
        raise ValueError("Recorded character allocation source differs")
    allocated = set(snapshot["allocated_node_ids"])
    for match in observed["expected_allocated"]:
        if match["passive_id"] not in allocated:
            raise ValueError(f"Missing recorded allocation for {match['name']}")
    return observed["expected_allocated"]


def reconcile_snapshots(capture, db):
    previous, latest = capture["snapshots"]
    reasons = []
    if previous["filters"] != latest["filters"]:
        reasons.append("FILTERS_DIFFER")
    if previous["shown_level_range"] != latest["shown_level_range"]:
        reasons.append("LEVEL_RANGES_DIFFER")
    for label, snapshot in (("previous", previous), ("latest", latest)):
        league = snapshot["filters"]["league"]
        patch = snapshot["verified_patch_snapshot"]
        db.execute(
            """INSERT INTO build_observation_context
               SELECT ?, league.league_id, patch_snapshot.snapshot_id, ?, ?
               FROM league CROSS JOIN patch_snapshot
               WHERE league.league_id=? AND patch_snapshot.snapshot_id=?""",
            (label, capture["observed_on"], snapshot["url"], league, patch),
        )
    context = comparable(db, "previous", "latest")
    if context != "SAME_CONTEXT":
        reasons.append(context)

    previous_metrics = {(row["kind"], row["name"]): row["rounded_percent"] for row in previous["metrics"]}
    deltas = []
    if not reasons:
        for row in latest["metrics"]:
            key = row["kind"], row["name"]
            if key in previous_metrics:
                deltas.append({**row, "change_percentage_points": row["rounded_percent"] - previous_metrics[key]})
    level = capture["viewer_baseline"]["character_level"]
    return {
        "observed_on": capture["observed_on"],
        "provider": capture["provider"],
        "status": "REVIEW_REQUIRED" if reasons else "COMPARABLE",
        "comparison_reasons": reasons,
        "snapshots": capture["snapshots"],
        "supplementary_cohorts": capture.get("supplementary_cohorts", []),
        "change_from_previous": deltas,
        "viewer_level": level,
        "viewer_recorded_allocations": validate_recorded_allocations(capture),
        "higher_level_reference": level < latest["shown_level_range"][0],
        "scope_notes": capture["scope_notes"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--league-evidence", type=Path, default=EVIDENCE_PATH)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    capture = json.loads(args.capture.read_text())
    with sqlite3.connect(":memory:") as db:
        db.execute("PRAGMA foreign_keys=ON")
        load_lookup_evidence(db, args.league_evidence)
        report = reconcile_snapshots(capture, db)
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(encoded + "\n")
        print("BUILD_COHORT", json.dumps({
            "status": report["status"], "reasons": report["comparison_reasons"],
            "sample_sizes": [s["sample_size"] for s in report["snapshots"]],
            "supplementary_sizes": [s["sample_size"] for s in report["supplementary_cohorts"]],
            "higher_level_reference": report["higher_level_reference"],
        }))
    else:
        print(encoded)
