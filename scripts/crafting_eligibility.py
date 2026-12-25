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
    if candidate.domain is not None and domain is not None and candidate.domain != domain:
        reasons.append("domain_mismatch")
    if type(candidate.min_level) is int and type(item_level) is int and item_level < candidate.min_level:
        reasons.append("level_requirement")
    if candidate.generation in ("prefix", "suffix") and free_slots.get(candidate.generation) == 0:
        reasons.append("no_free_slot")
    if candidate.families is not None and occupied_families is not None and candidate.families & occupied_families:
        reasons.append("family_overlap")
    return {"status": "EXCLUDED" if reasons else "UNVERIFIED", "reasons": reasons, "certified": False}

if __name__ == "__main__":
    c = Candidate("weapon", "prefix", 40, frozenset({"physical"}))
    args = dict(domain="weapon", item_level=50, free_slots={"prefix":1}, occupied_families=frozenset())
    assert eligibility(c, **args)["status"] == "UNVERIFIED"
    assert eligibility(c, **(args | {"item_level":30}))["reasons"] == ["level_requirement"]
    assert eligibility(c, **(args | {"free_slots":{"prefix":0}}))["reasons"] == ["no_free_slot"]
    assert eligibility(c, **(args | {"occupied_families":{"physical"}}))["reasons"] == ["family_overlap"]
    assert eligibility(Candidate(None,None,None,None), **args)["status"] == "UNVERIFIED"
    print("provisional crafting eligibility fixtures passed")
