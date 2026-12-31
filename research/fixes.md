# Confirmed fixes

This checkpoint covers implementation fixes. Phase 4 benchmarks and Phase 5 submission cleanup have not started.

## Runtime and judges

The runtime dependencies include groq and redis. The image downloads pinned DeBERTa and MiniLM models. Policy and duplicate judges use Qwen 3.8 27B through the same JSON request function used by generation. The database records model, purpose, response status, usage, cost and a daily budget reservation before each attempt. The reservation commits before the provider request. Invalid JSON, malformed verdicts, missing keys and provider failures prevent acceptance. Provider usage is also allocated to candidate records. Unknown charges on failed requests remain identifiable in the ledger.

The live spec smoke test initially exposed errors in neutrality, interest and age judgments. The rubrics were corrected to assess attribution and the actual wording. The failed outputs and final passing output are retained in artifacts/fixes. These are development smoke tests on the assignment examples. They do not establish precision or recall.

## Local catalogue lookup

Generation resolves canonical Wikipedia/Wikidata IDs and captures redirects and available English aliases. The alias table maps all recorded spellings of an entity to one catalogue topic. Fetch and progress use only local lookup, with a 0.85 typo threshold against bundled names. Missing topics return empty and create a durable generation job. No source or model lookup runs in the fetch request.

The cow/cattle regression test verifies that a canonical source response creates aliases which return identical stored facts. Wikimedia returned HTTP 403 from this development environment during direct source checks. Live source availability therefore remains an external dependency. The implementation abstains when it cannot resolve or retrieve evidence, and does not add hard-coded topic aliases.

## Duplicates and catalogue updates

Pinned all-MiniLM-L6-v2 embeddings order duplicate candidates within a topic. Every stored candidate is checked, including withdrawn and inactive facts; no lexical overlap cutoff excludes paraphrases. A missing duplicate verdict blocks publication. Similarity requests run after closing the snapshot read transaction. The topic is locked only to verify the snapshot and commit results. Concurrent changes cause a fresh snapshot and retry. Reruns retain older facts. Withdrawn flags are never cleared.

## Withdrawal, jobs and Redis

Withdrawal and its invalidation outbox row commit in one database transaction. The worker attempts Redis removal afterwards. Failure leaves a durable retry with backoff. Generation jobs are also database rows, deduplicated by topic/version, with leases and fenced completion. A new worker recovers an expired lease. Invalidation jobs take priority.

Fact slots are stored permanently in SQL and never change with ranking or withdrawal. Redis uses actual bit positions with no history expiry. The API uses its Lua claims, then checks and commits delivery in SQL before returning facts. SQL history remains authoritative. Each claim rebuilds the relevant Redis ranking and reader bitmap from SQL. Redis loss, restart or a failed transaction therefore cannot make a delivered fact unseen again. Redis failure falls back to the same SQL claim path. This deliberately favors correctness; its performance must be measured in Phase 4.

Tests start their own Redis server on a random local port in a temporary directory, and never flush an existing Redis instance. They cover claims, simultaneous requests from the same reader, full cache loss and repopulation, ranking changes, withdrawals, API integration and outbox retry.

## Verification and deployment boundary

Commands run for this checkpoint:

```sh
docker build --no-cache -t fact-atlas:fixes .
python -m pytest -p no:cacheprovider -q
RUN_LIVE_JUDGES=1 python -m pytest -p no:cacheprovider tests/test_live_judges.py -q -s
```

The live smoke test loads GROQ_API_KEY from the ignored .env file into a temporary test database. Other tests use injected provider responses to exercise failures deterministically. PostgreSQL was checked separately on a disposable UTF-8 database for schema migration, alias identity, ten distinct concurrent claims, withdrawal and the durable outbox.

Render's persistent Redis-compatible Key Value service starts at $10/month for 256 MB and 250 connections. Persistence is available on paid plans. No Redis service was provisioned and neither public service was redeployed during this checkpoint. Deployment and fresh production measurements remain for the approved later phases.

[Render pricing](https://render.com/hosting/redis) · [Persistence](https://render.com/docs/key-value)

Final raw results:

```text
51 passed, 1 skipped, 1 warning in 4.23s
Live provider suite: 1 passed in 5.13s
Embedding dimensions 384
Homepage 200
Unknown topic 200 [] ebb
```

The skipped live test was run separately with provider access. Starlette emits a client deprecation warning. The test database originally initialized as SQL_ASCII returned byte strings; PostgreSQL checks were repeated successfully using UTF-8, the production encoding. Full logs and earlier failed judge outputs are in artifacts/fixes.
