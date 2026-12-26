"""Verify the captured character baseline against the archived passive graph."""
from collections import defaultdict
import json
from pathlib import Path
import re
import sqlite3

from verify_passive_snapshot import verify


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = "data/evidence/in-game"


def read_json(path):
    return json.loads((ROOT / path).read_text())


def passive_graph_folder(snapshot):
    graph = snapshot["graph"]
    return ROOT / "archive/passives" / graph["source_commit"] / graph["database_sha256"]


def verify_allocations(snapshot):
    graph = snapshot["graph"]
    folder = passive_graph_folder(snapshot)
    verify(folder)
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["source"]["sha"] == graph["source_commit"]
    assert manifest["database_sha256"] == graph["database_sha256"]

    mapping = snapshot["mapping"]
    allocated = snapshot["allocated_node_ids"]
    regions = [node for nodes in mapping["regular_nodes_by_region"].values() for node in nodes]
    assert sorted(allocated) == sorted(regions) and len(allocated) == len(set(allocated))
    assert set(map(int, mapping["duelist_skill_override_ids"])) <= set(allocated)
    assert set(mapping["weapon_mastery_by_set"]) == {"I", "II", "III"}

    root = graph["class_start_id"]
    ascendancies = mapping["ascendancy_node_ids"]
    masteries = [node for node in mapping["weapon_mastery_by_set"].values() if node is not None]
    selected = {root, mapping["ascendancy_start_id"], *allocated, *ascendancies, *masteries}
    assert len(selected) == len(allocated) + len(ascendancies) + len(masteries) + 2
    with sqlite3.connect((folder / "passives.sqlite").as_uri() + "?mode=ro", uri=True) as db:
        names = {int(node): name for node, name in db.execute("SELECT id, name FROM nodes")}
        assert selected <= names.keys()
        attributes = [node for nodes in mapping["attribute_choices"].values() for node in nodes]
        assert sorted(attributes) == sorted(node for node in allocated if names[node] == "Attribute")

        neighbors = defaultdict(set)
        for a, b in db.execute("SELECT a, b FROM edges"):
            a, b = int(a), int(b)
            if a in selected and b in selected:
                neighbors[a].add(b)
                neighbors[b].add(a)
    pending = [root]
    reached = set()
    while pending:
        node = pending.pop()
        if node not in reached:
            reached.add(node)
            pending.extend(neighbors[node] - reached)
    assert reached == selected, sorted(selected - reached)
    return {"mapped_regular_nodes": len(allocated), "attribute_choices": len(attributes)}


def mapped_attack_speed(snapshot):
    """Read the recorded unconditional and dual-wield modifiers from the pinned graph."""
    sources = snapshot["mapping"]["attack_speed_tooltips"]
    weapon_condition = r" while \[DualWield\|Dual Wielding\]"
    base = r"(\d+)% increased \[Attack\] Speed"
    groups = {
        "allocated_unconditional": (sources["increased_attack_speed_nodes"], re.compile(base)),
        "allocated_dual_wield": (sources["increased_while_dual_wielding_nodes"], re.compile(base + weapon_condition)),
    }
    selected = [node for nodes, _ in groups.values() for node in nodes]
    assert len(selected) == len(set(selected)) and set(selected) <= set(snapshot["allocated_node_ids"])
    database = passive_graph_folder(snapshot) / "passives.sqlite"
    totals = {}
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as db:
        for name, (nodes, pattern) in groups.items():
            values = []
            for node in nodes:
                raw, = db.execute("SELECT raw FROM nodes WHERE id = ?", (str(node),)).fetchone()
                effects = [match for stat in json.loads(raw)["stats"] if (match := pattern.fullmatch(stat))]
                assert len(effects) == 1, (name, node)
                values.append(int(effects[0][1]))
            totals[name] = sum(values)
    return totals


def verify_loadout(loadout):
    baseline = read_json(loadout["combat_baseline"])
    character = baseline["character"]
    assert loadout["observed_date"] == baseline["date"]
    assert loadout["league"] == character["league"]
    assert loadout["character_level"] == character["level"]
    assert loadout["location"] == character["location"]
    equipment = loadout["equipment"]
    for slot, weapon in zip(("main_hand", "off_hand"), baseline["weapons"], strict=True):
        assert equipment[slot]["name"] == weapon["name"]
        assert equipment[slot]["display_aps"] == weapon["aps"]
        assert equipment[slot]["physical_damage"] == weapon["physical"]
    for tooltip_key, baseline_key in (("armour", "item_armour"), ("evasion", "item_evasion"), ("ward", "ward")):
        assert sum(item.get(tooltip_key, 0) for item in equipment.values()) == character[baseline_key]
    slash = baseline["sword_slash"]["skill_base"]
    melee_levels = sum(item.get("melee_skill_levels", 0) for item in equipment.values())
    assert melee_levels == slash["modifier_levels"]
    assert slash["gem_level"] + melee_levels == slash["effective_level"]
    return {"equipment_slots": len(equipment), "melee_skill_levels": melee_levels}


if __name__ == "__main__":
    profile = read_json("character/current/profile.json")
    snapshot = read_json(profile["records"]["passive_snapshot"])
    loadout = read_json(profile["records"]["loadout_snapshot"])
    assert snapshot["observed"]["unspent_general"] == profile["passives"]["unspent"]
    report = {**verify_allocations(snapshot), **verify_loadout(loadout)}
    assert profile["passives"]["capture_mapping"]["regular_node_count"] == report["mapped_regular_nodes"]
    print(json.dumps(report))
