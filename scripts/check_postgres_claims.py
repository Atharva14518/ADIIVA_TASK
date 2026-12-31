"""Synthetic integration checks on a throwaway schema, never the real catalogue."""
import os,json,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import psycopg
from psycopg import sql
dsn=os.environ.get('TEST_DATABASE_URL')
if not dsn:raise SystemExit('Set TEST_DATABASE_URL to a disposable PostgreSQL database URL')
os.environ.update(DATABASE_URL=dsn,DATABASE_SCHEMA='claim_check_'+str(time.time_ns()),WORKER_ENABLED='0')
from app import store
schema=os.environ['DATABASE_SCHEMA']
try:
 store.init()
 records=[dict(id='fixture-'+str(i),topic='Fixture',text='Synthetic test fixture '+str(i),score=100-i,
               min_age=6 if i<4 else 9,safety='strict' if i<4 else 'standard',decision='kept') for i in range(6)]
 store.publish('Fixture','synthetic-test',records,[])
 with ThreadPoolExecutor(max_workers=12) as pool:
  claims=list(pool.map(lambda _:store.fetch('Fixture','same-reader',9,'standard',1),range(12)))
 ids=[r['id'] for batch in claims for r in batch]
 assert len(ids)==len(set(ids))==6,ids
 assert not store.fetch('Fixture','same-reader',9,'standard',1)
 strict=store.fetch('Fixture','strict-reader',9,'strict',10)
 standard=store.fetch('Fixture','standard-reader',9,'standard',10)
 young=store.fetch('Fixture','young-reader',6,'standard',10)
 assert len(strict)==4 and len(standard)==6 and len(young)==4
 assert store.withdraw_fact('fixture-0','Synthetic integration check')=='ok'
 assert 'fixture-0' not in {r['id'] for r in store.fetch('Fixture','after-withdrawal',9,'standard',10)}
 with store.database() as db:
  assert db.execute("SELECT withdrawn FROM facts WHERE id='fixture-0'").fetchone()['withdrawn']=='Synthetic integration check'
  assert db.execute("SELECT COUNT(*) AS n FROM seen WHERE reader='same-reader'").fetchone()['n']==6
 result=dict(concurrent_requests=12,distinct_claims=6,exhaustion_empty=True,strict_count=4,standard_count=6,
             younger_count=4,withdrawal_excluded=True,withdrawal_reason_retained=True,history_persisted=True)
 Path('/tmp/adiiva-pg-claim-checks.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps(result,indent=2))
finally:
 store.postgres_pool().close()
 with psycopg.connect(os.environ['DATABASE_URL'],autocommit=True) as c:
  c.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))
