"""Compare observed combat conditions without certifying trigger or damage behaviour."""
import json

from verify_character_snapshot import read_json


def check_conditions(required, state):
    values = [state.get(condition) for condition in required]
    if False in values:
        return "CONDITIONS_NOT_MET"
    if None in values:
        return "UNKNOWN"
    return "CONDITIONS_MET"


def check():
    record = read_json("data/evidence/in-game/2026-12-25-combat-interactions.json")
    loadout = read_json(record["loadout"])
    passive = read_json(record["passive_snapshot"])
    effects = {effect["id"]: effect for effect in record["effects"]}
    assert len(effects) == len(record["effects"])
    assert all(effect["requires"] for effect in effects.values())

    for case in record["synthetic_checks"]:
        assert all(type(value) is bool for value in case["state"].values())
        for effect, expected in case["expected"].items():
            actual = check_conditions(effects[effect]["requires"], case["state"])
            assert actual == expected, (case["name"], effect, actual)

    equipment = loadout["equipment"]
    assert {skill["name"] for skill in loadout["skills"]} >= {"피 묻은 칼날", "흘려보내기"}
    assert equipment["off_hand"]["granted_skill"]["name"] == "흘려보내기"
    assert equipment["body_armour"]["rage_when_hit_by_enemy"] == effects["boar_enemy_hit"]["outcome"]["rage"]
    assert equipment["body_armour"]["rage_when_critically_hit_by_enemy"] == effects["boar_enemy_critical_hit"]["outcome"]["rage"]
    assert effects["daresso_ready_sword_skill"]["passive_node_id"] in passive["allocated_node_ids"]

    return {
        "status": "TOOLTIP_CONDITIONS_WITH_SYNTHETIC_CHECKS",
        "synthetic_cases": len(record["synthetic_checks"]),
        "effect_candidates": len(effects),
        "observation_dates": [loadout["observed_date"], passive["observed_date"]],
        "combines_effect_outcomes": False,
        "certified": False,
        "measurement_needed": record["measurement_needed"],
    }


if __name__ == "__main__":
    print("OBSERVED_INTERACTIONS", json.dumps(check(), ensure_ascii=False))
