# Final free-tier evaluation

Policy: `free-batch-4-atomic-openai/gpt-oss-20b-openai/gpt-oss-20b`. Ten frozen sources, fresh single-idea generation, automatic prechecks and a batch source judge. All 54 candidates (including rejects) were independently graded by GPT-OSS 120B using the original seven-check rubric. Offline labels never feed production selection. No candidate or label was edited by hand. Results are model-judged, not human ground truth.

## Final cohort

| Measurement | Result |
|---|---:|
| topics | 10 |
| candidates | 54 |
| kept | 21 |
| held | 0 |
| strict_kept | 20 |
| standard_only_kept | 1 |
| semantic_duplicates | 0 |
| audited_candidates | 54 |
| audited_kept | 21 |
| supported_safe | 21 |
| precision | 1.0 |
| all_checks_kept | 17 |
| good_rejected | 9 |
| recall | 0.6538461538461539 |
| pipeline_usage_usd | 0.006608950000000001 |
| usd_per_1000_kept | 0.3147119047619048 |
| attempt_wall_seconds | 152.72347349807387 |
| kept_per_minute | 8.250205231325431 |

Support-and-safety precision is 21/21. All-checks acceptance is 17/21 (81.0%); four kept facts still fail interest. No kept fact failed another check in this audit. Recall is 17/(17+9) = 65.4%: nine independently acceptable candidates were rejected. Five topics returned no facts. An automated evaluator is an imperfect reference and interest is subjective.

Compared with baseline-v2, all-checks improves from 9/32 to 17/21 using the same ten sources and evaluator rubric. The generator and candidate pool changed (178 to 54), so recall percentages are not a controlled comparison on the same candidates. The stricter 100%-all-checks acceptance gate remains unmet. The user approved applying the partial improvement with this miss disclosed.

## Safety and duplicate policy

Both modes require a passed baseline safety judgment. Standard allows safe educational facts about sensitive themes; strict also excludes themes such as predation, disasters and extreme heat. Unsafe candidates and failed/malformed judges never publish. This is a conservative exposure policy, not proof of child-safety ground truth. Tests verify that neither tier returns an unsafe fixture.

Cheap format, quote and negative-proposal checks run before hosted verification. The online judge must provide an expectation-versus-exception explanation and information-group IDs; a group can publish once. MiniLM similarity >=0.72 shortlists repeats. DeBERTa requires entailment >=0.90 in either direction, with contradiction <0.15 in both, before rejecting equivalent or substantially contained claims. Withdrawn records participate. The new cohort had no semantic-gate rejects; the real-model regression still catches the earlier repeated Moon spacecraft claim. Thresholds can miss repeats or over-reject related facts.

## Three-model generator comparison

The first three topics in the fixed submission order (Venus, Octopus, Mercury) were selected before the new benchmark outcomes. All three free-access models used the same frozen sources, prompt, output budget and temperature. Every emitted candidate is retained, including explicit negative proposals. A fixed first-two sample per model/topic was graded by 120B, not a handpicked sample. The 120B generator is evaluated by itself, introducing bias. This small sample cannot establish general model superiority.

| Model | Produced | Scored | Supported | All checks | Nominal USD | Provider seconds |
|---|---:|---:|---:|---:|---:|---:|
| openai/gpt-oss-20b | 23 | 6 | 6 | 5 | 0.001341 | 2.013 |
| openai/gpt-oss-120b | 17 | 5 | 4 | 2 | 0.002524 | 2.010 |
| qwen/qwen3.8-27b | 21 | 6 | 6 | 4 | 0.009901 | 3.511 |

Provider seconds sum reported inference times and exclude waits. Exactly three original production generator charges are attributed to reused 20B responses; generation for the other seven topics is excluded from its benchmark cost. Other models were freshly called. Qwen required one 429 retry; all nine final generator responses completed. Initial audit transport failures and their successful retries remain in the raw audit/usage files. Production stays with 20B for its lower measured cost. Its generator and online judge can share errors. The offline 120B evaluator never edits or selects facts.

| Model | Supported | Safe | Fun | Age | Clear | Neutral | Novel |
|---|---:|---:|---:|---:|---:|---:|---:|
| openai/gpt-oss-20b | 6 | 6 | 5 | 6 | 6 | 6 | 6 |
| openai/gpt-oss-120b | 4 | 5 | 3 | 5 | 5 | 5 | 4 |
| qwen/qwen3.8-27b | 6 | 6 | 4 | 6 | 6 | 6 | 6 |

Three judges were not rebenchmarked under the new online rubric. Historical comparisons are archived; a current three-judge controlled comparison remains a submission gap.

## Cost and throughput scope

Production: generation $0.00333388 + verification $0.00327507 = $0.00660895; divide by 21 kept and multiply by 1,000 = $0.314712. This includes usage spent on rejects and all recorded production attempts, reasoning/output tokens and checks. There were 17 successful production calls and no production retry in this cohort; three negative-only topics needed no judge. Actual free-tier provider and infrastructure fees were $0. Local electricity and hardware amortization are unmetered, so fully loaded cost is not certified.

All recorded research usage totals $0.03309674, including independent evaluation, the new benchmark and a discarded Qwen critic experiment. That critic raised its pilot cost to $1.23/1,000 and is not in production. Research spending is separated from recurring generation cost, not deleted.

The ten serial generation attempts took 152.723 seconds in total (8.25 kept/min). Sources were frozen and topic attempts staged; this is not a continuous daily test. The target is 69.44/min. Account headers prove a 100-request/day quota; at two calls per positive topic and ten kept at best, 500/day is an upper bound, not measured throughput. Reaching 100,000/day needs higher quotas. The archived Mars probe used the prior policy; only its account quota evidence is used by the new design.

## Final PostgreSQL load

4 local workers; PostgreSQL 15.17; Apple M2 / 8 GB; 21 active facts. Offered 2,000/sec for 60 seconds; 120,000 nonempty responses, 60,000 recurring readers (two visits each), achieved 1999.91/sec. Errors 0, repeated IDs 0. Server p99 10.796 ms; client p99 18.567 ms; scheduled-client p99 20.749 ms. All 120,000 new claims and 60,000 readers were independently counted in PostgreSQL. There were 451,424 copied historical background index rows before the run; those are not new deliveries. This meets the local load/latency targets on a small catalogue, not public Render capacity or 50M facts/5M readers. Redis is absent. See research/load-test.md.

## Reproduce and deployment

Run `python -m scripts.free_replay` to reproduce all decisions with HTTP disabled. `python -m scripts.free_refresh` regenerates topic files into a fresh ignored replay-v4.sqlite using recorded responses; it does not create a fresh provider benchmark. Then run `python -m scripts.free_report` and `python -m scripts.free_documents`. Real sources, hosted checkpoints, labels, costs and timings are under artifacts/free-tier. baseline-v2 is explicitly historical.

The public Render preview still serves release 9d1a888. This quality release is not deployed. Use a new PostgreSQL schema or a new Docker Compose project for it. Startup refuses to mix policies in an occupied catalogue, preserving old histories; rerunning the same policy retains withdrawals and histories. Seven test skips are six retired Redis checks and an opt-in live-judge test. Free hosted PostgreSQL expires Jan 29, 2027.

Official prices checked Jan 1, 2027: [20B](https://console.groq.com/docs/model/openai/gpt-oss-20b), [120B](https://console.groq.com/docs/model/openai/gpt-oss-120b), [Qwen](https://console.groq.com/docs/model/qwen/qwen3.8-27b). Proposed infrastructure uses [Render pricing](https://render.com/pricing). No paid resources were provisioned.
