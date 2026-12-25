"""Raw quality references; no certified quality formula."""
import json
import sqlite3

def build(db):
    db.execute("""CREATE TABLE IF NOT EXISTS quality_stat_reference(
        source_row INTEGER, variant TEXT, ordinal INTEGER, effect_row INTEGER,
        stat_row INTEGER, stat_id TEXT, raw_permille_json TEXT,
        scope_json TEXT, status TEXT,
        PRIMARY KEY(source_row,variant,ordinal))""")
    db.execute("DELETE FROM quality_stat_reference")
    stats={i:json.loads(raw).get("Id") for i,raw in db.execute("SELECT row_index,raw_json FROM source_rows WHERE table_name='Stats'")}
    effects={i for i, in db.execute("SELECT row_index FROM source_rows WHERE table_name='GrantedEffects'")}
    counts={"pairs":0,"misaligned":0,"unresolved":0}
    for i,raw in db.execute("SELECT row_index,raw_json FROM source_rows WHERE table_name='GrantedEffectQualityStats'"):
        m=json.loads(raw)
        for variant,a,b,scope in [("normal","Stats","StatsValuesPermille","ApplyToStatSets"),("alternate","AltStats","AltStatValuesPermille","AltApplyToStatSets")]:
            x,y=m.get(a),m.get(b)
            if not isinstance(x,list) or not isinstance(y,list) or len(x)!=len(y):
                counts["misaligned"]+=1
                continue
            for n,(s,v) in enumerate(zip(x,y)):
                sid=stats.get(s) if type(s) is int else None
                valid=bool(sid) and type(m.get("GrantedEffect")) is int and m["GrantedEffect"] in effects and type(v) is int
                counts["pairs"]+=1
                counts["unresolved"]+=int(not valid)
                db.execute("INSERT INTO quality_stat_reference VALUES(?,?,?,?,?,?,?,?,?)",(i,variant,n,m.get("GrantedEffect"),s if type(s) is int else None,sid,json.dumps(v),json.dumps(m.get(scope)),"REFERENCE_CANDIDATE" if valid else "UNVERIFIED"))
    db.execute("CREATE INDEX IF NOT EXISTS idx_quality_effect ON quality_stat_reference(effect_row)")
    db.commit()
    return {"counts":counts,"certified":False,"scope":"raw permille field, no conversion or alternate activation assumptions"}

if __name__=="__main__":
    import sys
    with sqlite3.connect(sys.argv[1]) as db:
        print(json.dumps(build(db)))
