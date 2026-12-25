"""Compare the catalogue's active skill references and review observed item grants."""
import argparse
import json
from pathlib import Path
import sqlite3


COVERAGE_VIEW = """
CREATE VIEW active_skill_reference_coverage AS
WITH reverse_counts AS (
    SELECT active_row, count(*) AS links
    FROM reverse_active_effect_reference GROUP BY active_row
),
forward_counts AS (
    SELECT source_row,
           sum(status = 'REFERENCE_CANDIDATE') AS candidates,
           sum(status = 'AMBIGUOUS') AS ambiguities
    FROM interaction_reference
    WHERE source_table = 'ActiveSkills' AND field = 'GrantedEffect'
      AND target_table = 'GrantedEffects'
    GROUP BY source_row
)
SELECT a.row_index AS active_row,
       json_extract(a.raw_json, '$.Id') AS active_id,
       json_extract(a.raw_json, '$.DisplayedName') AS display_name,
       json_extract(a.raw_json, '$.GrantedEffect') AS forward_value,
       coalesce(r.links, 0) AS reverse_links,
       coalesce(f.candidates, 0) AS forward_candidates,
       CASE
           WHEN r.links > 0 THEN 'REVERSE_CANDIDATE'
           WHEN f.candidates > 0 THEN 'FORWARD_CANDIDATE_ONLY'
           WHEN f.ambiguities > 0 THEN 'AMBIGUOUS_FORWARD'
           WHEN coalesce(trim(json_extract(a.raw_json, '$.GrantedEffect')), '') IN ('', '[]')
               THEN 'NO_FORWARD_VALUE'
           ELSE 'UNRESOLVED_FORWARD'
       END AS status
FROM source_rows a
LEFT JOIN reverse_counts r ON r.active_row = a.row_index
LEFT JOIN forward_counts f ON f.source_row = a.row_index
WHERE a.table_name = 'ActiveSkills'
"""


def records(db, query, params=()):
    return [dict(row) for row in db.execute(query, params)]


def compare_names(db):
    return records(db, """
        SELECT c.forward_active_row, c.reverse_active_row, c.effect_row, c.effect_id,
               f.active_id AS forward_active_id, r.active_id AS reverse_active_id,
               f.display_name AS forward_display_name, r.display_name AS reverse_display_name,
               CASE
                   WHEN coalesce(f.display_name, '') = '' OR coalesce(r.display_name, '') = '' THEN 'MISSING_NAME'
                   WHEN f.display_name = r.display_name THEN 'SAME_NAME'
                   ELSE 'DIFFERENT_NAME'
               END AS display_name_relation
        FROM active_effect_reference_comparison c
        JOIN active_skill_reference_coverage f ON f.active_row = c.forward_active_row
        JOIN active_skill_reference_coverage r ON r.active_row = c.reverse_active_row
        WHERE c.status = 'DIFFERENT_ACTIVE_ROW'
        ORDER BY c.forward_active_row, c.ordinal
    """)


def skill_cases(db, case_data):
    results = []
    for case in case_data:
        candidates = records(db, """
            SELECT r.active_row, r.effect_row, r.effect_id,
                   json_extract(w.raw_json, '$.Id') AS weapon_requirement,
                   json_extract(l.raw_json, '$.AttackSpeedMultiplier') AS level_attack_speed_modifier
            FROM reverse_active_effect_reference r
            JOIN source_rows a ON a.table_name = 'ActiveSkills' AND a.row_index = r.active_row
            LEFT JOIN source_rows w ON w.table_name = 'ActiveSkillWeaponRequirement'
              AND w.row_index = json_extract(a.raw_json, '$.WeaponRequirements')
            LEFT JOIN (
                SELECT lr.target_row, level.row_index, level.raw_json
                FROM reference_candidates lr
                JOIN source_rows level ON level.table_name = lr.source_table AND level.row_index = lr.source_row
                WHERE lr.target_table = 'GrantedEffects' AND lr.source_table = 'GrantedEffectsPerLevel'
                  AND lr.field = 'GrantedEffect' AND json_extract(level.raw_json, '$.Level') = ?
            ) l ON l.target_row = r.effect_row
            WHERE r.active_id = ?
            ORDER BY r.effect_row, l.row_index
        """, (case["effective_level"], case["active_skill_id"]))
        expected = [candidate for candidate in candidates if candidate["effect_id"] == case["effect_id"]]
        observed_speed = case.get("observed_base_attack_speed_percent")
        matches_speed = None
        if observed_speed is not None and len(expected) == 1:
            modifier = expected[0]["level_attack_speed_modifier"]
            matches_speed = modifier is not None and 100 + modifier == observed_speed
        results.append({
            "observed_name": case["observed_name"],
            "active_skill_id": case["active_skill_id"],
            "expected_effect_id": case["effect_id"],
            "status": "REFERENCE_CANDIDATE" if len(expected) == 1 and matches_speed is not False else "REVIEW_REQUIRED",
            "matches_observed_speed": matches_speed,
            "candidates": candidates,
        })
    return results


def item_cases(db, cases):
    cutlass = cases["cutlass"]
    implicit = records(db, """
        SELECT i.source_row AS base_item_row, i.target_row AS mod_row, json_extract(m.raw_json, '$.Id') AS mod_id
        FROM reference_candidates i
        JOIN source_rows b ON b.table_name = i.source_table AND b.row_index = i.source_row
        JOIN source_rows m ON m.table_name = i.target_table AND m.row_index = i.target_row
        WHERE i.source_table = 'BaseItemTypes' AND i.field = 'Implicit_Mods' AND i.target_table = 'Mods'
          AND json_extract(b.raw_json, '$.Id') = ? AND json_extract(m.raw_json, '$.Id') = ?
    """, (cutlass["base_item_id"], cutlass["implicit_mod_id"]))
    displayed_variants = records(db, """
        SELECT a.active_id, a.active_row, r.effect_id
        FROM active_skill_reference_coverage a
        LEFT JOIN reverse_active_effect_reference r ON r.active_row = a.active_row
        WHERE a.display_name = ? ORDER BY a.active_row, r.effect_row
    """, (cutlass["display_name"],))
    siege = cases["siege_grant"]
    hypotheses = records(db, """
        SELECT h.source_row AS grant_row, h.target_table, h.target_row, h.target_id, h.status
        FROM granted_skill_dependency m
        JOIN granted_skill_dependency h ON h.source_table = m.source_table AND h.source_row = m.source_row
        WHERE m.source_table = 'ModGrantedSkills' AND m.field = 'Mod' AND m.target_table = 'Mods'
          AND m.target_id = ? AND h.field = 'Skill'
        ORDER BY h.source_row, h.target_table
    """, (siege["mod_id"],))
    return {
        "cutlass_implicit_matches": implicit,
        "parry_display_name_candidates": displayed_variants,
        "siege_grant_hypotheses": hypotheses,
        "siege_active_id_matches_capture": any(
            h["target_table"] == "ActiveSkills" and h["target_id"] == siege["active_skill_id"]
            for h in hypotheses
        ),
    }


def audit(database, cases):
    with sqlite3.connect(database.resolve().as_uri() + "?mode=rw", uri=True) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        db.execute("DROP VIEW IF EXISTS active_skill_reference_coverage")
        db.execute(COVERAGE_VIEW)
        coverage = dict(db.execute("SELECT status, count(*) FROM active_skill_reference_coverage GROUP BY status"))
        uncovered = records(db, """
            SELECT * FROM active_skill_reference_coverage
            WHERE reverse_links = 0 ORDER BY active_row
        """)
        name_review = compare_names(db)
        locations = skill_cases(db, cases["skills"])
        grants = item_cases(db, cases)
        assert sum(coverage.values()) == db.execute(
            "SELECT count(*) FROM source_rows WHERE table_name = 'ActiveSkills'"
        ).fetchone()[0]
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    return {
        "certified": False,
        "active_skill_coverage": coverage,
        "without_reverse_reference": uncovered,
        "different_active_rows": name_review,
        "observed_skill_cases": locations,
        "observed_item_cases": grants,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue_directory", type=Path)
    parser.add_argument("case_file", type=Path)
    args = parser.parse_args()
    report = audit(args.catalogue_directory / "optional-catalog.sqlite", json.loads(args.case_file.read_text()))
    (args.catalogue_directory / "skill-reference-coverage-audit.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    print("SKILL_REFERENCE_COVERAGE", json.dumps({
        "coverage": report["active_skill_coverage"],
        "different_active_rows": len(report["different_active_rows"]),
        "observed_skill_cases": {case["active_skill_id"]: case["status"] for case in report["observed_skill_cases"]},
        "siege_active_id_matches_capture": report["observed_item_cases"]["siege_active_id_matches_capture"],
    }))
