"""Audit observed equipment and ordinary Cutlass affix candidates."""
import argparse
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
import sqlite3

from crafting_eligibility import Candidate, eligibility
from crafting_weights import ordered_weight


CASE_FILE = Path("data/evidence/in-game/2026-12-25-cutlass-crafting.json")
GENERATION = {1: "prefix", 2: "suffix"}
DAMAGE_TYPES = ("physical", "cold", "lightning", "fire", "chaos")


def weapon_comparison(equipment):
    comparison = {}
    for slot in ("main_hand", "off_hand"):
        weapon = equipment[slot]
        aps = Decimal(str(weapon["display_aps"]))
        damage = {}
        for kind in DAMAGE_TYPES:
            key = kind + "_damage"
            if key in weapon:
                low, high = weapon[key]
                damage[kind] = Decimal(low + high) * aps / 2
        comparison[slot] = {
            "name": weapon["name"],
            "display_aps": str(aps),
            "listed_damage_per_second": {kind: str(value.normalize()) for kind, value in damage.items()},
            "listed_damage_per_second_total": str(sum(damage.values()).normalize()) if damage else None,
            "granted_skill": weapon.get("granted_skill"),
            "melee_skill_levels": weapon.get("melee_skill_levels"),
        }
    return comparison


def check_cutlass_display(case, weapon):
    reference = case["pob_reference"]
    quality = Decimal(weapon["quality_percent"]) / 100
    physical = (
        Decimal(case["observed_physical_damage_increased_percent"])
        + case["observed_socket_physical_damage_increased_percent"]
    ) / 100
    displayed_physical = [
        int((Decimal(value) * (1 + quality) * (1 + physical)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        for value in reference["base_physical_damage"]
    ]
    displayed_aps = Decimal(str(reference["base_aps"])) * (1 + Decimal(weapon["weapon_attack_speed_increased_percent"]) / 100)
    assert displayed_physical == weapon["physical_damage"]
    assert displayed_aps == Decimal(str(weapon["display_aps"]))
    return {"physical_damage": displayed_physical, "attacks_per_second": str(displayed_aps.normalize())}


def read_id_rows(db, table):
    return {
        row: json.loads(raw)["Id"]
        for row, raw in db.execute("SELECT row_index, raw_json FROM source_rows WHERE table_name=?", (table,))
    }


def audit_affixes(db, case):
    stat_ids = read_id_rows(db, "Stats")
    tag_ids = read_id_rows(db, "Tags")
    family_ids = read_id_rows(db, "ModFamily")
    tags = set(case["pob_reference"]["base_tags"])
    base_rows = db.execute(
        "SELECT raw_json FROM source_rows WHERE table_name='BaseItemTypes' AND json_extract(raw_json,'$.Id')=?",
        (case["base_id"],),
    ).fetchall()
    assert len(base_rows) == 1
    base = json.loads(base_rows[0][0])
    assert {tag_ids[tag] for tag in base["Tags"]} <= tags
    by_stats = {frozenset(affix["values"]): affix for affix in case["affix_cases"]}
    matches = {affix["name"]: [] for affix in case["affix_cases"]}
    rows = db.execute("SELECT raw_json FROM source_rows WHERE table_name='Mods' ORDER BY row_index")
    for raw, in rows:
        mod = json.loads(raw)
        if mod["Domain"] != base["ModDomain"] or mod["GenerationType"] not in GENERATION:
            continue
        stat_ranges = {
            stat_ids.get(mod[f"Stat{number}"]): mod[f"Stat{number}Value"]
            for number in range(1, 9) if mod.get(f"Stat{number}") is not None
        }
        case_affix = by_stats.get(frozenset(stat_ranges))
        if case_affix is None or not all(
            isinstance(stat_ranges[name], list) and len(stat_ranges[name]) == 2
            and stat_ranges[name][0] <= value <= stat_ranges[name][1]
            for name, value in case_affix["values"].items()
        ):
            continue
        weights = [(tag_ids.get(key), value) for key, value in zip(mod["SpawnWeight_Tags"], mod["SpawnWeight_Values"], strict=True)]
        weight = ordered_weight(weights, tags)
        families = frozenset(family_ids[key] for key in mod["Families"] if key in family_ids)
        if len(families) != len(set(mod["Families"])):
            families = None
        candidate = Candidate("item", GENERATION[mod["GenerationType"]], mod["Level"], families)
        screen = eligibility(
            candidate, domain="item", item_level=case["observed_item_level"],
            free_slots=case["observed_open_slots"], occupied_families=None,
        )
        matches[case_affix["name"]].append({
            "mod_id": mod["Id"],
            "slot": candidate.generation,
            "minimum_item_level": mod["Level"],
            "raw_families": sorted(families) if families is not None else None,
            "raw_item_class_restrictions": mod.get("CraftingItemClassRestrictions"),
            "first_weight": next(([tag, value] for tag, value in weights if tag in tags), None) if weight is not None else None,
            "base_tag_weight": weight,
            "item_screen": screen,
        })
    levels = []
    for affix in case["affix_cases"]:
        rows = matches[affix["name"]]
        positive = [row for row in rows if row["base_tag_weight"] is not None and row["base_tag_weight"] > 0]
        assert len(positive) == 1 and positive[0]["mod_id"] == affix["ordinary_match"], affix["name"]
        candidate = positive[0]
        assert candidate["slot"] == affix["prefix_or_suffix"]
        assert candidate["minimum_item_level"] == affix["minimum_item_level"]
        assert candidate["first_weight"] == affix["first_weight"]
        assert candidate["raw_item_class_restrictions"] == []
        excluded = affix.get("excluded_by_base_tags")
        if excluded:
            assert any(row["mod_id"] == excluded and row["base_tag_weight"] == 0 for row in rows)
        levels.append(candidate["minimum_item_level"])
    return {
        "scope": "ordinary mod hypotheses using the pinned Cutlass base tag profile",
        "base_tag_profile": sorted(tags),
        "item_level_lower_bound_if_ordinary_matches": max(levels),
        "observed_item_level": case["observed_item_level"],
        "displayed_requirement_level": case["displayed_requirement_level"],
        "affix_matches": matches,
    }


def run(case_path, catalogue=None, patch=None):
    case = json.loads(case_path.read_text())
    loadout = json.loads(Path(case["loadout_file"]).read_text())
    assert loadout["observed_date"] == case["observed_date"]
    weapon = loadout["equipment"][case["slot"]]
    assert weapon["source_image"] == case["tooltip_source"]
    report = {
        "observed_date": case["observed_date"],
        "equipment_comparison": weapon_comparison(loadout["equipment"]),
        "cutlass_display_replay": check_cutlass_display(case, weapon),
        "catalogue_status": "NOT_REQUESTED",
        "crafting_probability": None,
    }
    if catalogue and patch != case["catalogue_patch"]:
        report["catalogue_status"] = "PATCH_REVIEW_REQUIRED"
    elif catalogue:
        with sqlite3.connect(catalogue.resolve().as_uri() + "?mode=ro", uri=True) as db:
            report["ordinary_affix_review"] = audit_affixes(db, case)
        report["catalogue_status"] = "CANDIDATES_CROSSCHECKED"
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=Path, default=CASE_FILE)
    parser.add_argument("--catalogue", type=Path)
    parser.add_argument("--patch-file", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    patch = json.loads(args.patch_file.read_text())["patch"] if args.patch_file else None
    report = run(args.case, args.catalogue, patch)
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(encoded + "\n")
        summary = {
            "status": report["catalogue_status"],
            "observed_item_level": report.get("ordinary_affix_review", {}).get("observed_item_level"),
            "ordinary_affix_level_lower_bound": report.get("ordinary_affix_review", {}).get("item_level_lower_bound_if_ordinary_matches"),
            "affix_candidates": len(report.get("ordinary_affix_review", {}).get("affix_matches", {})),
        }
        print("EQUIPMENT_CRAFTING_AUDIT", json.dumps(summary))
    else:
        print(encoded)
