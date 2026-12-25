"""Provisional eligibility checks. Unknown rules never certify a pool."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Candidate:
    domain: str | None
    generation: str | None
    min_level: int | None
    families: frozenset[str] | None

def eligibility(candidate, *, domain, item_level, free_slots, occupied_families):
    """Return EXCLUDED or UNVERIFIED; no game eligibility certification."""
    reasons = []
    unknown = []
    if not isinstance(candidate.domain, str) or not candidate.domain.strip() or not isinstance(domain, str) or not domain.strip():
        unknown.append("domain")
    if type(candidate.min_level) is not int or candidate.min_level < 0 or type(item_level) is not int or item_level < 0:
        unknown.append("level")
    if candidate.generation not in ("prefix", "suffix"):
        unknown.append("generation")
    slots = free_slots.get(candidate.generation) if isinstance(free_slots, dict) and candidate.generation in ("prefix", "suffix") else None
    if type(slots) is not int or slots < 0:
        unknown.append("slots")
    valid_families = lambda v: isinstance(v, (set, frozenset)) and all(isinstance(x, str) and x.strip() for x in v)
    if not valid_families(candidate.families) or not valid_families(occupied_families):
        unknown.append("families")
    if 'domain' not in unknown and candidate.domain != domain:
        reasons.append("domain_mismatch")
    if 'level' not in unknown and item_level < candidate.min_level:
        reasons.append("level_requirement")
    if 'slots' not in unknown and slots == 0:
        reasons.append("no_free_slot")
    if 'families' not in unknown and candidate.families & occupied_families:
        reasons.append("family_overlap")
    return {"status": "EXCLUDED" if reasons else "UNVERIFIED", "reasons": reasons, "unknown": unknown, "certified": False}

if __name__ == "__main__":
    c = Candidate("weapon", "prefix", 40, frozenset({"physical"}))
    args = dict(domain="weapon", item_level=50, free_slots={"prefix":1}, occupied_families=frozenset())
    assert eligibility(c, **args)["status"] == "UNVERIFIED"
    assert eligibility(c, **(args | {"item_level":30}))["reasons"] == ["level_requirement"]
    assert eligibility(c, **(args | {"free_slots":{"prefix":0}}))["reasons"] == ["no_free_slot"]
    assert eligibility(c, **(args | {"occupied_families":{"physical"}}))["reasons"] == ["family_overlap"]
    assert eligibility(Candidate(None,None,None,None), **args)["status"] == "UNVERIFIED"
    assert eligibility(c, **(args | {"free_slots":None}))["unknown"] == ["slots"]
    assert eligibility(c, **(args | {"free_slots":{"prefix":False}}))["status"] == "UNVERIFIED"
    assert eligibility(c, **(args | {"item_level":-1}))["reasons"] == []
    assert eligibility(c, **(args | {"occupied_families":["physical"]}))["unknown"] == ["families"]
    print("provisional crafting eligibility fixtures passed")
