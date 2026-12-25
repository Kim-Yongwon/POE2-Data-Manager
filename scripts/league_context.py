"""League identity is independent of patch and observation time."""
import sqlite3

def initialize(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS league(
      league_id TEXT PRIMARY KEY, name TEXT NOT NULL, parent_league_id TEXT REFERENCES league(league_id),
      mode TEXT NOT NULL, starts_at TEXT, ends_at TEXT, source_ref TEXT NOT NULL,
      status TEXT NOT NULL CHECK(status IN ('UNVERIFIED','VERIFIED')));
    CREATE TABLE IF NOT EXISTS patch_snapshot(
      snapshot_id TEXT PRIMARY KEY, displayed_version TEXT, client_version TEXT,
      source_sha TEXT NOT NULL, captured_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS league_patch(
      league_id TEXT REFERENCES league(league_id), snapshot_id TEXT REFERENCES patch_snapshot(snapshot_id),
      source_ref TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('UNVERIFIED','VERIFIED')),
      PRIMARY KEY(league_id,snapshot_id));
    CREATE TABLE IF NOT EXISTS build_observation_context(
      observation_id TEXT PRIMARY KEY, league_id TEXT REFERENCES league(league_id),
      snapshot_id TEXT REFERENCES patch_snapshot(snapshot_id), observed_at TEXT NOT NULL,
      source_ref TEXT NOT NULL);
    """)
def comparable(db, first, second):
    q="""SELECT o.league_id,o.snapshot_id,l.status,p.status
    FROM build_observation_context o LEFT JOIN league l ON l.league_id=o.league_id
    LEFT JOIN league_patch p ON p.league_id=o.league_id AND p.snapshot_id=o.snapshot_id
    WHERE o.observation_id=?"""
    a,b=(db.execute(q,(x,)).fetchone() for x in (first,second))
    if not a or not b or any(x[2:]!=('VERIFIED','VERIFIED') or not all(x[:2]) for x in (a,b)):
        return 'UNVERIFIED_CONTEXT'
    return 'SAME_CONTEXT' if a[:2]==b[:2] else 'CROSS_CONTEXT'
if __name__=='__main__':
    db=sqlite3.connect(':memory:')
    db.execute('PRAGMA foreign_keys=ON')
    initialize(db)
    assert comparable(db,'a','b')=='UNVERIFIED_CONTEXT'
    db.execute("INSERT INTO league VALUES('synthetic','Synthetic',NULL,'trade',NULL,NULL,'fixture','VERIFIED')")
    db.execute("INSERT INTO patch_snapshot VALUES('p',NULL,'test','fixture','2026-01-01')")
    db.execute("INSERT INTO league_patch VALUES('synthetic','p','fixture','VERIFIED')")
    for x in ('a','b'):
        db.execute("INSERT INTO build_observation_context VALUES(?,'synthetic','p','2026-01-01','fixture')",(x,))
    assert comparable(db,'a','b')=='SAME_CONTEXT'
    db.execute("UPDATE league_patch SET status='UNVERIFIED'")
    assert comparable(db,'a','b')=='UNVERIFIED_CONTEXT'
    print('synthetic league context checks passed')


def initialize_item_context(db):
    initialize(db)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS item_league_evidence(
      evidence_id TEXT PRIMARY KEY, item_id TEXT NOT NULL,
      league_id TEXT NOT NULL REFERENCES league(league_id),
      snapshot_id TEXT NOT NULL REFERENCES patch_snapshot(snapshot_id),
      kind TEXT NOT NULL CHECK(kind IN ('ORIGIN','ACQUISITION','POSSESSION')),
      allowed INTEGER NOT NULL CHECK(allowed IN (0,1)),
      source_ref TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('VERIFIED','UNVERIFIED')));
    CREATE INDEX IF NOT EXISTS idx_item_league ON item_league_evidence(item_id,snapshot_id,kind);
    """)
def infer_item_context(db, item_ids, snapshot_id, league_ids, *, kind='POSSESSION', universe_complete=False):
    if kind not in ('ORIGIN','ACQUISITION','POSSESSION'):
        raise ValueError('invalid evidence kind')
    items=set(item_ids)
    leagues=set(league_ids)
    if not items or not leagues:
        return {'status':'UNVERIFIED_CONTEXT','candidates':sorted(leagues)}
    possible=set(leagues)
    conflicts=[]
    unknown=[]
    for league in sorted(leagues):
        for item in sorted(items):
            values={v for v, in db.execute("""SELECT e.allowed FROM item_league_evidence e
              JOIN league l ON l.league_id=e.league_id
              JOIN league_patch p ON p.league_id=e.league_id AND p.snapshot_id=e.snapshot_id
              WHERE e.item_id=? AND e.snapshot_id=? AND e.league_id=? AND e.kind=?
              AND e.status='VERIFIED' AND l.status='VERIFIED' AND p.status='VERIFIED'""",(item,snapshot_id,league,kind))}
            if len(values)>1: conflicts.append((item,league))
            elif values=={0}: possible.discard(league)
            elif not values: unknown.append((item,league))
    status='CONFLICT' if conflicts else 'NO_MATCH' if not possible and universe_complete else 'UNIQUE_CONTEXT' if universe_complete and len(possible)==1 and not any(l in possible for _,l in unknown) else 'UNVERIFIED_CONTEXT'
    return {'status':status,'candidates':sorted(possible),'unknown':unknown,'conflicts':conflicts,'universe_complete':universe_complete,'kind':kind}

def test_item_context():
    db=sqlite3.connect(':memory:')
    db.execute('PRAGMA foreign_keys=ON')
    initialize_item_context(db)
    for l in ('standard','season'):
        db.execute("INSERT INTO league VALUES(?,?,NULL,'trade',NULL,NULL,'fixture','VERIFIED')",(l,l))
    db.execute("INSERT INTO patch_snapshot VALUES('p',NULL,'test','fixture','2026-01-01')")
    for l in ('standard','season'):
        db.execute("INSERT INTO league_patch VALUES(?,'p','fixture','VERIFIED')",(l,))
    for i,l,k,a in [('1','season','ORIGIN',1),('2','standard','POSSESSION',1),('3','season','POSSESSION',1)]:
        db.execute("INSERT INTO item_league_evidence VALUES(?,'item',?,'p',?,?,'fixture','VERIFIED')",(i,l,k,a))
    assert infer_item_context(db,['item'],'p',['standard','season'],universe_complete=True)['status']=='UNVERIFIED_CONTEXT'
    db.execute("INSERT INTO item_league_evidence VALUES('4','new','standard','p','POSSESSION',0,'fixture','VERIFIED')")
    db.execute("INSERT INTO item_league_evidence VALUES('5','new','season','p','POSSESSION',1,'fixture','VERIFIED')")
    assert infer_item_context(db,['new'],'p',['standard','season'],universe_complete=True)['status']=='UNIQUE_CONTEXT'
    assert infer_item_context(db,['new'],'p',['standard','season'])['status']=='UNVERIFIED_CONTEXT'
    print('synthetic item league checks passed')

if __name__=='__main__':
    test_item_context()
