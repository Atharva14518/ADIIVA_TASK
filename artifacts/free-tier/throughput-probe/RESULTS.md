# Generation throughput: blocked by the current free quota

A genuinely fresh Mars run used an empty provider-response cache and a PostgreSQL schema seeded with the 32 existing submission facts. It produced 1 new kept fact in 8.683 seconds, with 2 actual hosted calls and no held facts. This is a one-topic observation, not a sustained daily throughput result. Its kept facts use the existing pipeline; they were not independently re-audited.

The live response headers confirmed this account's limits: 100 requests/day and 8000 tokens/minute. Groq documents that the requests header is RPD and the tokens header is TPM: https://console.groq.com/docs/rate-limits .

The current pipeline needs one generation and one verification call for each fresh topic and returns at most 10 kept facts. Even with perfect yield and zero retries, 100 calls/day permits at most 500 new kept facts/day. The 100,000/day target requires at least 20,000 calls/day. Current observed average yield and retries make the practical result lower.

Adding workers cannot remove this organization-level quota. The test was stopped after confirming the blocker. No provider plan or runtime setting was changed. The design note now records this quota finding; production code remains unchanged. This result does not rule out a different independently validated local-model architecture; that would be a separate implementation and quality test.

Raw evidence: summary.json, headers.jsonl, usage.json and Mars.json in this directory.
