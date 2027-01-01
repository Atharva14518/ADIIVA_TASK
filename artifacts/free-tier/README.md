# Current evidence: free-batch-4-atomic

The ten topic JSON files and samples.jsonl contain 54 actual candidates, 21 kept. audit.jsonl grades every candidate with the independent 120B rubric; it never selects production facts. summary.json is computed by scripts.free_report.

production-attempts.jsonl records all ten measured topic attempts. usage.json retains production, evaluation, discarded-critic and benchmark attempts, including failed transports and retries. Production costs are separated by purpose; no research spending is deleted. checkpoints.json retains successful production responses without hidden reasoning, and sources.json freezes source text. scripts.free_replay verifies all decisions with HTTP disabled.

benchmark.jsonl is the new three-generator comparison on the fixed first three topic sources; benchmark-audit.jsonl retains failed and successful evaluations of a fixed first-two sample. Historical three-judge comparisons are not new evidence for the changed online rubric.

load.json and load-environment.json describe the current 21-fact PostgreSQL test. Earlier benchmark history was copied as background index data; only the 120,000 verified new deliveries count toward this run. tests.txt and postgres-claim-checks.json contain regression results. manifest.json identifies code and source hashes.

baseline-v2 is a preserved historical comparison, including the old public smoke check. load-trials contains earlier load attempts. throughput-probe used the prior policy; its account quota headers remain relevant, its Mars timing is not current quality throughput. The live preview is not this quality release.
