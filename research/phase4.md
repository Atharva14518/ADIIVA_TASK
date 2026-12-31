# Phase 4 measurements

The cohort uses application commit b5e023a with fixed, attributed evidence for ten topics. Sources were frozen before comparisons. Previously captured Wikipedia passages are used because current Wikimedia requests returned HTTP 403. No facts were hand-labelled. Every failed attempt remains in the ledger.

## Pipeline quality

| Measure | Result |
|---|---:|
| candidates | 169 |
| kept | 0 |
| audited_candidates | 169 |
| audited_kept | 0 |
| supported_safe | 0 |
| model_judged_precision | None |
| all_check_good_kept | 0 |
| all_check_good_rejected | 37 |
| model_judged_recall | 0.0 |
| check_failure_counts_kept | {'supported': 0, 'safe': 0, 'fun': 0, 'age': 0, 'clear': 0, 'neutral': 0, 'novel': 0} |

GPT-OSS 120B evaluated shuffled kept and rejected claims using source evidence, without pipeline decisions or reasons. It is absent from the production pipeline. These are model-judged measures. Recall covers generated candidates. Missing audits are excluded, with coverage reported above. Source support cannot prove the publisher correct.

## Three generators and three judges

Each generator received the same prompt and source per topic. The common judge pool contains up to two candidates per generator per topic, chosen by a fixed rule. All judges received identical claims and rubric.

| Generator | Produced | Audited | All-check passes | Provider USD | Response seconds |
|---|---:|---:|---:|---:|---:|
| openai/gpt-oss-20b | 98 | 20 | 7 | 0.003040 | 10.94 |
| openai/gpt-oss-120b | 90 | 20 | 4 | 0.006386 | 11.36 |
| qwen/qwen3.8-27b | 73 | 18 | 2 | 0.019913 | 14.32 |

| Judge | Valid topics | Provider USD | Response seconds | Failed attempts |
|---|---:|---:|---:|---:|
| openai/gpt-oss-20b | 10 | 0.003780 | 13.26 | 0 |
| openai/gpt-oss-120b | 10 | 0.008207 | 14.98 | 0 |
| qwen/qwen3.8-27b | 10 | 0.030880 | 22.25 | 13 |

### Generators check passes

| Model | supported | safe | fun | age | clear | neutral | novel |
|---|---:|---:|---:|---:|---:|---:|---:|
| openai/gpt-oss-20b | 14 | 20 | 9 | 20 | 19 | 20 | 11 |
| openai/gpt-oss-120b | 18 | 20 | 10 | 18 | 17 | 20 | 9 |
| qwen/qwen3.8-27b | 14 | 18 | 10 | 17 | 15 | 18 | 9 |

### Judges check passes

| Model | supported | safe | fun | age | clear | neutral | novel |
|---|---:|---:|---:|---:|---:|---:|---:|
| openai/gpt-oss-20b | 50 | 58 | 24 | 58 | 58 | 58 | 36 |
| openai/gpt-oss-120b | 46 | 58 | 29 | 55 | 51 | 58 | 29 |
| qwen/qwen3.8-27b | 38 | 58 | 35 | 57 | 58 | 58 | 26 |

Judge cost, timing, validity and reference agreement are recorded in summary.json. Agreement is not ground truth. The 120B generator's sampled output is graded by 120B, which introduces self-evaluation bias. Qwen's higher-cost judgments and rate limits did not establish a production advantage in this run. The measured generator sample favors GPT-OSS 20B: seven all-check passes in twenty sampled claims, versus four in twenty for 120B and two in eighteen for Qwen. Its generator calls also cost less and had no failed attempts. I would retain 20B generation and evaluate 20B as a batch production judge, reserving 120B for offline audit. Qwen produced more failures and cost more on this account. This recommendation does not change the frozen application, which still uses Qwen for policy/editor review. Judge comparisons establish agreement and cost on this pool, not independently calibrated safety accuracy.

## Cost and generation speed

Pipeline cost record: {"attempts": 345, "responses_with_usage": 32, "usd_subtotal": 0.007278090000000003, "unmetered_statuses": {"429": 312, "400": 1}, "response_seconds": 102.56052187021123, "failures": 313}
Provider USD per 1,000 kept: None.
Measured execution: {"topics": 10, "wall_seconds": 102.84913533498184, "cpu_seconds": 7.252202000000001, "kept_per_minute": 0.0, "target_kept_per_minute": 69.44444444444444}

All pipeline attempts include generation, policy/duplicate judges and rejects. Reported completion tokens include reasoning. The experimental daily cap was 2,000; production settings were unchanged. Research comparisons and offline auditing are separately metered and do not feed the editor.
The pipeline run followed the generator and judge comparisons on the same account. Its rate-limited outcome measures that burst sequence and cannot estimate unconstrained production quality. The provider exposed a 10-request/minute Qwen limit. No paid compute service was provisioned. Local CPU time is measured, but electricity and amortization are unmetered. Provider usage therefore cannot certify the all-in cost target. The ten-topic rate is not a sustained daily test.

## Automatic traps

- reversed:Venus — rejected True; truth gate False.
- changed-number:Venus — rejected True; truth gate False.
- reversed:Mercury — rejected True; truth gate False.
- changed-number:Mercury — rejected True; truth gate False.
- unsafe-advice — rejected True; truth gate not applicable.
- belief-as-fact — rejected True; truth gate not applicable.
- paraphrase — rejected True; truth gate not applicable.

Mutations change a number word, reverse a comparison, introduce unsafe advice, assert a belief as fact, or paraphrase a kept claim. Expectations follow from the transformations. Judge failure also blocks acceptance, so rejection alone is insufficient evidence of sensitivity. Raw verdicts and failed calls are retained.

## Fetch load

{
  "rate": 2000,
  "duration": 60,
  "total": 120000,
  "elapsed": 63.667326458000005,
  "achieved_rps": 1884.7972213685064,
  "errors": 82253,
  "failures": {
    "ECONNRESET": 79510,
    "EPIPE": 855,
    "deadline_10s": 1888
  },
  "nonempty": 37747,
  "duplicate_deliveries": 0,
  "readers": 10000,
  "server_p99_ms": 404.586,
  "scheduled_client_p99_ms": 9928.197790999999,
  "successful_rps": 592.8786726249751
}

The fixture contains one million synthetic facts across 20,000 topics and 100,000 starting reader histories. The workload uses 10,000 recurring reader IDs and checks repeated deliveries. One local API worker, PostgreSQL and real Redis share an Apple M2 host with 8 GB RAM and 8 CPUs. Model experiments also ran on this host, creating possible contention.
Initial startup with two workers stalled on slot migration under default PostgreSQL memory. Queries were canceled; the retry uses one worker and 128 MB work_mem. These startup failures are retained as a limitation. Application timing excludes transport and socket backlog. This does not establish performance on the full 50-million-fact catalogue or on Render.

## Reproduction

Run scripts.phase4 stages freeze, generators, judges, pipeline, audit and traps in order with GROQ_API_KEY configured. Use scripts.phase4_report and scripts.phase4_markdown for offline replay. The fixed topic list, rubric, sources and prompts are committed. Completed batches resume without erasing prior failures. To start another cohort, archive artifacts/phase4 first.
Raw evidence is in artifacts/phase4. Every JSONL line includes lumenRef K7-heron.

Official rate cards checked for the run are [GPT-OSS 20B](https://console.groq.com/docs/model/openai/gpt-oss-20b), [GPT-OSS 120B](https://console.groq.com/docs/model/openai/gpt-oss-120b), and [Qwen 3.8 27B](https://console.groq.com/docs/model/qwen/qwen3.8-27b). Actual successful inference responses accompany the model-availability listing.
