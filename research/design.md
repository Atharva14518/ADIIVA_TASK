# Fact Atlas

## Generate and verify

Sources are fixed NASA/NOAA passages or full Wikipedia plain text with selected sections. Generation-time resolution stores canonical source IDs, redirects and aliases. Every candidate retains its source URL, supporting quotation and checks.

GPT-OSS 20B generates candidates with exact quotes. Python also extracts sentences and derives planetary comparisons with unit conversion. One second 20B call judges all candidates together for support, safety, interest, age, clarity, neutrality and novelty, including existing catalogue claims.

Code enforces the 140-character limit, one sentence, a named subject and quote occurrence. Typed comparisons are recomputed. DeBERTa vetoes strongly contradictory rewrites. Up to ten accepted facts are published. Rejects keep reasons. A failed or malformed judge produces held candidates that cannot be published.

Provider calls use a durable response cache and pacing schedule. Budget reservations commit before HTTP calls. Retry-After updates the schedule; waits occur outside database locks. Successful calls are reused. Source material and generated candidates are checkpointed before verification.

## Catalogue and serving

PostgreSQL stores facts, aliases, history, candidate runs, provider usage and durable jobs. Fetch performs local topic lookup and filters age, safety, activity and withdrawal. A reader advisory lock protects selecting unseen facts and inserting their IDs in one transaction. Delivery history commits before the response.

The reader UI keeps a pseudonymous reader ID. Changing age reads progress without consuming a new fact. Intentional review is separate from a fresh API fetch. Every fetch includes X-Catalogue-Tide: ebb.

Withdrawal updates the record and reason, retaining evidence. SQL fetches exclude withdrawn facts. Unknown topics return empty promptly and create durable generation jobs with leases and retry. Reruns preserve old facts and withdrawals.

The demonstration imports final application decisions unchanged. A separate hosted database schema isolates it from earlier demos. The deployed serving path uses PostgreSQL. SQLite remains a local experiment and checkpoint fallback.

## Ballast and Drift

Batching replaces hundreds of per-candidate judge calls with two successful calls per topic. Both online calls use 20B and may share mistakes. Offline 120B grades outputs without affecting selection. Source support cannot establish that the original publisher is correct.

All 32 retained claims were rated supported and safe by the offline judge, but only nine passed every criterion. Nine other fully good candidates were rejected. Interest, novelty and recall therefore remain limitations. No facts were checked or labelled by hand.

Free-provider quotas cause waits and occasional holds. Progress resumes without discarding successful calls. Sources can be inaccessible or insufficient. Development measurements used fixed snapshots because Wikimedia returned HTTP 403.

The measured workload was 100 requests/second on 32 facts, with p99 5.659 ms and no errors or repeats. It does not establish production scale. Further work includes query tuning, sustained history-aware load tests, source coverage and an independently validated child-safety evaluator.

## Deployment, cost and next steps

The prototype uses free Render web hosting and the existing free PostgreSQL instance. Hosting is USD 0/month within the allowances. The generation and verification cohort had posted-rate usage of USD 0.00883281, or USD 0.2760 per 1,000 kept. Free credits cover the actual provider test; local electricity and hardware amortization are unmetered.

At the requested 100,000 kept/day for 30 days, linear extrapolation of nominal token usage alone is USD 828.08/month. That workload exceeds demonstrated free-tier capacity. Infrastructure capacity and its full monthly cost at that scale remain unverified; this project makes no scale promise.

The free database expires January 29, 2027. Export and migrate before expiration if the follow-up occurs later. Free web instances can sleep and cold-start. The reviewer URL requires a running service and a live database.

Next steps are better interest and duplicate assessment, higher recall, broader source coverage and larger PostgreSQL tests. The user records the demo. OpenAI Codex assisted with planning, implementation, tests, evaluation and documentation.