"""Cross-check the weapon sets in public Build Planner and Path of Building exports."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sqlite3


def passive_graph(db):
    by_internal = defaultdict(list)
    names = {}
    for passive_id, internal_id, name in db.execute("""
        SELECT id, json_extract(graph_json, '$.id'), json_extract(graph_json, '$.name')
        FROM passives WHERE graph_json IS NOT NULL
    """):
        if internal_id:
            by_internal[internal_id].append(passive_id)
        names[passive_id] = name
    return by_internal, names


def planner_allocations(profile, by_internal):
    grouped = defaultdict(set)
    for entry in profile["build_planner_passives"]:
        row = {"id": entry} if isinstance(entry, str) else entry
        if "level_interval" in row:
            raise ValueError("Use a single-level export for a character snapshot")
        matches = by_internal[row["id"]]
        if len(matches) != 1:
            raise ValueError(f"Ambiguous or missing passive ID {row['id']}")
        raw_set = row.get("weapon_set")
        if raw_set is not None and (type(raw_set) is not int or not 0 <= raw_set <= 3):
            raise ValueError(f"Unsupported raw weapon set {raw_set}")
        grouped[raw_set].add(matches[0])
    return grouped


def reconcile_weapon_sets(grouped, pob):
    expected = {int(key): set(nodes) for key, nodes in pob["weapon_set_nodes"].items()}
    raw_sets = {key: nodes for key, nodes in grouped.items() if key is not None}
    if set(expected) != {1, 2, 3}:
        raise ValueError("Expected three explicit PoB weapon sets")
    expected = {key: nodes for key, nodes in expected.items() if nodes}
    matches = [offset for offset in (0, 1) if {key + offset: nodes for key, nodes in raw_sets.items()} == expected]
    if not matches:
        raise ValueError("Planner and PoB weapon-set passive IDs differ")
    return {
        "planner_to_pob_offset": matches[0] if raw_sets else None,
        "planner_raw_sets": {str(key): len(nodes) for key, nodes in sorted(raw_sets.items())},
        "planner_indices_outside_documented_range": sorted(set(raw_sets) - {0, 1, 2}),
    }


def weapon_base_class(db, name):
    if name is None:
        return None
    rows = db.execute("""
        SELECT DISTINCT json_extract(c.raw_json, '$.Id')
        FROM source_rows b
        JOIN source_rows c ON c.table_name = 'ItemClasses'
          AND c.row_index = json_extract(b.raw_json, '$.ItemClass')
        WHERE b.table_name = 'BaseItemTypes' AND json_extract(b.raw_json, '$.Name') = ?
    """, (name,)).fetchall()
    if len(rows) != 1:
        raise ValueError(f"Ambiguous or missing weapon base {name}")
    return rows[0][0]


def verify_profile(profile, graph, names, passives, equipment, tracked_ids):
    planner = planner_allocations(profile, graph)
    pob = profile["pob"]
    sets = reconcile_weapon_sets(planner, pob)
    class_start = passives.execute(
        "SELECT passive_id FROM class_start_mapping WHERE class_index = ?", (pob["class_index"],)
    ).fetchone()
    if class_start is None:
        raise ValueError(f"Missing class start for {profile['profile']}")
    planned_nodes = set().union(*planner.values())
    pob_nodes = set(pob["nodes"])
    anoint_nodes = planned_nodes - pob_nodes
    pob_extra_nodes = pob_nodes - planned_nodes
    if (len(anoint_nodes) > 1 or any(names[node] != pob["anointed_passive"] for node in anoint_nodes)
            or not pob_extra_nodes <= {class_start[0]}):
        raise ValueError(f"Unexplained passive differences for {profile['profile']}")

    weapon_sets = []
    for set_id, bases in sorted(pob["weapon_bases"].items()):
        number = int(set_id)
        classes = [weapon_base_class(equipment, base) for base in bases]
        weapon_sets.append({
            "set": number, "bases": bases, "item_classes": classes,
            "dual_one_hand_swords": classes == ["One Hand Sword", "One Hand Sword"],
            "passive_count": len(pob["weapon_set_nodes"][set_id]),
            "skill_bindings": [skill for skill in pob["skill_bindings"] if number in skill["weapon_sets"]],
        })

    return {
        "profile": profile["profile"], "source_url": profile["source_url"],
        "snapshot": profile["source_snapshot"], "level": profile["level"],
        "listed_skill": profile["listed_skill"], "pob_tree_version": pob["tree_version"],
        "pob_selected_weapon_set": pob["selected_weapon_set"], "weapon_sets": weapon_sets,
        "planner_passive_count": len(planned_nodes), "pob_passive_count": len(pob_nodes),
        "planner_only_anoint_nodes": sorted(anoint_nodes), "pob_only_class_start_nodes": sorted(pob_extra_nodes),
        "tracked_passives_without_set_marker": [
            {"passive_id": node, "name": names[node]}
            for node in tracked_ids if node in planner[None]
        ],
        **sets,
    }


def audit(fixture, manifest, equipment, passives):
    if fixture["schema_version"] != 1:
        raise ValueError("Unsupported public build profile evidence")
    sources = manifest["sources"]
    expected = sources["CDN"]["patch"], sources["GGG"]["sha"]
    if expected != (fixture["catalogue_cdn_patch"], fixture["graph_revision"]):
        return {"status": "ARCHIVE_CONTEXT_REVIEW_REQUIRED", "catalogue_cdn_patch": expected[0], "graph_revision": expected[1]}
    graph, names = passive_graph(passives)
    return {
        "status": "EXPORTS_CROSSCHECKED", "observed_on": fixture["observed_on"],
        "catalogue_cdn_patch": expected[0], "graph_revision": expected[1],
        "observed_game_patch": fixture["observed_game_patch"],
        "profiles": [
            verify_profile(profile, graph, names, passives, equipment, fixture["tracked_passive_ids"])
            for profile in fixture["profiles"]
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("equipment", type=Path)
    parser.add_argument("passives", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with (sqlite3.connect(args.equipment.resolve().as_uri() + "?mode=ro", uri=True) as equipment,
          sqlite3.connect(args.passives.resolve().as_uri() + "?mode=ro", uri=True) as passives):
        report = audit(json.loads(args.fixture.read_text()), json.loads(args.manifest.read_text()), equipment, passives)
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(encoded + "\n")
        print("BUILD_PROFILES", json.dumps({
            "status": report["status"],
            "profiles": len(report.get("profiles", [])),
            "dual_one_hand_sets": {
                p["profile"]: [s["set"] for s in p["weapon_sets"] if s["dual_one_hand_swords"]]
                for p in report.get("profiles", [])
            },
        }))
    else:
        print(encoded)
