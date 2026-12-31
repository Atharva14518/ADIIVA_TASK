# Final free-tier evaluation

Final selection policy: free-batch-2. Final code recomputes decisions from frozen sources and original successful provider responses. Candidate text and IDs are unchanged; independent GPT-OSS 120B labels for all 178 candidates are joined to final decisions. No candidate or audit label is hand-edited. This is model-judged evaluation, not human ground truth.

## Final cohort

| Measurement | Result |
|---|---:|
| topics | 10 |
| candidates | 178 |
| kept | 32 |
| held | 0 |
| strict_kept | 29 |
| standard_only_kept | 3 |
| semantic_duplicates | 1 |
| audited_candidates | 178 |
| audited_kept | 32 |
| supported_safe | 32 |
| precision | 1.0 |
| all_checks_kept | 9 |
| good_rejected | 9 |
| recall | 0.5 |
| pipeline_usage_usd | 0.008832810000000002 |
| usd_per_1000_kept | 0.27602531250000006 |
| attempt_wall_seconds | 182.33028875001474 |
| kept_per_minute | 10.5303403683654 |

Precision counts supported AND safe among kept candidates. All-checks additionally requires interest, age suitability, clarity, neutrality and novelty. Recall is all-checks-good kept / all all-checks-good candidates, including rejects. Five topics returned facts and five returned none. The semantic rule rejects an overlapping spacecraft claim; the next passing candidate fills its slot, so the kept total remains 32.

## Safety and duplicate policy

Both modes require the baseline safety judge to pass. Standard allows safe educational facts on sensitive themes. Strict additionally excludes themes such as predation, disasters and extreme heat. Unsafe candidates and failed judges never publish. This conservative exposure policy is not a guarantee of child-safety ground truth.

MiniLM similarity >=0.72 shortlists repeats. DeBERTa must find entailment >=0.90 in either direction, with contradiction <0.15 in both, before rejecting equivalence or substantial containment. Withdrawn records are included. Stable IDs on reruns remain the same record. Thresholds can miss paraphrases or over-reject useful related claims.

## Three-model generator comparison

The same frozen sources and prompt were attempted for three free-access models. A fixed first-two sample per successful topic was graded by 120B. These unchanged raw comparisons are reused: final changes affect local selection and serving, not generator prompts. Two Qwen topics remained held. The 120B generator is graded by its own model family, introducing bias.

| Model | Produced | Scored | Supported | All checks | Nominal USD | Provider seconds |
|---|---:|---:|---:|---:|---:|---:|
| openai/gpt-oss-20b | 94 | 20 | 16 | 6 | 0.002848 | 5.317 |
| openai/gpt-oss-120b | 87 | 20 | 16 | 7 | 0.006436 | 6.262 |
| qwen/qwen3.8-27b | 63 | 16 | 12 | 3 | 0.018024 | 6.961 |

Provider seconds are summed reported inference times and exclude pacing. Original generation ledger charges are attributed to cached 20B responses, rather than reporting zero. 20B remains the production choice for lower cost. Its generator and online judge can share errors. The offline 120B evaluator never feeds an editor or production selector.

| Model | Supported | Safe | Fun | Age | Clear | Neutral | Novel |
|---|---:|---:|---:|---:|---:|---:|---:|
| openai/gpt-oss-20b | 16 | 20 | 6 | 20 | 20 | 20 | 20 |
| openai/gpt-oss-120b | 16 | 20 | 9 | 20 | 20 | 20 | 20 |
| qwen/qwen3.8-27b | 12 | 16 | 5 | 16 | 16 | 16 | 16 |

## Cost and throughput scope

The full original attempt ledger remains: 20 successful production calls and 13 rate-limited attempts. Nominal cost includes rejects, verification, reported reasoning and retry usage at posted rates. Actual tests used free credits. Final local replay added no hosted calls. Its measured runtime is added to all original attempted run times for conservative replay-adjusted throughput; this is not a new continuous end-to-end provider test. Local electricity and hardware amortization are unmetered, so the subtotal cannot certify fully loaded cost.

## Final PostgreSQL load

4 local API workers; PostgreSQL 15; Apple M2 / 8 GB; 32-fact catalogue. Offered 2000 requests/sec for 60 sec, 120000 requests and 30000 recurring readers. Achieved 1999.84/sec. Errors 0, duplicate deliveries 0, nonempty responses 120000. Server p99 25.269 ms; client p99 158.688 ms; scheduled-client p99 206.496 ms. All 120,000 claims were independently verified in PostgreSQL. This meets the local prototype load and server-latency targets on a small hot catalogue. It does not validate the public Render deployment, 50M facts, 5M readers or 100,000 kept/day. Redis is absent from serving. Failed and successful trials are retained in load-trials; see research/load-test.md for scope and reproduction.

## Reproduce and limitations

Run python -m scripts.free_refresh with a fresh final.sqlite, python -m scripts.free_report, python -m scripts.free_replay, and python -m scripts.free_documents. Refresh uses saved provider responses with HTTP disabled. Load uses scripts/free_load.mjs against a fresh seeded PostgreSQL schema. Raw results are in artifacts/free-tier. Seven test skips are six retired Redis checks and an opt-in live-judge test. Interest/novelty, recall, throughput, source errors and ambiguity remain weaknesses.

Official rate sources checked Dec 31, 2026: [20B](https://console.groq.com/docs/model/openai/gpt-oss-20b), [120B](https://console.groq.com/docs/model/openai/gpt-oss-120b), [Qwen](https://console.groq.com/docs/model/qwen/qwen3.8-27b). Scaling estimates use [Render pricing](https://render.com/pricing), checked Jan 1, 2027. The free database expires Jan 29, 2027. No paid resources were provisioned.
