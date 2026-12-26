"""Check observed tooltip arithmetic, not a full build prediction."""
import json
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path

from pob_speed_candidate import alternating_rate, speed
from verify_character_snapshot import mapped_attack_speed

HISTORICAL_INCREASED_SOURCES = {"start_small": 9, "dual_wield_small": 9, "dual_wield_notable": 8, "brine_notable": 4}


def displayed_interval(value):
    """Bound nearest rounding using the digits visible in the tooltip."""
    value = D(value)
    half_unit = D(5).scaleb(value.as_tuple().exponent - 1)
    return value - half_unit, value + half_unit


def implied_aps_interval(dps, hit):
    dps_min, dps_max = displayed_interval(dps)
    hit_min, hit_max = displayed_interval(hit)
    return dps_min / hit_max, dps_max / hit_min

def check_speed_hypothesis(data):
    # Alternating attacks: average the time spent on each hand, not APS.
    a,b=(w["aps"] for w in data["weapons"])
    base=alternating_rate(a, b)
    skill=data["sword_slash"]["skill_base"]["attack_speed_multiplier"]
    # 26% is a rounded calibration hypothesis, NOT an independently sourced modifier.
    calibrated=D("0.26")
    t=data["tests"][0]
    rows=[]
    for state,inc in (("without",calibrated),("with",calibrated+D("0.15"))):
        predicted=base*skill*(1+inc)
        observed=t[state]["dps"]/t["average_hit"]
        rows.append({"state":state,"predicted_aps":str(predicted),"observed_implied_aps":str(observed),"relative_error":str((predicted/observed-1)*100)})
    # A mismatch is a diagnostic, not a reason to silently fit another coefficient.
    assert abs(base-D("1.5931"))<D("0.001")
    assert base == alternating_rate(b, a)
    assert alternating_rate(a, a) == a
    return {"status":"UNVERIFIED_HYPOTHESIS","base_aps":str(base),"skill_multiplier":str(skill),"calibrated_increased":str(calibrated),"comparisons":rows}

def audit_speed_sources(data):
    # Item tooltip APS already incorporates local weapon attack speed.
    local_weapon_increased = []
    for weapon in data["weapons"]:
        percent = weapon.get("local_attack_speed_increased_percent")
        local_weapon_increased.append(str(D(percent) / 100) if percent is not None else None)
    support_increased = D(data["support_modifier_value"])/100
    a,b = (w["aps"] for w in data["weapons"])
    base = alternating_rate(a, b)
    skill = data["sword_slash"]["skill_base"]["attack_speed_multiplier"]
    t = data["tests"][0]
    observed = {s:t[s]["dps"]/t["average_hit"] for s in ("without","with")}
    # Difference isolates the coefficient of the additive support, conditional on unchanged state.
    inferred_coefficient = (observed["with"]-observed["without"])/support_increased
    theoretical_coefficient = base*skill
    assert support_increased == D("0.15")
    return {"status":"PARTIAL_SOURCE_INVENTORY",
            "local_weapon_increased_already_in_display_aps":local_weapon_increased,
            "skill_base_multiplier":str(skill),
            "support_increased":str(support_increased),
            "unresolved_sources":["allocated passive modifiers","other support modifiers","stance and conditional effects","dual wield attack speed rule"],
            "inferred_additive_coefficient":str(inferred_coefficient),
            "hypothesis_coefficient":str(theoretical_coefficient),
            "coefficient_relative_difference_percent":str((inferred_coefficient/theoretical_coefficient-1)*100),
            "independent_prediction_certified":False}

def passive_speed_review(data, mapped_snapshot=None):
    skill = data["sword_slash"]["skill_base"]
    assert skill["alternating_weapons"], "The candidate comparison requires alternating weapons"
    gem_percent = (skill["attack_speed_multiplier"] - 1) * 100
    sources = mapped_attack_speed(mapped_snapshot) if mapped_snapshot else HISTORICAL_INCREASED_SOURCES
    baseline_increased = sum(sources.values())
    weapon_rates = [w["aps"] for w in data["weapons"]]
    lower_rates, upper_rates = zip(*(displayed_interval(rate) for rate in weapon_rates))
    test = data["tests"][0]

    def combined_rate(rates, increased):
        main, off = (speed(rate, gem_percent=gem_percent, increased=increased)["speed"] for rate in rates)
        return alternating_rate(main, off)

    comparisons = []
    for state, extra in (("without", 0), ("with", data["support_modifier_value"])):
        increased = baseline_increased + extra
        predicted = combined_rate(weapon_rates, increased)
        low = combined_rate(lower_rates, increased)
        high = combined_rate(upper_rates, increased)
        observed = test[state]["aps"]
        observed_low, observed_high = displayed_interval(observed)
        comparisons.append({
            "state": state,
            "predicted_aps": str(predicted),
            "observed_aps": str(observed),
            "error_percent": str((predicted / observed - 1) * 100),
            "weapon_rounding_interval": [str(low), str(high)],
            "observed_rounding_interval": [str(observed_low), str(observed_high)],
            "within_interval": low <= observed <= high,
            "intervals_overlap": max(low, observed_low) <= min(high, observed_high),
        })
    return {
        "status": "CAPTURE_MAPPED_INPUT_CANDIDATE" if mapped_snapshot else "PARTIAL_HISTORICAL_ALLOCATION",
        "model": "POB_WEAPON_ATTACK_SPEED_CANDIDATE",
        "source": "2026-12-26-passive-snapshot.json" if mapped_snapshot else "POE2_메디포토_패시브.md 2026-12-23",
        "sources_percent": sources,
        "tooltip_date": data["date"],
        "allocation_date": mapped_snapshot["observed_date"] if mapped_snapshot else "2026-12-23",
        "excluded_conditional_percent": [8, 20],
        "scope": "dual wield; comparison assumes the captured allocation also applied in the tooltip test",
        "comparisons": comparisons,
        "certified": False,
    }

def joint_speed_review(data, sources=HISTORICAL_INCREASED_SOURCES):
    """Test one shared coefficient against the displayed APS in both states."""
    test = data["tests"][0]
    inc = D(sum(sources.values())) / 100
    support = D(data["support_modifier_value"]) / 100
    intervals = {}
    for state, extra in (("without", D(0)), ("with", support)):
        factor = 1 + inc + extra
        aps_min, aps_max = displayed_interval(test[state]["aps"])
        intervals[state] = aps_min / factor, aps_max / factor

    lower_rates, upper_rates = zip(*(displayed_interval(w["aps"]) for w in data["weapons"]))
    multiplier = data["sword_slash"]["skill_base"]["attack_speed_multiplier"]
    weapon_min = alternating_rate(*lower_rates) * multiplier
    weapon_max = alternating_rate(*upper_rates) * multiplier
    lo = max(weapon_min, *(bounds[0] for bounds in intervals.values()))
    hi = min(weapon_max, *(bounds[1] for bounds in intervals.values()))
    return {
        "status": "COMPATIBLE" if lo <= hi else "INCOMPATIBLE",
        "assumed_increased": str(inc),
        "assumed_historical_increased": str(inc),
        "coefficient_intervals": {state: [str(lo), str(hi)] for state, (lo, hi) in intervals.items()},
        "weapon_coefficient_interval": [str(weapon_min), str(weapon_max)],
        "intersection": [str(lo), str(hi)],
        "scope": "nearest rounding of displayed skill and weapon APS, one coefficient, additive support",
        "certified": False,
    }

def check_support_scope(data):
    # Each test is a separate skill-local support attachment scenario.
    skills=[t["skill"] for t in data["tests"]]
    assert len(skills)==len(set(skills))
    def modifier(skill, attachments):
        return sum((v for target,v in attachments.items() if target==skill),D(0))
    value=D(data["support_modifier_value"])
    for target in skills:
        attachments={target:value}
        for skill in skills:
            assert modifier(skill,attachments)==(value if skill==target else 0)
    assert all(modifier(s,{k:value for k in skills})==value for s in skills)
    return {"scope":"direct supported-skill attack speed only","skills":skills,"cross_skill_leakage_tests":len(skills)**2,"same_support_on_distinct_skills_not_stacked":True,"global_secondary_effects":"not modeled","status":"SYNTHETIC_SCOPE_TEST"}

def check():
    data=json.loads(Path("data/evidence/in-game/2026-12-25-attack-speed-baseline.json").read_text(),parse_float=D)
    assert data["support_modifier_operator"]=="increased"
    assert data["support_modifier_value"]==15
    results=[]
    for t in data["tests"]:
        attack_time_observations = 0
        displayed_dps_matches = {}
        for state in ("without","with"):
            v=t[state]
            intervals = [implied_aps_interval(v["dps"], t["average_hit"]), displayed_interval(v["aps"])]
            if "attack_time_seconds" in v:
                time_min, time_max = displayed_interval(v["attack_time_seconds"])
                intervals.append((1 / time_max, 1 / time_min))
                attack_time_observations += 1
            assert max(lo for lo, _ in intervals) <= min(hi for _, hi in intervals), (t["skill"], state, intervals)
            reconstructed_dps = (v["aps"] * t["average_hit"]).quantize(D("0.01"), rounding=ROUND_HALF_UP)
            displayed_dps_matches[state] = reconstructed_dps == v["dps"]
        ratio=t["with"]["dps"]/t["without"]["dps"]
        assert 1<ratio<D("1.15")
        results.append({
            "skill": t["skill"],
            "dps_ratio": str(ratio),
            "display_aps_consistent": True,
            "attack_time_observations": attack_time_observations,
            "dps_reproduced_from_displayed_aps_and_hit": displayed_dps_matches,
        })
    expected=(D(1146)*(1+D("0.0875")*D("1.15"))+D("1730.5")*(1+D("0.0625")*D("1.15")))/2
    assert abs(expected-data["tests"][0]["average_hit"])<=D("0.01")
    c=data["character"]
    assert 218+54==c["item_armour"]
    assert 204+49+48+154==c["item_evasion"]
    assert 53+198+32==c["ward"]
    report={"tests":results,"alternating_hit_expected":str(expected),"equipment_totals_match":True,"scope":"tooltip consistency and observed component sums only; no independently predicted attack speed or full DPS"}
    report["speed_hypothesis"]=check_speed_hypothesis(data)
    report["speed_source_audit"]=audit_speed_sources(data)
    passive_record = Path("data/evidence/in-game/2026-12-26-passive-snapshot.json")
    snapshot = json.loads(passive_record.read_text()) if passive_record.is_file() else None
    if snapshot and snapshot.get("allocation_mapping_status") != "CAPTURE_MAPPED":
        snapshot = None
    report["passive_speed_review"] = passive_speed_review(data, snapshot)
    report["joint_speed_review"] = joint_speed_review(data, report["passive_speed_review"]["sources_percent"])
    report["support_scope"]=check_support_scope(data)
    print(json.dumps(report,ensure_ascii=False))
    return report

if __name__=="__main__":
    check()
