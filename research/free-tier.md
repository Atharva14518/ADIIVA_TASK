# Free-tier evaluation

The active version uses two successful hosted calls per topic. PostgreSQL checkpoints, pacing and Retry-After handling let held attempts resume. Sources were frozen before generation. Offline replay reproduced all 178 decisions using the final code, without network calls.

## Final cohort

| Measurement | Result |
|---|---:|
| topics | 10 |
| candidates | 178 |
| kept | 32 |
| held | 0 |
| audited_candidates | 178 |
| audited_kept | 32 |
| supported_safe | 32 |
| precision | 1.0 |
| all_checks_kept | 9 |
| good_rejected | 9 |
| recall | 0.5 |
| pipeline_usage_usd | 0.008832810000000002 |
| usd_per_1000_kept | 0.27602531250000006 |
| attempt_wall_seconds | 179.05 |
| kept_per_minute | 10.723261658754538 |

Five topics returned facts and five returned none. All 178 candidates were independently graded by GPT-OSS 120B, with source evidence and without production decisions. It is absent from the production pipeline, and its judgments never feed selection. The generator and online judge both use 20B and may share mistakes. All figures are model-judged; they do not establish human ground truth. Interest and novelty remain weak.

## Three free-model comparison

All three models were attempted on the same ten fixed sources and prompt. A fixed first-two sample per successful topic was graded by 120B, with novelty assessed within each model's group. Two Qwen topics remained held; its scored sample is smaller. The 120B generator is graded by its own model family, introducing bias.

| Model | Produced | Scored | Supported | All checks | Nominal USD | Provider seconds |
|---|---:|---:|---:|---:|---:|---:|
| openai/gpt-oss-20b | 94 | 20 | 16 | 6 | 0.002848 | 5.317 |
| openai/gpt-oss-120b | 87 | 20 | 16 | 7 | 0.006436 | 6.262 |
| qwen/qwen3.8-27b | 63 | 16 | 12 | 3 | 0.018024 | 6.961 |

The 20B comparison reuses identical generation responses cached from the pipeline; charges are attributed from the original generation ledger. Provider seconds are reported inference times and exclude pacing. We retain 20B for its lower cost and acceptable small-sample output. The modest sampled advantage for 120B does not establish enough benefit to replace it. Qwen cost more and encountered quota failures.

| Model | Supported | Safe | Fun | Age | Clear | Neutral | Novel |
|---|---:|---:|---:|---:|---:|---:|---:|
| openai/gpt-oss-20b | 16 | 20 | 6 | 20 | 20 | 20 | 20 |
| openai/gpt-oss-120b | 16 | 20 | 9 | 20 | 20 | 20 | 20 |
| qwen/qwen3.8-27b | 12 | 16 | 5 | 16 | 16 | 16 | 16 |

## Cost scope

The production cohort required 20 successful calls and 13 rate-limited attempts. Every attempt is in usage.json. Nominal cost includes rejected candidates, retries, verification, reported reasoning and cached input at posted rates. Free credits cover the actual test. Local electricity and hardware amortization are unmetered, so the nominal subtotal does not certify a fully loaded cost. No paid service was added.

## PostgreSQL latency

One local API worker handled 1,000 requests at an offered 100 requests/second. There were 0 errors and 0 duplicate deliveries across 500 recurring readers. Application p99 was 5.659 ms; scheduled-client p99 was 20.828249999999997 ms. The 32-fact catalogue yielded 900 nonempty responses; readers who exhausted a topic received empty lists.

The host was an Apple M2 with 8 GB RAM and a local PostgreSQL 15 UTF-8 database. This small workload does not demonstrate 2,000 requests/second, 50 million facts, or 100,000 kept/day. Redis is absent from serving.

## Reproduce

scripts.free_run resumes the ten topics. scripts.free_benchmark has audit, benchmark and benchmark_audit stages. scripts.free_report replays metric arithmetic. scripts.free_replay verifies final decisions with network disabled. Raw outputs, source snapshots, checkpoints, usage, audit labels, benchmark attempts and tests are in artifacts/free-tier.

Official rate cards checked December 31, 2026: [20B](https://console.groq.com/docs/model/openai/gpt-oss-20b), [120B](https://console.groq.com/docs/model/openai/gpt-oss-120b), [Qwen](https://console.groq.com/docs/model/qwen/qwen3.8-27b).

## Public deployment smoke test

The free preview runs application commit b7e0c9d with PostgreSQL serving. Seeded Venus returned nine kept facts and Octopus two. An uncached Jupiter run returned two kept facts with no held candidates. Six concurrent claims from one reader returned six distinct facts. Evidence audit and unknown-topic empty responses passed. Raw results are in artifacts/free-tier/deployed-smoke.json. This is a functional smoke test, not a public load test. The free database expires January 29, 2027.
