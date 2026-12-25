"""Provisional arithmetic kernel; not a certified POE2 damage formula."""
from dataclasses import dataclass
from decimal import Decimal as D

@dataclass(frozen=True)
class Modifier:
    id: str
    operator: str
    value: D
    status: str = "UNVERIFIED"
    skill_id: str | None = None
    weapon_set: int | None = None
    requires: frozenset = frozenset()

def evaluate(base, modifiers, *, skill_id, weapon_set, conditions=frozenset(), fixture=False):
    flat, additive, factor = D(0), D(0), D(1)
    excluded, applied = [], []
    seen = set()
    for m in modifiers:
        if m.id in seen:
            raise ValueError("duplicate modifier identity")
        seen.add(m.id)
        if m.status != ("SYNTHETIC_TEST" if fixture else "VERIFIED"):
            excluded.append((m.id,"verification")); continue
        if m.skill_id is not None and m.skill_id != skill_id:
            excluded.append((m.id,"skill")); continue
        if m.weapon_set is not None and m.weapon_set != weapon_set:
            excluded.append((m.id,"weapon_set")); continue
        if not m.requires <= conditions:
            excluded.append((m.id,"condition")); continue
        v = m.value
        if not v.is_finite(): raise ValueError("nonfinite modifier")
        if m.operator == "flat": flat += v
        elif m.operator == "increased": additive += v
        elif m.operator == "reduced": additive -= v
        elif m.operator == "more": factor *= 1+v/100
        elif m.operator == "less": factor *= 1-v/100
        else: raise ValueError("unsupported operator")
        applied.append(m.id)
    return {"value":(D(str(base))+flat)*(1+additive/100)*factor,
            "applied":applied,"excluded":excluded,
            "certified_game_prediction":False}

if __name__ == "__main__":
    mods=[Modifier("support","increased",D(15),"SYNTHETIC_TEST","slash"),
          Modifier("set","more",D(20),"SYNTHETIC_TEST",weapon_set=2),
          Modifier("unknown","more",D(99))]
    assert evaluate(100,mods,skill_id="slash",weapon_set=2,fixture=True)["value"]==D(138)
    assert evaluate(100,mods,skill_id="other",weapon_set=1,fixture=True)["value"]==D(100)
    assert evaluate(100,mods,skill_id="slash",weapon_set=2)["value"]==D(100)
    print("modifier scope fixtures passed")
