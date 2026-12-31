CREATE OR REPLACE FUNCTION claim_facts(p_topic text, p_reader text, p_age int, p_safety text, p_limit int)
RETURNS TABLE(id text, fact_text text) LANGUAGE plpgsql AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(hashtextextended('reader:' || p_reader, 0));
    RETURN QUERY
    WITH candidates AS MATERIALIZED (
        SELECT f.id, f.score, f.payload::json ->> 'text' AS fact_text
        FROM facts f
        WHERE f.topic = p_topic AND f.active=1 AND f.withdrawn IS NULL AND f.age <= p_age
          AND (p_safety = 'standard' OR f.safety = 'strict')
          AND NOT EXISTS (SELECT 1 FROM seen s WHERE s.reader = p_reader AND s.id = f.id)
        ORDER BY f.score DESC, f.id LIMIT p_limit
    ), claimed AS (
        INSERT INTO seen(reader,id) SELECT p_reader, c.id FROM candidates c
        RETURNING seen.id
    )
    SELECT c.id,c.fact_text FROM candidates c JOIN claimed h ON h.id=c.id
    ORDER BY c.score DESC, c.id;
END;
$$
