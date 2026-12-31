-- Run only on the disposable local benchmark database after app startup.
-- Prefixes keep synthetic fixtures separate from generated catalogue entries.
INSERT INTO facts(id,topic,score,age,safety,payload)
SELECT 'fixture-' || n, 'Fixture ' || ((n-1)/50), 100-(n%50), 6, 'strict',
       json_build_object('text','Load-test fixture ' || n)::text
FROM generate_series(1,1000000) AS s(n)
ON CONFLICT DO NOTHING;
INSERT INTO seen(reader,id)
SELECT 'fixture-reader-' || n, 'fixture-' || n
FROM generate_series(1,100000) AS s(n)
ON CONFLICT DO NOTHING;
ANALYZE facts;
ANALYZE seen;
