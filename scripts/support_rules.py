"""Provisional socket rules; not an in-game certification.
Reference: https://poe2db.tw/us/Support_Gems (reviewed 2026-12-26).
"""
from collections import Counter
from dataclasses import dataclass

@dataclass(frozen=True)
class Support:
    id: str
    categories: frozenset[str] | None
    lineage: bool | None
    global_persistent: bool | None
    compatible: bool | None

def validate(skills, *, lineage_extra=0):
    if type(lineage_extra) is not int or lineage_extra < 0:
        raise ValueError("invalid lineage allowance")
    errors, unknown = [], []
    lineage, persistent = Counter(), Counter()
    for skill, (capacity, gems) in skills.items():
        if len(gems) > capacity:
            errors.append((skill, "capacity"))
        categories = set()
        ids = set()
        for gem in gems:
            if gem.id in ids:
                errors.append((skill, "duplicate_id", gem.id))
            ids.add(gem.id)
            if gem.categories is None:
                unknown.append((skill, gem.id, "categories"))
            else:
                if categories & gem.categories:
                    errors.append((skill, "category_conflict", gem.id))
                categories.update(gem.categories)
            if gem.compatible is False:
                errors.append((skill, "incompatible", gem.id))
            for field in ("lineage", "global_persistent", "compatible"):
                if getattr(gem, field) is None:
                    unknown.append((skill, gem.id, field))
            if gem.lineage:
                lineage[gem.id] += 1
            if gem.global_persistent:
                persistent[gem.id] += 1
    errors.extend(("character", "lineage_limit", k) for k,v in lineage.items() if v > 1+lineage_extra)
    errors.extend(("character", "persistent_limit", k) for k,v in persistent.items() if v > 1)
    return {"status": "INVALID" if errors else "UNVERIFIED" if unknown else "PROVISIONAL_VALID",
            "errors": errors, "unknown": unknown, "certified": False}

if __name__ == "__main__":
    a=Support("a",frozenset({"speed"}),False,False,True)
    b=Support("b",frozenset({"speed"}),False,False,True)
    l=Support("l",frozenset({"lineage"}),True,False,True)
    u=Support("u",None,None,None,None)
    assert validate({"x":(2,[a,b])})["status"]=="INVALID"
    assert validate({"x":(1,[a]),"y":(1,[b])})["status"]=="PROVISIONAL_VALID"
    assert validate({"x":(1,[l]),"y":(1,[l])})["status"]=="INVALID"
    assert validate({"x":(1,[l]),"y":(1,[l])},lineage_extra=2)["status"]=="PROVISIONAL_VALID"
    assert validate({"x":(1,[u])})["status"]=="UNVERIFIED"
    print("support rule fixtures passed")
