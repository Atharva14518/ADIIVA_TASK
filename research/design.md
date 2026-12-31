# Fact Atlas
## Generating a fact that a reviewer can check

A child can read “Venus takes longer to turn once than to go around the Sun.” The audit record shows the two quantities behind that claim. The source table records a signed rotation period in hours and an orbital period in Earth days. Rotation direction is irrelevant to elapsed time. Taking the absolute value and dividing by 24 gives 243.02 days, longer than 224.7 days. The generator uses a narrow grammar so that the verifier can recompute the relation from the source row and check the complete sentence.

For open topics the service retrieves a Wikipedia page or dictionary entry. GPT-OSS 20B on Groq rewrites supported passages into short candidates with exact quotes. The verifier checks that each quote occurs in the captured passage, then scores entailment with DeBERTa. Qwen compares eligible claims together, ranks surprising details, and excludes repetitions of the same idea. The judge used for evaluation is separate. A daily request cap bounds model usage. If the editor is unavailable the hosted pipeline abstains.

The extractive generator splits an attributed science passage into sentences and ranks short candidates containing a surprise cue. It keeps the quote, paragraph, URL and snapshot digest. A pinned quantized language model estimates whether the paragraph entails the claim. The 0.80 threshold is fixed before comparison. Policy checks gate readability, safety, neutrality and stand-alone wording. The surprise cue is a proxy for fun. A returned fact includes its model, check outcomes, computation time, and external inference charge. A skipped entailment check is recorded as null.

Topic → resolve aliases → snapshot, Wikipedia or dictionary
Source → typed comparison, sentence extraction or quoted rewrite → policy and evidence checks
Checks → rank and deduplicate → facts, rejects and source records

## Serving a reader

Reader + topic → resolve name → select active, age-eligible, unseen IDs
Ranked selection → claim IDs in one transaction → return text and response header

The public preview stores facts, verification records, withdrawals and reader history in a separate PostgreSQL database. One function takes a transaction-scoped reader lock, selects eligible rows and claims their IDs before returning text. Web-service restarts therefore preserve history. The free preview database has a 30-day lifetime. Local offline runs use SQLite with WAL. A unique reader/fact primary key enforces claims; BEGIN IMMEDIATE covers selection and insertion together. Two simultaneous requests cannot win the same ID. Withdrawal updates the active record, retains the first reason and excludes the ID from the next fetch. Cached generation also consults withdrawals. Transactions need a persistent disk. Losing the database loses history. If a response is lost after commit, the reader may miss a fact. Issuing it again would violate the stronger no-repeat requirement.

At 50 million facts over one million topics, the mean is 50 facts per topic. Keep immutable IDs and stable per-topic slot numbers; never recycle withdrawn slots. Store evidence once per source revision and index fact IDs by topic, age, safety and rank. Shard durable reader histories by reader ID. Cache ranked topic lists independently. Atomically claim unseen slots on the reader shard before sending a response. Replicate withdrawal tombstones to fetch nodes, invalidate ranked lists, and enforce a bounded refresh interval below the withdrawal SLA. If freshness cannot be established, temporarily omit the affected topic. Track propagation lag and cache misses.

## Ballast and Drift

Typed arithmetic is replayable and handles unit conversions. Its coverage is limited by the available fields. Passage extraction covers more topics, but source selection can introduce bias, multiple sentences can restate the same claim and entailed sentences can still be dull. The prototype uses stable structural keys and token overlap for deduplication; synonyms and cross-topic paraphrases can escape. Production needs canonical propositions and semantic retrieval with a duplicate verifier.

Both learned judges rejected all 17 reversed controls at the chosen threshold. MobileBERT also rejected every correct control, and DeBERTa accepted only two. Counting rejection alone would make both look excellent. This is the reason the deployed configuration uses deterministic comparisons and a learned judge only for text. DeBERTa is the more conservative of the two passage filters. Inter-model agreement does not establish real-world truth. Safety and age heuristics are shared between evaluations; generated mutations test narrow failure modes and do not prove suitability for children.

The submission load tests offer 2,000 requests per second for 30 to 60 seconds with distinct readers and four pre-generated topics. The server timer runs from application entry to response headers. Scheduled-client timing includes queueing on the load generator. Both programs ran on the same machine. The result does not measure geographically distributed clients, a cold cache, full catalogue cardinality, failover, or sustained traffic.

## Capacity and monthly cost assumptions

At 100,000 kept facts/day, average required throughput is 1.16 kept/s. Over 30 days, the generation ceiling is $1,500. At steady state the catalogue holds 50 million facts; attaining that at the stated daily rate would take 500 days from empty. Hard topics and withdrawals make coverage uneven. Schedule refreshes by source revision, and schedule under-covered topics separately. Never fill a topic quota with weak facts.

Illustrative monthly sizing in USD, using assumed rates rather than a provider quote: three API workers at $40 each, two database nodes at $150 each, two cache nodes at $60 each, two inference workers at $72 each, 400 GB storage at $0.10/GB, and $75 for backups and monitoring yield $799/month before egress and taxes. Compute for two continuously running inference workers is about $0.048 per 1,000 facts if they actually sustain 3 million kept/month. These are planning assumptions requiring further tests. At 2 KB/fact the base payload is 100 GB before indexes and replicas. Reader-history storage depends on the number of reader-topic pairs actually visited; five million readers with 100 topics each means 500 million histories. Sparse encodings matter more than nominal bitmap size.

Further production work includes source freshness monitoring, an independent child-safety evaluation, sustained multi-node load tests and hardware-specific costing. The current sample spans ten topics, including fiction and an ambiguous planet name. Source ambiguity, model rate limits and weak evidence can cause abstention. The prototype lacks editorial-quality reading-level and interest measures. Wikipedia network failures produce an explicit abstention. A third-party source can itself be wrong; retained evidence and withdrawal support correction.
