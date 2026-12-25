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

def audit_speed_sources(data):
    # Item tooltip APS already incorporates local weapon attack speed.
    local_weapon_increased = [D("0.10"), D("0.10")]
    support_increased = D(data["support_modifier_value"])/100
    a,b = (w["aps"] for w in data["weapons"])
    base = 2/(1/a+1/b)
    skill = data["sword_slash"]["skill_base"]["attack_speed_multiplier"]
    t = data["tests"][0]
    observed = {s:t[s]["dps"]/t["average_hit"] for s in ("without","with")}
    # Difference isolates the coefficient of the additive support, conditional on unchanged state.
    inferred_coefficient = (observed["with"]-observed["without"])/support_increased
    theoretical_coefficient = base*skill
    assert local_weapon_increased == [D("0.10"),D("0.10")]
    assert support_increased == D("0.15")
    return {"status":"PARTIAL_SOURCE_INVENTORY",
            "local_weapon_increased_already_in_display_aps":[str(x) for x in local_weapon_increased],
            "skill_base_multiplier":str(skill),
            "support_increased":str(support_increased),
            "unresolved_sources":["allocated passive modifiers","other support modifiers","stance and conditional effects","dual wield attack speed rule"],
            "inferred_additive_coefficient":str(inferred_coefficient),
            "hypothesis_coefficient":str(theoretical_coefficient),
            "coefficient_relative_difference_percent":str((inferred_coefficient/theoretical_coefficient-1)*100),
            "independent_prediction_certified":False}

def passive_speed_review(data):
    # Historical allocation record, not a certified current snapshot.
    sources={"start_small":9,"dual_wield_small":9,"dual_wield_notable":8,"brine_notable":4}
    inc=D(sum(sources.values()))/100
    a,b=(w["aps"] for w in data["weapons"])
    skill=data["sword_slash"]["skill_base"]["attack_speed_multiplier"]
    t=data["tests"][0]
    rows=[]
    for state,extra in (("without",D(0)),("with",D(data["support_modifier_value"])/100)):
        def calc(x,y): return 2/(1/x+1/y)*skill*(1+inc+extra)
        pred=calc(a,b)
        observed=t[state]["dps"]/t["average_hit"]
        low=calc(a-D(".005"),b-D(".005"))
        high=calc(a+D(".005"),b+D(".005"))
        rows.append({"state":state,"predicted_aps":str(pred),"observed_aps":str(observed),"error_percent":str((pred/observed-1)*100),"weapon_rounding_interval":[str(low),str(high)],"within_interval":low<=observed<=high})
    return {"status":"PARTIAL_HISTORICAL_ALLOCATION","source":"POE2_메디포토_패시브.md 2026-12-23","sources_percent":sources,"excluded_conditional_percent":[8,20],"latest_change":"독을 바른 무기 allocated; effect and intervening nodes not verified","comparisons":rows,"certified":False}

def joint_speed_review(data):
    """Test whether one shared coefficient can reproduce both observations."""
    t=data["tests"][0]
    inc=D(".30")
    support=D(data["support_modifier_value"])/100
    # DPS and average hit displayed to two decimals; allow half-unit rounding.
    intervals={}
    for state,extra in (("without",D(0)),("with",support)):
        d=t[state]["dps"]; h=t["average_hit"]
        factor=1+inc+extra
        intervals[state]=((d-D(".005"))/(h+D(".005"))/factor,
                          (d+D(".005"))/(h-D(".005"))/factor)
    lo=max(x[0] for x in intervals.values())
    hi=min(x[1] for x in intervals.values())
    return {"status":"COMPATIBLE" if lo<=hi else "INCOMPATIBLE",
            "assumed_historical_increased":str(inc),
            "coefficient_intervals":{k:[str(v) for v in x] for k,x in intervals.items()},
            "intersection":[str(lo),str(hi)],
            "scope":"same coefficient, additive support, unchanged average hit; not certified current allocation"}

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
    report["speed_source_audit"]=audit_speed_sources(data)
    report["passive_speed_review"]=passive_speed_review(data)
    report["joint_speed_review"]=joint_speed_review(data)
    report["support_scope"]=check_support_scope(data)
    print(json.dumps(report,ensure_ascii=False))
    return report

if __name__=="__main__":
    check()
