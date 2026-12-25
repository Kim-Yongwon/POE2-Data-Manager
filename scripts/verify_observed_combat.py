"""Check observed tooltip arithmetic, not a full build prediction."""
import json
from decimal import Decimal as D
from pathlib import Path



def check_speed_hypothesis(data):
    # Alternating attacks: average the time spent on each hand, not APS.
    a,b=(w["aps"] for w in data["weapons"])
    base=2/(1/a+1/b)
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
    assert base==2/(1/b+1/a)
    assert 2/(1/a+1/a)==a
    return {"status":"UNVERIFIED_HYPOTHESIS","base_aps":str(base),"skill_multiplier":str(skill),"calibrated_increased":str(calibrated),"comparisons":rows}

def check():
    data=json.loads(Path("data/evidence/in-game/2026-12-25-attack-speed-baseline.json").read_text(),parse_float=D)
    assert data["support_modifier_operator"]=="increased"
    assert data["support_modifier_value"]==15
    results=[]
    for t in data["tests"]:
        for state in ("without","with"):
            v=t[state]
            implied=v["dps"]/t["average_hit"]
            assert abs(implied-v["aps"])<=D("0.0051"), (t["skill"],state,implied)
        ratio=t["with"]["dps"]/t["without"]["dps"]
        assert 1<ratio<D("1.15")
        results.append({"skill":t["skill"],"dps_ratio":str(ratio),"display_aps_consistent":True})
    expected=(D(1146)*(1+D("0.0875")*D("1.15"))+D("1730.5")*(1+D("0.0625")*D("1.15")))/2
    assert abs(expected-data["tests"][0]["average_hit"])<=D("0.01")
    c=data["character"]
    assert 218+54==c["item_armour"]
    assert 204+49+48+154==c["item_evasion"]
    assert 53+198+32==c["ward"]
    report={"tests":results,"alternating_hit_expected":str(expected),"equipment_totals_match":True,"scope":"tooltip consistency and observed component sums only; no independently predicted attack speed or full DPS"}
    report["speed_hypothesis"]=check_speed_hypothesis(data)
    print(json.dumps(report,ensure_ascii=False))
    return report

if __name__=="__main__":
    check()
