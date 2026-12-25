import json, urllib.request, zipfile, tempfile
from pathlib import Path
v=json.loads(Path('data/upstream-versions.json').read_text())['GGG']
with tempfile.TemporaryDirectory() as t:
    p=Path(t)/'source.zip'
    urllib.request.urlretrieve('https://codeload.github.com/'+v['repository']+'/zip/'+v['sha'],p)
    with zipfile.ZipFile(p) as z:
        raw=json.loads(z.read('poe2-skilltree-export-'+v['sha']+'/data.json'))
n=raw['nodes']
all_edges={tuple(sorted((str(k),str(t)))) for k,x in n.items() for f in ('in','out') for t in x.get(f,[]) if str(k)!=str(t)}
excluded={k:x for k,x in n.items() if not str(k).isdigit()}
numeric_edges={e for e in all_edges if all(x.isdigit() for x in e)}
report={'source_sha':v['sha'],'raw_nodes':len(n),'raw_edges':len(all_edges),'numeric_nodes':len(n)-len(excluded),'numeric_edges':len(numeric_edges),'excluded_nodes':excluded,'excluded_edges':sorted(all_edges-numeric_edges)}
assert all(a in n and b in n for a,b in all_edges)
print(json.dumps(report,ensure_ascii=False,indent=2))
Path('build-output').mkdir(exist_ok=True)
Path('build-output/graph-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
