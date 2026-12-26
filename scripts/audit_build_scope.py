"""Verify build reference examples against the archived client catalogue."""
import argparse
import json
from pathlib import Path
import sqlite3

from audit_skill_references import records


def audit_case(db, case):
    variants = records(db, """
        SELECT r.active_row, r.effect_row, r.effect_id,
               json_extract(a.raw_json, '$.DisplayedName') AS displayed_name,
               json_extract(e.raw_json, '$.MinionType') AS minion_type
        FROM reverse_active_effect_reference r
        JOIN source_rows a ON a.table_name = 'ActiveSkills' AND a.row_index = r.active_row
        JOIN source_rows e ON e.table_name = 'GrantedEffects' AND e.row_index = r.effect_row
        WHERE r.active_id = ? AND r.status = 'REFERENCE_CANDIDATE'
        ORDER BY r.effect_row
    """, (case["active"],))
    matches = [row for row in variants if row["effect_id"] == case["effect"]]
    if len(matches) != 1:
        raise ValueError(f"Expected one effect for {case['active']} and {case['effect']}")
    target = matches[0]
    active_row, effect_row = target["active_row"], target["effect_row"]
    requirements = records(db, """
        SELECT target_table, target_id
        FROM skill_requirement_reference
        WHERE source_table = 'ActiveSkills' AND source_row = ? AND status = 'REFERENCE_CANDIDATE'
        ORDER BY field, ordinal
    """, (active_row,))
    tags = [r["target_id"] for r in requirements if r["target_table"] == "ActiveSkillType"]
    weapons = [r["target_id"] for r in requirements if r["target_table"] == "ActiveSkillWeaponRequirement"]
    sets = records(db, """
        SELECT s.row_index, x.field, json_extract(s.raw_json, '$.Id') AS stat_set
        FROM reference_candidates x
        JOIN source_rows s ON s.table_name = x.target_table AND s.row_index = x.target_row
        WHERE x.source_table = 'GrantedEffects' AND x.source_row = ?
          AND x.target_table = 'GrantedEffectStatSets'
        ORDER BY x.field DESC, s.row_index
    """, (effect_row,))
    stat_ids = records(db, """
        SELECT DISTINCT x.source_row, x.field, json_extract(s.raw_json, '$.Id') AS stat_id
        FROM reference_candidates l
        JOIN reference_candidates x ON x.source_table = l.target_table AND x.source_row = l.target_row
        JOIN source_rows s ON s.table_name = x.target_table AND s.row_index = x.target_row
        WHERE l.source_table = 'GrantedEffects' AND l.source_row = ?
          AND l.target_table = 'GrantedEffectStatSets' AND x.target_table = 'Stats'
        ORDER BY x.source_row, x.field, stat_id
    """, (effect_row,))
    expected_weapons = [case["weapon"]] if case["weapon"] else []
    if (
        not set(case["tags"]) <= set(tags)
        or weapons != expected_weapons
        or not set(case["stat_sets"]) <= {r["stat_set"] for r in sets}
        or not set(case["stats"]) <= {r["stat_id"] for r in stat_ids}
    ):
        raise ValueError(f"Build reference changed for {case['active']}")
    levels = records(db, """
        SELECT level, json_extract(raw_json, '$.Reservation') AS reservation,
               json_extract(raw_json, '$.CostAmounts') AS cost_amounts
        FROM skill_level_lookup
        WHERE effect_row = ? AND level IN (1, 20)
        ORDER BY level, row_id
    """, (effect_row,))
    for row in levels:
        row["cost_amounts"] = json.loads(row["cost_amounts"]) if row["cost_amounts"] else None
    return {
        "use": case["use"], "active_id": case["active"], **target,
        "effect_variants": [r["effect_id"] for r in variants],
        "type_flags": tags, "weapon_requirements": weapons,
        "stat_sets": sets, "tested_stats": [r for r in stat_ids if r["stat_id"] in case["stats"]],
        "raw_resource_rows": levels,
    }


def audit(db, fixture, manifest):
    patch = manifest["sources"]["CDN"]["patch"]
    source = {"patch": patch, "source_run": manifest["run_id"], "version_key": manifest["version_key"]}
    if fixture["patch"] != patch:
        return {**source, "status": "PATCH_REVIEW_REQUIRED", "expected_patch": fixture["patch"]}
    samples = [audit_case(db, case) for case in fixture["cases"]]
    return {
        **source,
        "status": "REFERENCE_CANDIDATES",
        "scope": "Archived skill effects, weapon gates, stat sets and raw resource rows",
        "requires_game_evidence": ["actual damage", "skill timing", "resource use and effect stacking"],
        "samples": samples,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    fixture = json.loads(args.fixture.read_text())
    manifest = json.loads(args.manifest.read_text())
    with sqlite3.connect(args.catalogue.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        report = audit(db, fixture, manifest)
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(encoded + "\n")
        print("BUILD_SCOPE", json.dumps({
            "patch": report["patch"], "status": report["status"],
            "source_run": report["source_run"], "samples": len(report.get("samples", [])),
        }))
    else:
        print(encoded)
