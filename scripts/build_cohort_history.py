"""Summarize dated public build observations using verified league and patch context."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
import sqlite3
from urllib.parse import parse_qs, urlsplit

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


def public_query(snapshot):
    url = urlsplit(snapshot["url"])
    query = parse_qs(url.query, keep_blank_values=True)
    minimum, maximum = snapshot["shown_level_range"]
    if query.get("min-level") != [str(minimum)] or query.get("max-level") != [str(maximum)]:
        raise ValueError(f"Public URL level bounds differ for {snapshot['label']}")
    filters = {key: values for key, values in query.items() if key not in ("timemachine", "heatmap")}
    return url.netloc, url.path, filters


def metric_key(row):
    return row["kind"], row["name"], row.get("passive_id")


def compare_pair(previous, latest, context, *, query_match):
    reasons = []
    if previous["filters"] != latest["filters"]:
        reasons.append("FILTERS_DIFFER")
    if previous["shown_level_range"] != latest["shown_level_range"]:
        reasons.append("LEVEL_RANGES_DIFFER")
    if query_match is False and not reasons:
        reasons.append("PUBLIC_FILTERS_DIFFER")

    observed = []
    if not reasons:
        previous_metrics = {metric_key(row): row["rounded_percent"] for row in previous["metrics"]}
        for row in latest["metrics"]:
            earlier = previous_metrics.get(metric_key(row))
            if earlier is not None:
                change = Decimal(str(row["rounded_percent"])) - Decimal(str(earlier))
                observed.append({**row, "change_percentage_points": float(change)})
    if context != "SAME_CONTEXT":
        reasons.append(context)

    return {
        "previous_label": previous["label"], "latest_label": latest["label"],
        "status": "REVIEW_REQUIRED" if reasons else "COMPARABLE",
        "comparison_reasons": reasons,
        "displayed_rate_differences": observed,
        "change_from_previous": observed if not reasons else [],
    }


def reconcile_snapshots(capture, db):
    snapshots = capture["snapshots"]
    schema = capture["schema_version"]
    if schema not in (1, 2) or len(snapshots) < 2:
        raise ValueError("Unsupported cohort version or fewer than two snapshots")
    queries = [public_query(snapshot) for snapshot in snapshots] if schema == 2 else [None] * len(snapshots)
    for index, snapshot in enumerate(snapshots):
        league = snapshot["filters"]["league"]
        patch = snapshot["verified_patch_snapshot"]
        patch_source = snapshot.get("patch_source_ref")
        if schema == 2 and not patch_source:
            patch = None
        db.execute(
            """INSERT INTO build_observation_context
               SELECT ?, league.league_id, patch_snapshot.snapshot_id, ?, ?
               FROM league CROSS JOIN patch_snapshot
               WHERE league.league_id=? AND patch_snapshot.snapshot_id=?""",
            (str(index), capture["observed_on"], patch_source or snapshot["url"], league, patch),
        )
    comparisons = [
        compare_pair(previous, latest, comparable(db, str(index), str(index + 1)),
                     query_match=queries[index] == queries[index + 1])
        for index, (previous, latest) in enumerate(zip(snapshots, snapshots[1:]))
    ]
    latest_comparison = comparisons[-1]
    level = capture["viewer_baseline"]["character_level"]
    report = {
        "observed_on": capture["observed_on"],
        "provider": capture["provider"],
        "status": latest_comparison["status"],
        "comparison_reasons": latest_comparison["comparison_reasons"],
        "snapshots": snapshots,
        "supplementary_cohorts": capture.get("supplementary_cohorts", []),
        "change_from_previous": latest_comparison["change_from_previous"],
        "viewer_level": level,
        "viewer_recorded_allocations": validate_recorded_allocations(capture),
        "higher_level_reference": level < snapshots[-1]["shown_level_range"][0],
        "scope_notes": capture["scope_notes"],
    }
    if schema == 2:
        report["snapshot_comparisons"] = comparisons
    return report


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
