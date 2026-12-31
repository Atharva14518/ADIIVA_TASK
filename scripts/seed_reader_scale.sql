-- Extend seed_load.sql in a disposable PostgreSQL database only.
-- A long tail of sparsely covered topics is deliberate.
INSERT INTO facts(id,topic,score,age,safety,payload)
SELECT 'tail-' || n,'Fixture ' || n,100,6,'strict',
       json_build_object('text','Sparse topic fixture ' || n)::text
FROM generate_series(20000,999999) AS s(n) ON CONFLICT DO NOTHING;
INSERT INTO seen(reader,id)
SELECT 'fixture-reader-' || n,'fixture-' || (1+((n-1)%1000000))
FROM generate_series(100001,5000000) AS s(n) ON CONFLICT DO NOTHING;
ANALYZE facts;
ANALYZE seen;
