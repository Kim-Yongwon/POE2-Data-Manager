"""Provisional crafting arithmetic, not verified game eligibility."""
from fractions import Fraction

def ordered_weight(entries, tags):
    """First matching tag, including zero; unknown input must not be skipped."""
    tags = frozenset(tags)
    for tag, weight in entries:
        if tag is None or type(weight) is not int or weight < 0:
            return None
        if tag in tags:
            return weight
    return None

def distribution(candidates, *, pool_complete=False):
    """Only calculate for a caller-supplied complete eligible pool."""
    if pool_complete is not True:
        return None
    candidates = list(candidates)
    ids=set()
    for key, weight in candidates:
        if key is None or (isinstance(key, str) and not key.strip()):
            return None
        if key in ids:
            raise ValueError("duplicate candidate")
        ids.add(key)
        if type(weight) is not int or weight < 0:
            return None
    total=sum(w for _,w in candidates)
    return {k:Fraction(w,total) for k,w in candidates} if total else None

if __name__ == "__main__":
    assert ordered_weight([("sword",0),("default",100)],{"sword","default"})==0
    assert ordered_weight([("axe",50),("default",100)],{"sword","default"})==100
    assert ordered_weight([(None,0),("default",100)],{"default"}) is None
    assert distribution([("a",100),("b",300),("c",0)], pool_complete=True)=={"a":Fraction(1,4),"b":Fraction(3,4),"c":Fraction(0)}
    assert distribution([("a",None)], pool_complete=True) is None
    assert distribution(iter([("a",100),("b",300)]), pool_complete=True)=={"a":Fraction(1,4),"b":Fraction(3,4)}
    assert distribution([(None,100)], pool_complete=True) is None
    assert distribution([(" ",100)], pool_complete=True) is None
    assert ordered_weight([("axe",50),("sword",20)],iter(["sword"]))==20
    assert distribution([("a",0)], pool_complete=True) is None
    assert distribution([("a",-1)], pool_complete=True) is None
    assert distribution([("a",100)]) is None
    print("crafting weight fixtures passed")
