"""Read-only bridge from raw catalog to provisional eligibility.
Numeric enum and family references are deliberately not guessed.
"""
import json
import sqlite3
from crafting_eligibility import Candidate, eligibility

def decode(raw):
    return json.loads(raw)

def screen(db, *, domain, item_level, free_slots, occupied_families):
    query = """SELECT row_id,mod_id,domain_json,generation_json,level_json,
               families_json,restrictions_json FROM crafting_mods ORDER BY row_id"""
    for row, mod, d, g, level, families, restrictions in db.execute(query):
        d,g,level,families,restrictions = map(decode,(d,g,level,families,restrictions))
        # Raw identifiers have no certified mapping; do not infer semantics.
        candidate = Candidate(None,None,None,None)
        result = eligibility(candidate,domain=domain,item_level=item_level,
                             free_slots=free_slots,occupied_families=occupied_families)
        yield {"row_id":row,"mod_id":mod,"raw":{"domain":d,"generation":g,
               "level":level,"families":families,"restrictions":restrictions},
               "screen":result,"mapping_status":"UNVERIFIED"}

def audit(db):
    counts = {"rows":0,"unverified":0,"excluded":0}
    shapes = {}
    enums = {"domain":{}, "generation":{}}
    levels = {}
    family_counts = {}
    restriction_counts = {}
    for entry in screen(db,domain=None,item_level=None,free_slots={},occupied_families=None):
        counts["rows"] += 1
        counts[entry["screen"]["status"].lower()] += 1
        raw = entry["raw"]
        for key in enums:
            token = json.dumps(raw[key],sort_keys=True)
            enums[key][token] = enums[key].get(token,0)+1
        token = json.dumps(raw["level"],sort_keys=True)
        levels[token] = levels.get(token,0)+1
        for key, counts_by_size in (("families",family_counts),("restrictions",restriction_counts)):
            value = raw[key]
            size = str(len(value)) if isinstance(value,list) else "unknown"
            counts_by_size[size] = counts_by_size.get(size,0)+1
        for key,value in raw.items():
            label = key + ":" + type(value).__name__
            shapes[label] = shapes.get(label,0)+1
    return {"counts":counts,"raw_shapes":shapes,"enum_counts":enums,"level_counts":levels,"family_sizes":family_counts,"restriction_sizes":restriction_counts,"certified":False}

if __name__ == "__main__":
    import sys
    from pathlib import Path
    if len(sys.argv)==2:
        with sqlite3.connect(Path(sys.argv[1]).resolve().as_uri()+"?mode=ro",uri=True) as db:
            print(json.dumps(audit(db),sort_keys=True))
    else:
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE crafting_mods(row_id,mod_id,domain_json,generation_json,level_json,families_json,restrictions_json)")
            db.execute("INSERT INTO crafting_mods VALUES(?,?,?,?,?,?,?)",(1,"test","1","2","40","[3]","null"))
            result=audit(db)
            assert result["counts"]=={"rows":1,"unverified":1,"excluded":0}
            assert result["raw_shapes"]["domain:int"]==1
            assert result["enum_counts"] == {"domain":{"1":1},"generation":{"2":1}}
            assert result["family_sizes"] == {"1":1}
            assert result["restriction_sizes"] == {"unknown":1}
            assert not result["certified"]
        print("catalog bridge fixtures passed")
