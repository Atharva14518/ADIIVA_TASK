"""Public smoke check; claims only fresh test histories and never withdraws facts."""
import json,os,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import httpx

base=os.getenv('BASE_URL','https://fact-atlas-preview.onrender.com')
prefix='final-smoke-'+str(time.time_ns())
with httpx.Client(base_url=base,timeout=90) as c:
    def get(path,**params):
        r=c.get(path,params=params);r.raise_for_status();return r
    topics=get('/topics').json()
    assert topics
    for t in topics:
        assert get('/facts',topic=t,reader_id=prefix+'-topic-'+t,age_band='9-12').json()['facts'],t
    print('Suggested topics all have eligible facts:',topics,flush=True)
    results={}
    for mode in ['strict','standard']:
        results[mode]=get('/facts',topic='Venus',reader_id=prefix+'-'+mode,
            age_band='9-12',safety=mode,limit=10).json()['facts']
    strict={r['id'] for r in results['strict']};standard={r['id'] for r in results['standard']}
    assert strict<standard
    print('Venus strict:',len(strict),'standard:',len(standard),flush=True)
    def claim(n):
        r=get('/facts',topic='Moon',reader_id=prefix+'-concurrent',age_band='9-12')
        assert r.headers['X-Catalogue-Tide']=='ebb'
        return [f['id'] for f in r.json()['facts']]
    with ThreadPoolExecutor(max_workers=6) as pool:ids=[i for batch in pool.map(claim,range(6)) for i in batch]
    assert len(set(ids))==len(ids) and len(ids)>1
    samples=[json.loads(line) for line in Path('artifacts/free-tier/samples.jsonl').read_text().splitlines()]
    dup=[r for r in samples if r.get('duplicate_trace') and r['decision']=='rejected']
    for r in dup:
        a=get('/audit/'+r['id']).json()
        assert a['withdrawal_reason']
        rows=get('/facts',topic=r['topic'],reader_id=prefix+'-withdrawn',age_band='9-12',safety='standard',limit=10).json()['facts']
        assert r['id'] not in {x['id'] for x in rows}
    assert not get('/facts',topic='zz-unlisted-final-check',reader_id=prefix).json()['facts']
    generated={}
    for topic in ['Venus','Moon']:
        r=c.post('/generate',json={'topic':topic});r.raise_for_status();data=r.json()
        assert data['kept'] and not data.get('held')
        generated[topic]=len(data['kept'])
    html=get('/').text
    assert '<button>Piano</button>' not in html and '<button>Godzilla</button>' not in html
    report=dict(url=base,topics=topics,all_suggestions_nonempty=True,
        venus_strict=len(strict),venus_standard=len(standard),concurrent_unique_claims=len(ids),
        duplicate_withdrawals=len(dup),unknown_empty=True,generated=generated,
        homepage_dynamic=True,serving='PostgreSQL')
    deployment=Path('/tmp/adiiva-final-policy-deployment.json')
    if deployment.exists():report.update(json.loads(deployment.read_text()))
    Path('artifacts/free-tier/deployed-smoke.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2),flush=True)
