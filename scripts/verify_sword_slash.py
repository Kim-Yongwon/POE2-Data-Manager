"""Replay Sword Slash panels separately from measured combat events."""
import json
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1] / "data/evidence/in-game"
CASE = "2026-12-27-sword-slash.json"
TABS = {"strike", "blood_wave", "shockwave", "sand_disc"}


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"), parse_float=D)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def cents(value):
    return value.quantize(D(".01"), rounding=ROUND_HALF_UP)


def check_tab(name, tab, crit, bonus):
    # Reconstruct from displayed weapon ranges only. No rescaling for the belt,
    # repeated disc contacts, bleed or assumed overlap with the initial strike.
    means = []
    for hand, chance, extra in zip(tab["hands"], crit, bonus, strict=True):
        require(0 <= chance <= 100, "invalid critical chance")
        parts = [hand[key] for key in ("physical", "lightning", "cold") if key in hand]
        for pair in [hand["total"], *parts]:
            require(len(pair) == 2 and 0 <= pair[0] <= pair[1], name + ": range")
        require([sum(pair[i] for pair in parts) for i in (0, 1)] == hand["total"],
                name + ": elemental and physical breakdown")
        means.append(D(sum(hand["total"])) / 2 * (1 + D(chance) * extra / 10000))
    require(len(means) == 2, "dual wield requires two hands")
    estimate = sum(means) / 2
    delta = estimate - tab["average_hit"]
    # Integer endpoints and hidden precision: report the residual, never fit it.
    require(abs(delta) <= D(".01"), name + ": average hit outside one cent")
    result = {"from_ranges": str(estimate), "hit_residual": str(delta),
              "hit_exact_to_cent": cents(estimate) == tab["average_hit"]}
    if name == "shockwave":
        require(all(tab[k] is None for k in ("dps", "aps", "attack_time_s")),
                "do not invent shockwave frequency")
        return dict(result, dps=None)
    require(tab["aps"] > 0 and cents(1 / tab["aps"]) == tab["attack_time_s"],
            name + ": attack interval")
    dps = cents(tab["average_hit"] * tab["aps"])
    require(dps == tab["dps"], name + ": displayed DPS mismatch")
    return dict(result, dps=str(dps))


def rage_review(case):
    ref = case["rage_reference"]
    body = read(ref["loadout"])["equipment"]["body_armour"]
    allocated = set(read(ref["passives"])["allocated_node_ids"])
    def subtotal(key):
        require(set(map(int, ref[key])) <= allocated, "missing rage allocation")
        return sum(ref[key].values())
    normal = body["rage_when_hit_by_enemy"] + subtotal("on_hit")
    cap = ref["base_max"] + body["maximum_rage"] + subtotal("maximum")
    require(cap == case["character"]["rage_max"], "rage cap mismatch")
    before, after = ref["readings"]
    candidate = normal + body["rage_when_critically_hit_by_enemy"]
    require(0 <= before <= cap and 0 <= after <= cap, "invalid rage reading")
    isolated = ref["critical_confirmed"] is True and ref["isolated_hit_confirmed"] is True
    return {"observation_status": ref["observation_status"], "normal_candidate": normal, "cap": cap, "delta": after - before,
            "stacking_candidate": candidate, "consistent": min(cap, before+candidate) == after,
            "independent_uncapped_critical": isolated and before + candidate < cap and after < cap}


def timing(sample):
    """Frame indices of consecutive attack starts. Switch precedes starts[i]."""
    frames, i, fps = sample["starts"], sample["switch_index"], sample["fps"]
    require(sample["event"] == "attack_start" and fps > 0, "need attack starts and positive fps")
    require(isinstance(i, int) and 3 <= i <= len(frames)-3, "need two intervals on each side")
    require(all(type(v) is int and v >= 0 for v in frames), "invalid frame")
    gaps = [b-a for a, b in zip(frames, frames[1:])]
    require(min(gaps) > 0, "duplicate or unordered starts")
    return {"before_median_frames": median(gaps[:i-1]), "crossing_frames": gaps[i-1],
            "first_after_frames": gaps[i], "after_median_frames": median(gaps[i:]),
            "fps": fps, "after_aps": fps / median(gaps[i:])}


def check():
    case = read(CASE)
    require(case["hand_order"] == ["main", "off"] and set(case["tabs"]) == TABS, "tab scope")
    require(case["gem_level"] + case["modifier_levels"] == case["effective_level"], "level")
    tabs = {name: check_tab(name, tab, case["crit_pct"], case["crit_bonus_pct"])
            for name, tab in case["tabs"].items()}
    return {"scope": "tooltip arithmetic only", "tabs": tabs, "rage": rage_review(case),
            "timings": [timing(s) for s in case["timing_samples"]]}


if __name__ == "__main__":
    print(json.dumps(check(), default=str))
