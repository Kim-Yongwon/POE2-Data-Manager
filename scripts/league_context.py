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
