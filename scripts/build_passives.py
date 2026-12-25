import json, sqlite3, urllib.request, zipfile, tempfile
from pathlib import Path
import hashlib, shutil, os

def build(output='build-output'):
    version=json.loads(Path('data/upstream-versions.json').read_text())['GGG']
    with tempfile.TemporaryDirectory() as tmp:
        archive=Path(tmp)/'ggg.zip'
        urllib.request.urlretrieve('https://codeload.github.com/'+version['repository']+'/zip/'+version['sha'],archive)
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            raw=json.loads(z.read('poe2-skilltree-export-'+version['sha']+'/data.json'))
        nodes={str(k):v for k,v in raw['nodes'].items() if str(k).isdigit() and isinstance(v,dict)}
        assert len(nodes)>1000
        edges=set()
        missing=set()
        for k,v in nodes.items():
            for field in ('in','out'):
                for target in v.get(field,[]):
                    t=str(target)
                    if t not in nodes: missing.add((k,t))
                    elif t!=k: edges.add(tuple(sorted((k,t))))
        assert len(edges)>1000
        assert not missing, sorted(missing)[:20]
        destination=Path(output).resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        out=Path(tmp)/'snapshot';out.mkdir()
        db=sqlite3.connect(out/'passives.sqlite')
        db.executescript('CREATE TABLE nodes(id TEXT PRIMARY KEY,name TEXT,raw TEXT NOT NULL); CREATE TABLE edges(a TEXT REFERENCES nodes(id),b TEXT REFERENCES nodes(id),PRIMARY KEY(a,b)); CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);')
        db.executemany('INSERT INTO nodes VALUES(?,?,?)',[(k,v.get('name',''),json.dumps(v,ensure_ascii=False)) for k,v in nodes.items()])
        db.executemany('INSERT INTO edges VALUES(?,?)',sorted(edges))
        db.execute('INSERT INTO metadata VALUES(?,?)',('source_sha',version['sha']))
        db.commit()
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
        db.close()
        summary={'source':version,'nodes':len(nodes),'edges':len(edges),'notables':sum(bool(v.get('isNotable')) for v in nodes.values()),'missing_edges':len(missing),'integrity':'ok','scope':'raw graph; class and allocation rules not validated'}
        (out/'manifest.json').write_text(json.dumps(summary,indent=2)+'\n')
        summary['database_sha256']=hashlib.sha256((out/'passives.sqlite').read_bytes()).hexdigest()
        (out/'manifest.json').write_text(json.dumps(summary,indent=2)+'\n')
        # Keep immutable revisions; refuse to replace a differing snapshot.
        revision=destination.parent/'snapshots'/version['sha']/summary['database_sha256']
        revision.parent.mkdir(parents=True,exist_ok=True)
        if not revision.exists():
            with tempfile.TemporaryDirectory(dir=revision.parent) as staging:
                candidate=Path(staging)/'snapshot'
                shutil.copytree(out,candidate)
                os.rename(candidate,revision)
        for name in ('passives.sqlite','manifest.json'):
            if (revision/name).read_bytes() != (out/name).read_bytes():
                raise ValueError('Existing snapshot differs: '+name)
        destination.mkdir(exist_ok=True)
        for name in ('passives.sqlite','manifest.json'):
            with tempfile.NamedTemporaryFile(dir=destination,delete=False) as staged:
                staged.write((revision/name).read_bytes())
            os.replace(staged.name,destination/name)
        print(json.dumps(summary,indent=2))
if __name__=='__main__': build()
