"""Check observed tooltip arithmetic, not a full build prediction."""
import json
from decimal import Decimal as D
from pathlib import Path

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
    print(json.dumps(report,ensure_ascii=False))
    return report

if __name__=="__main__":
    check()
