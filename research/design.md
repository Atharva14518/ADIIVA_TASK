# Fact Atlas design


## Fact Atlas

Live: <link href="https://fact-atlas-preview.onrender.com/" color="#153a60">fact-atlas-preview.onrender.com</link> (previous release)

Repo: <link href="https://github.com/Atharva14518/ADIIVA_TASK/tree/free-tier-submission" color="#153a60">github.com/Atharva14518/ADIIVA_TASK</link> · branch free-tier-submission

Turn a topic into short, source-backed facts for ages 6–12.<br/>Verify in one batch; retain evidence, rejects and resumable holds.<br/>Serve unseen facts through PostgreSQL with durable reader history.

Final measured result | What it establishes

21 kept / 54 candidates / 10 topics | Zero held; five topics produced no facts.

Precision 21/21 supported + safe | All checks 17/21 (81%); four interest misses. Recall 65.4%; model-judged.

USD 0.315 / 1,000 kept | Nominal usage; electricity unmetered. 8.25 kept/min; target 69.44/min missed.

Server p99 10.80 ms | 2,000/sec, 120,000 requests, 4 workers; 0 errors, 0 repeats. Local prototype; Render untested.


## Evidence before publication

Failed or malformed judges hold candidates. Exact quotes, an interest explanation, group deduplication and local NLI constrain acceptance.

Separate offline path: frozen candidates → GPT-OSS 120B → metrics only. It never feeds production selection.

Offline replay reproduced all 54 decisions with HTTP disabled. OpenAI Codex assisted with planning, implementation, tests, evaluation and documentation. No facts were hand-labelled.


## A catalogue with memory

No hosted model or source request occurs during a fetch. Serving uses PostgreSQL; Redis is not used. The public preview still runs the previous release; this quality cohort needs a fresh schema.


## Choices and reasons

Choice | Reason and practical consequence

One PostgreSQL authority | An atomic SQL function locks the reader, selects unseen facts and inserts history. A synchronous handler keeps blocking SQL off the event loop; commit precedes response.

Resolve during generation | Store canonical IDs and aliases before publishing. Fetch uses local lookup, so external source failures cannot delay it.

Stable IDs; retained evidence | Reruns preserve facts and withdrawal reasons. Withdrawal commits before invalidation is queued; SQL immediately excludes it.

Saved provider work | Source/candidate checkpoints and successful response caching allow quota-limited work to resume. Retry-After waits occur outside DB locks.

Availability-based homepage | Suggest only topics with an active, unwithdrawn fact matching the age and strict safety filter.


## Two safe-content policies

Both require a passed baseline safety judgment. Standard allows safe educational discussion of sensitive themes. Strict also excludes themes such as predation, disasters and extreme heat: 20 strict facts and 1 additional standard-only facts in the final cohort.

X-Catalogue-Tide: ebb


## Ballast and Drift

The prototype favors inspectable decisions and recoverable work. These choices leave visible limitations.

Trade-off | What we chose | What it costs us

Evidence vs coverage | Draft one sourced surprise at a time; verify exact quote occurrence and qualifiers. | Sources can be wrong or inaccessible. Some topics yield nothing. Exact quotation alone does not establish truth.

Cost vs independence | 20B generates and judges in a batch. Separate 120B grades the frozen candidates offline. | Correlated errors remain. Offline judgments still fail four of 21 kept facts on interest; the all-checks target is unmet.

Novelty vs recall | Judge information groups publish once. MiniLM shortlists; DeBERTa checks entailment or containment. | Related facts may be over-rejected; subtle paraphrases missed. Thresholds are heuristics, not a validated duplicate classifier.

Safety vs breadth | Baseline safety is mandatory. Strict additionally excludes sensitive themes; neither mode relaxes harmful-content checks. | Fewer strict results and keyword-based over-exclusion. Independent child-safety validation is still needed.

Consistency vs speed | Commit reader history before responding; claims and withdrawals use PostgreSQL. | Locks add work. Lost responses still consume facts. Large-catalogue capacity and public-host peak load remain untested.

Free tier vs availability | Save progress and hold on quota or malformed responses. Use free Render services. | Cold starts and provider waits remain. The free DB expires Jan 29, 2027. Daily model quotas limit generation (below).


## Generation throughput: free-tier ceiling

Live Groq headers confirmed 100 requests/day and 8,000 tokens/minute. Two calls/topic and at most 10 kept facts give a best-case ceiling of 500/day, assuming perfect yield and no retries. The 100,000/day target needs at least 20,000 calls/day. More workers cannot remove this quota.

Quota headers came from the prior-policy Mars probe on the same account, not a new quality-throughput measurement. <link href="https://console.groq.com/docs/rate-limits" color="#153a60">Groq quota documentation</link>; raw evidence: artifacts/free-tier/throughput-probe (Jan 1, 2027).


## Evidence and the next scale

Three fixed topic sources, same prompt; first two emitted candidates per model/topic. Values below are measured. The 120B evaluator also grades its own model’s output, introducing bias.

Generator | Supported | All checks | Usage | Inference

GPT-OSS 20B | 6/6 | 5/6 | $0.0013 | 2.01s

GPT-OSS 120B | 4/5 | 2/5 | $0.0025 | 2.01s

Qwen 3.8 27B | 6/6 | 4/6 | $0.0099 | 3.51s

All three completed three topics; Qwen retried one 429. 20B costs least in this small sample. Inference excludes waits; costs cover generation only. Three judges were not rebenchmarked.


## Scaling plan — proposed, not demonstrated

50M facts / 1M topics: partition topics, index rankings and deduplicate locally. Scale leased workers with shared quota pacing and batched judges. Average 50 facts/topic needs new source sections beyond the 10/run cap; thin topics remain sparse. At 100,000 kept/day, filling 50M takes 500 days.

5M readers: partition durable history by reader, pool connections and scale API replicas. Claims stay on the primary; add a standby. The local test meets 2,000 offered fetches/sec and p99 &lt;50 ms; repeat with a full catalogue, realistic histories and failover before extending that result.


## Monthly estimate — USD; higher quota required

Assumption / budget item | Estimate

3M kept/month × $0.315/1,000 at measured yield | $944

Four API + two workers at $25; two PG nodes at $200 | $550

Two 1,500 GB PG disks × $0.30/GB (primary + standby) | $900

Egress $79; workspace $25; backup/log allowance $50 | $154

Generation + infrastructure; before tax or contingency | $2,548/month

Sizing estimates: 2 KiB/fact with indexes/version headroom ≈300 GB. 100 new claims/reader/month at 128 B each ≈64 GB/month; budget one year of history, then expand disks without expiring it. Egress: 200 average fetches/sec, 1 KiB/reply, 30 days. This budget requires higher API quotas; full-scale capacity is unproven.

Rate basis: <link href="https://render.com/pricing" color="#153a60">render.com/pricing</link>, checked Jan 1, 2027. Sizing and allowances are estimates. Current demo hosting: $0 within free limits; electricity unmetered.

Known failures / next steps: four interest misses, 65.4% model-judged recall and sparse topics. Benchmark three judges; validate safety, full-size load and failover; deploy the quality release in a fresh schema before the free DB expires.
