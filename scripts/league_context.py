"""League identity is independent of patch and observation time."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import unicodedata


EVIDENCE_PATH = Path("data/league-context/poe2-1.0.1.json")
NEWS_STATUS = Path("data/league-news-status.json")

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
def test_build_context():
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


def normalize_item_name(name):
    return " ".join(unicodedata.normalize("NFKC", name).casefold().split())


def load_lookup_evidence(db, evidence_path):
    raw = evidence_path.read_bytes()
    data = json.loads(raw)
    if data["schema_version"] != 1:
        raise ValueError("Unsupported league evidence version")

    initialize_item_context(db)
    snapshot = data["snapshot"]
    refs = data["sources"]
    snapshot_id = snapshot["id"]
    db.execute("INSERT INTO patch_snapshot VALUES(?,?,?,?,?)", (
        snapshot_id, snapshot["displayed_version"], None,
        hashlib.sha256(raw).hexdigest(), snapshot["reviewed_at"],
    ))
    for league in data["leagues"]:
        ref = refs[league["source"]]
        db.execute("INSERT INTO league VALUES(?,?,NULL,'trade',?,?,?,'VERIFIED')", (
            league["id"], league["name"], league.get("starts_at"), league.get("ends_at"), ref,
        ))
        db.execute("INSERT INTO league_patch VALUES(?,?,?,'VERIFIED')", (league["id"], snapshot_id, ref))
    item_ids = {item["id"] for item in data["items"]}
    for index, row in enumerate(data["evidence"]):
        if row["item"] not in item_ids or type(row["allowed"]) is not bool:
            raise ValueError("Invalid item league evidence")
        db.execute("INSERT INTO item_league_evidence VALUES(?,?,?,?,?,?,?,'VERIFIED')", (
            str(index), row["item"], row["league"], snapshot_id, row["kind"], row["allowed"], refs[row["source"]],
        ))
    return data


def lookup_item_context(db, evidence, names, kind):
    requested = {normalize_item_name(name) for name in names}
    ids_by_name = {}
    for item in evidence["items"]:
        for name in [item["id"], item["name"], *item.get("aliases", [])]:
            key = normalize_item_name(name)
            ids_by_name.setdefault(key, set()).add(item["id"])
    labels = {league["id"]: league["name"] for league in evidence["leagues"]}
    unresolved = sorted(name for name in requested if len(ids_by_name.get(name, ())) != 1)
    if not requested or unresolved:
        return {"status": "UNVERIFIED_CONTEXT", "unresolved_items": unresolved, "candidates": sorted(labels.values())}

    item_ids = set().union(*(ids_by_name[name] for name in requested))
    result = infer_item_context(db, item_ids, evidence["snapshot"]["id"], labels, kind=kind, universe_complete=True)
    candidates = result["candidates"]
    supports = {}
    for league in candidates:
        found = [
            row for row in evidence["evidence"]
            if row["league"] == league and row["kind"] == kind and row["allowed"] and row["item"] in item_ids
        ]
        if {row["item"] for row in found} == item_ids:
            supports[league] = sorted({evidence["sources"][row["source"]] for row in found})
    if result["status"] == "UNVERIFIED_CONTEXT" and kind in ("ORIGIN", "ACQUISITION") and len(supports) == 1:
        result["status"] = "SUPPORTED_CONTEXT"
    result["candidates"] = [labels[league] for league in candidates]
    result["supported"] = {labels[league]: sources for league, sources in supports.items()}
    result["items"] = sorted(item_ids)
    return result


def check_source_freshness(snapshot, upstream, news, now):
    if upstream["CDN"]["patch"] != snapshot["checked_cdn_patch"]:
        return "PATCH_REVIEW_REQUIRED", []
    if news.get("status") != "CHECKED" or news.get("client_patch_at_check") != upstream["CDN"]["patch"]:
        return "ANNOUNCEMENT_CHECK_UNAVAILABLE", []
    checked = datetime.fromisoformat(news["last_success_at"])
    if not timedelta(0) <= now - checked <= timedelta(hours=14):
        return "ANNOUNCEMENT_CHECK_STALE", []
    reviewed = datetime.fromisoformat(snapshot["reviewed_at"])
    notices = [row for row in news["announcements"] if datetime.fromisoformat(row["published_at"]) > reviewed]
    if notices or datetime.fromisoformat(news["oldest_published_at"]) > reviewed:
        return "ANNOUNCEMENT_REVIEW_REQUIRED", notices
    return "CHECKED", []


def audit_catalogue(path, evidence, detected_patch):
    snapshot = evidence["snapshot"]
    if detected_patch != snapshot["checked_cdn_patch"]:
        return {"status": "PATCH_REVIEW_REQUIRED", "patch": detected_patch}
    matched = []
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as catalogue:
        for item in evidence["items"]:
            if "catalogue_row" not in item:
                continue
            row = catalogue.execute(
                "SELECT raw_json FROM source_rows WHERE table_name='BaseItemTypes' AND row_index=?",
                (item["catalogue_row"],),
            ).fetchone()
            entry = json.loads(row[0]) if row else {}
            if entry.get("Id") != item["id"] or entry.get("Name") != item["name"]:
                raise ValueError(f"Catalogue identity differs for {item['name']}")
            matched.append({"name": item["name"], "id": item["id"], "row": item["catalogue_row"]})
    return {"status": "CATALOGUE_IDENTITIES_MATCH", "patch": detected_patch, "items": matched}


def audit_lookup(db, evidence, catalogue, detected_patch):
    matches = audit_catalogue(catalogue, evidence, detected_patch)
    if matches["status"] == "PATCH_REVIEW_REQUIRED":
        return matches
    results = []
    for name, kind, expected in evidence["lookup_examples"]:
        result = lookup_item_context(db, evidence, [name], kind)
        if result["status"] != expected:
            raise ValueError(f"Unexpected {kind} lookup for {name}: {result}")
        results.append({"name": name, "kind": kind, **result})
    return {**matches, "lookups": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=EVIDENCE_PATH)
    parser.add_argument("--item", action="append", help="Exact item name or ID. Repeat for multiple items.")
    parser.add_argument("--kind", choices=("ORIGIN", "ACQUISITION", "POSSESSION"), default="ACQUISITION")
    parser.add_argument("--historical", action="store_true", help="Use the dated evidence without a current claim.")
    parser.add_argument("--audit-catalogue", type=Path)
    parser.add_argument("--patch-file", type=Path, help="CDN gate JSON accompanying --audit-catalogue.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not args.item and not args.audit_catalogue:
        test_build_context()
        test_item_context()
        return

    with sqlite3.connect(":memory:") as db:
        db.execute("PRAGMA foreign_keys=ON")
        evidence = load_lookup_evidence(db, args.evidence)
        if args.audit_catalogue:
            if not args.patch_file:
                parser.error("--audit-catalogue requires --patch-file")
            detected_patch = json.loads(args.patch_file.read_text())["patch"]
            report = audit_lookup(db, evidence, args.audit_catalogue, detected_patch)
        else:
            result = lookup_item_context(db, evidence, args.item, args.kind)
            snapshot = evidence["snapshot"]
            if args.historical:
                freshness, notices = "HISTORICAL", []
            else:
                upstream = json.loads(Path("data/upstream-versions.json").read_text())
                news = json.loads(NEWS_STATUS.read_text()) if NEWS_STATUS.exists() else {}
                freshness, notices = check_source_freshness(snapshot, upstream, news, datetime.now(timezone.utc))
            report = {
                "snapshot": snapshot,
                "query_kind": args.kind,
                "freshness": freshness,
                "status": result["status"] if freshness in ("CHECKED", "HISTORICAL") else "REVIEW_REQUIRED",
                "evidence_result": result,
                "new_announcements": notices,
            }
    encoded = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(encoded + "\n")
        print("LEAGUE_CONTEXT", json.dumps({
            "status": report["status"], "patch": report.get("patch"),
            "lookups": len(report.get("lookups", [])), "items": len(report.get("items", [])),
        }))
    else:
        print(encoded)


if __name__ == "__main__":
    main()
